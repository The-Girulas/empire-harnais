"""Les lecteurs d'orion et l'instantané : chaque source rend valeur, heure, âge et statut (A1-1 à A1-8)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from empire_harnais.evaluateur import cout
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.kanban import chemin_board

from . import commun as C
from . import complet as K
from .commun import Coupee

FERMES = ("done", "archived")


def lire_flux(reg: dict, maintenant: datetime) -> tuple[dict, datetime | None]:
    dossier = rg.dossier_flux(reg)
    if not dossier.is_dir():
        raise Coupee("le dossier du flux est absent")
    jour = maintenant.astimezone().date()
    n = C.entier(reg, "flux.jours")
    table = cout.charger_table(C.lire(reg, "prix"))
    v: dict[str, Any] = {
        "jours": [],
        "evenements": 0,
        "illisibles": 0,
        "par_type": {},
        "appels_modele": 0,
        "tokens_entree": 0,
        "tokens_sortie": 0,
        "cout_usd": 0.0,
        "appels_sans_cout": 0,
        "par_profil": {},
        "portes": {},
    }
    heure = None
    for k in range(n - 1, -1, -1):
        d = jour - timedelta(days=k)
        f = dossier / f"{d.isoformat()}.jsonl"
        if not f.is_file():
            continue
        v["jours"].append(d.isoformat())
        for ligne in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ligne.strip():
                continue
            try:
                e = json.loads(ligne)
            except ValueError:
                e = None
            if not isinstance(e, dict):
                v["illisibles"] += 1
                continue
            v["evenements"] += 1
            t = e.get("type", "?")
            v["par_type"][str(t)] = v["par_type"].get(str(t), 0) + 1
            h = C.lire_heure(e.get("ts"))
            if h is not None and (heure is None or h > heure):
                heure = h
            if t == "appel_modele":
                te = (
                    e.get("tokens_entree")
                    if isinstance(e.get("tokens_entree"), int)
                    else 0
                )
                ts = (
                    e.get("tokens_sortie")
                    if isinstance(e.get("tokens_sortie"), int)
                    else 0
                )
                c = (
                    e.get("cout_usd")
                    if C.est_nombre(e.get("cout_usd"))
                    else cout.cout_appel(
                        usage={"input_tokens": te, "output_tokens": ts},
                        modele=e.get("modele"),
                        table=table,
                    )
                )
                p = v["par_profil"].setdefault(
                    str(e.get("profil", "?")),
                    {
                        "appels_modele": 0,
                        "tokens_entree": 0,
                        "tokens_sortie": 0,
                        "cout_usd": 0.0,
                    },
                )
                for cible in (v, p):
                    cible["appels_modele"] += 1
                    cible["tokens_entree"] += te
                    cible["tokens_sortie"] += ts
                    if c is not None:
                        cible["cout_usd"] = round(cible["cout_usd"] + c, 8)
                if c is None:
                    v["appels_sans_cout"] += 1
            if t == "porte" and all(e.get(x) for x in ("board", "carte", "porte")):
                v["portes"][f"{e['board']}/{e['carte']}"] = e["porte"]
    return v, heure


def lire_tableau(reg: dict, board: str, portes: dict) -> tuple[dict, datetime | None]:
    chemin = chemin_board(rg.dossier_hermes(reg), board)
    if not chemin.is_file():
        raise Coupee(f"la base du board {board} est absente")
    titre_max = C.entier(reg, "tableau.titre_max")
    max_cartes = C.entier(reg, "tableau.max_cartes")
    mots = C.motifs(reg)
    complet = C.complet(reg)
    extras = None
    try:
        with C.ouvrir_copie(chemin, reg) as con:
            lignes = con.execute(
                "SELECT id, title, assignee, status, created_at, started_at, completed_at, "
                "project_id, tenant, block_kind FROM tasks ORDER BY created_at, id"
            ).fetchall()
            (dernier,) = con.execute(
                "SELECT MAX(created_at) FROM task_events"
            ).fetchone()
            extras = K.lire_extras(con) if complet else None
    except (sqlite3.Error, OSError) as exc:
        raise Coupee(
            f"la base du board {board} ne se lit pas ({type(exc).__name__})"
        ) from exc
    v: dict[str, Any] = {
        "cartes": len(lignes),
        "ouvertes": 0,
        "par_statut": {},
        "par_assigne": {},
        "attente": [],
        "liste": [],
    }
    instants = [x for x in [dernier] if x]
    for ident, titre, ass, st, cr, de, fi, proj, ten, bk in lignes:
        instants += [x for x in (cr, de, fi) if x]
        v["par_statut"][st] = v["par_statut"].get(st, 0) + 1
        if st in FERMES:
            continue
        v["ouvertes"] += 1
        a = ass or "sans_assigne"
        v["par_assigne"][a] = v["par_assigne"].get(a, 0) + 1
        t = C.masquer(str(titre or ""), mots)[:titre_max]
        if st == "blocked" and bk == "needs_input":
            v["attente"].append(
                {"id": ident, "titre": t, "statut": st, "raison": "needs_input"}
            )
        elif st == "triage":
            v["attente"].append(
                {"id": ident, "titre": t, "statut": st, "raison": "triage"}
            )
        if len(v["liste"]) < max_cartes:
            v["liste"].append(
                {
                    "id": ident,
                    "titre": t,
                    "statut": st,
                    "assigne": ass,
                    "projet": proj,
                    "tenant": ten,
                    "porte": portes.get(f"{board}/{ident}"),
                }
            )
    if extras is not None:
        K.ajouter(v, lignes, extras, board, reg)
    heure = C.depuis_epoque(max(instants)) if instants else None
    return v, heure


def lire_couts(reg: dict, chemin: Path) -> tuple[dict, datetime | None]:
    try:
        lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        raise Coupee(
            f"le fichier des coûts ne se lit pas ({type(exc).__name__})"
        ) from exc
    for ligne in reversed(lignes):
        try:
            d = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(d, dict):
            champs = C.lire(reg, "couts.champs")
            cles = [k for k in d if k != "ts"] if champs is None else list(champs)
            v = {k: d[k] for k in cles if k in d and C.est_nombre(d[k])}
            return v, C.lire_heure(d.get("ts"))
    raise Coupee("le fichier des coûts n'a aucune ligne lisible")


def lire_catalogue(reg: dict, nom: str) -> tuple[dict, datetime | None]:
    chemin = C.chemin_catalogue(reg, nom)
    if not chemin.is_file():
        raise Coupee(f"le catalogue {nom} est absent")
    d = C.lire_json(chemin)
    if not isinstance(d, dict) or not isinstance(d.get("resume"), dict):
        raise Coupee(f"le catalogue {nom} n'a pas de resume")
    r = d["resume"]
    mtime = C.depuis_epoque(chemin.stat().st_mtime)
    if nom == "pulse":
        v = {
            "total": r.get("total", 0),
            "par_categorie": {
                k: x.get("total", 0) for k, x in r.get("par_categorie", {}).items()
            },
            "a_qualifier": len(r.get("a_qualifier", [])),
        }
        if C.complet(reg):
            v["actives"] = _actives(r)
        return v, C.lire_heure(d.get("genere_le")) or mtime
    par_type = {t: sum(p.values()) for t, p in r.items() if isinstance(p, dict)}
    v = {
        "total": sum(par_type.values()),
        "par_type": par_type,
        "profils": len(d.get("profils") or []),
        "anomalies": len(d.get("anomalies") or []),
    }
    return v, mtime


def _actives(resume: dict) -> int:
    """Les entrées actives du catalogue de Pulse : `par_etat.actif` de chaque catégorie."""
    total = 0
    for cat in (resume.get("par_categorie") or {}).values():
        n = (cat.get("par_etat") or {}).get("actif", 0) if isinstance(cat, dict) else 0
        total += n if isinstance(n, int) and not isinstance(n, bool) else 0
    return total


def lire_personnel(reg: dict) -> dict:
    dossier = rg.dossier_personnel(reg)
    if not dossier.is_dir():
        raise Coupee("le dossier du registre personnel est absent")
    f = dossier / "registre.jsonl"
    if not f.is_file():
        return {"fiches": 0}
    try:
        texte = f.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise Coupee("le registre personnel ne se lit pas") from exc
    return {"fiches": sum(1 for x in texte.splitlines() if x.strip())}


def _entree(reg, nom, lire, maintenant, lu_a):
    try:
        valeur, heure = lire()
    except (
        Exception
    ) as exc:  # une source qui se lit mal est rendue coupée, jamais masquée
        raison = (
            str(exc)
            if isinstance(exc, Coupee)
            else f"lecture impossible ({type(exc).__name__})"
        )
        return {
            "statut": "coupee",
            "lu_a": lu_a,
            "heure": None,
            "age_s": None,
            "valeur": None,
            "raison": raison[:200],
        }
    age = None if heure is None else max(0, int((maintenant - heure).total_seconds()))
    cle = nom.split(":")[0]
    seuil = (
        C.entier(reg, f"peremption_s.{cle}", nul=True) if cle in C.PEREMPTIONS else None
    )
    statut = "perimee" if seuil is not None and (age is None or age > seuil) else "ok"
    texte = heure if isinstance(heure, str) else (heure.isoformat() if heure else None)
    return {
        "statut": statut,
        "lu_a": lu_a,
        "heure": texte,
        "age_s": age,
        "valeur": C.masquer_arbre(valeur, C.motifs(reg)),
        "raison": None,
    }


def instantane(reg: dict, maintenant: datetime | None = None) -> dict:
    C.valider(reg)
    maintenant = (maintenant or datetime.now()).astimezone()
    lu_a = maintenant.replace(microsecond=0).isoformat()
    sortie: dict[str, Any] = {}
    flux = _entree(reg, "flux", lambda: lire_flux(reg, maintenant), maintenant, lu_a)
    sortie["flux"] = flux
    portes = (flux["valeur"] or {}).get("portes", {})
    for b in C.boards(reg):
        sortie[f"tableau:{b}"] = _entree(
            reg,
            f"tableau:{b}",
            lambda b=b: lire_tableau(reg, b, portes),
            maintenant,
            lu_a,
        )
    chemin = C.chemin_couts(reg)
    if chemin is not None:
        sortie["couts"] = _entree(
            reg, "couts", lambda: lire_couts(reg, chemin), maintenant, lu_a
        )
    for nom in ("pulse", "armurerie"):
        sortie[nom] = _entree(
            reg, nom, lambda nom=nom: lire_catalogue(reg, nom), maintenant, lu_a
        )
    if C.complet(reg):
        for nom, lire in (
            ("routines", lambda: K.lire_routines(reg)),
            ("effet", lambda: K.lire_effet(reg, maintenant)),
            ("projets", lambda: K.lire_projets(reg)),
        ):
            sortie[nom] = _entree(reg, nom, lire, maintenant, lu_a)
    if C.personnel_actif(reg):
        sortie["personnel"] = _entree(
            reg,
            "personnel",
            lambda: (lire_personnel(reg), maintenant.replace(microsecond=0)),
            maintenant,
            lu_a,
        )
    return {"format": 2 if C.complet(reg) else 1, "genere_le": lu_a, "sources": sortie}

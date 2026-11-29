"""Le comparateur chiffre par chiffre (A1-15) : il refait chaque source sans passer par sources.py."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.evaluateur import budget, cout
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.kanban import chemin_board
from empire_harnais.patron.documents import ErreurDocument
from empire_harnais.patron.passation import entete_de_carte
from empire_harnais.pulse.src_cron import etat_job
from empire_harnais.routines import effet as effet_routines
from empire_harnais.routines import etat as etat_routines

from . import commun as C

COUPEE = object()


def _flux(reg, quand):
    d = rg.dossier_flux(reg)
    if not d.is_dir():
        return COUPEE
    table = cout.charger_table(C.lire(reg, "prix"))
    out: dict[str, Any] = {
        "evenements": 0,
        "illisibles": 0,
        "par_type": {},
        "appels_modele": 0,
        "tokens_entree": 0,
        "tokens_sortie": 0,
        "cout_usd": 0.0,
        "appels_sans_cout": 0,
        "par_profil": {},
    }
    n = C.entier(reg, "flux.jours")
    jour = quand.astimezone().date()
    for k in range(n):
        f = d / f"{(jour - timedelta(days=k)).isoformat()}.jsonl"
        if not f.is_file():
            continue
        for ligne in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ligne.strip():
                continue
            try:
                e = json.loads(ligne)
            except ValueError:
                e = None
            if not isinstance(e, dict):
                out["illisibles"] += 1
                continue
            out["evenements"] += 1
            t = str(e.get("type", "?"))
            out["par_type"][t] = out["par_type"].get(t, 0) + 1
            if t != "appel_modele":
                continue
            te = e["tokens_entree"] if isinstance(e.get("tokens_entree"), int) else 0
            ts = e["tokens_sortie"] if isinstance(e.get("tokens_sortie"), int) else 0
            c = (
                e["cout_usd"]
                if C.est_nombre(e.get("cout_usd"))
                else cout.cout_appel(
                    usage={"input_tokens": te, "output_tokens": ts},
                    modele=e.get("modele"),
                    table=table,
                )
            )
            p = out["par_profil"].setdefault(
                str(e.get("profil", "?")),
                {
                    "appels_modele": 0,
                    "tokens_entree": 0,
                    "tokens_sortie": 0,
                    "cout_usd": 0.0,
                },
            )
            for x in (out, p):
                x["appels_modele"] += 1
                x["tokens_entree"] += te
                x["tokens_sortie"] += ts
                x["cout_usd"] = round(x["cout_usd"] + (c or 0), 8)
            out["appels_sans_cout"] += c is None
    return out


def _quetes(con, max_cartes):
    """Les quêtes et campagnes racines, leurs descendants comptés par statut (V20-3)."""
    rendu = []
    racines = con.execute(
        "SELECT id, body FROM tasks WHERE status != 'archived' AND id NOT IN "
        "(SELECT child_id FROM task_links) ORDER BY created_at, id"
    ).fetchall()
    for ident, corps in racines:
        try:
            entete = entete_de_carte(corps)
        except ErreurDocument:
            continue
        if entete is None or entete.niveau not in ("quete", "campagne"):
            continue
        par_statut = dict(
            con.execute(
                "WITH RECURSIVE d(id) AS (SELECT child_id FROM task_links WHERE parent_id = ? "
                "UNION SELECT l.child_id FROM task_links l JOIN d ON l.parent_id = d.id) "
                "SELECT status, COUNT(*) FROM tasks WHERE id IN (SELECT id FROM d) "
                "AND id != ? GROUP BY status",
                (ident, ident),
            )
        )
        rendu.append(
            {
                "cartes_ouvertes": sum(
                    n for st, n in par_statut.items() if st not in ("done", "archived")
                ),
                "cartes_finies": par_statut.get("done", 0),
            }
        )
    return rendu[:max_cartes]


def _tableau(reg, board):
    chemin = chemin_board(rg.dossier_hermes(reg), board)
    if not chemin.is_file():
        return COUPEE
    try:
        with C.ouvrir_copie(chemin, reg) as con:
            (cartes,) = con.execute("SELECT COUNT(*) FROM tasks").fetchone()
            par_statut = dict(
                con.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status")
            )
            ouv = "status NOT IN ('done', 'archived')"
            (ouvertes,) = con.execute(
                f"SELECT COUNT(*) FROM tasks WHERE {ouv}"
            ).fetchone()
            par_assigne = dict(
                con.execute(
                    "SELECT COALESCE(NULLIF(assignee, ''), 'sans_assigne'), COUNT(*) FROM tasks "
                    f"WHERE {ouv} GROUP BY 1"
                )
            )
            plus = {}
            if C.complet(reg):
                plus["quetes"] = _quetes(con, C.entier(reg, "tableau.max_cartes"))
                plus["par_projet"] = {
                    str(p): {"ouvertes": o, "finies": f}
                    for p, o, f in con.execute(
                        "SELECT project_id, "
                        "SUM(status NOT IN ('done', 'archived')), SUM(status = 'done') "
                        "FROM tasks WHERE project_id IS NOT NULL AND project_id != '' "
                        "GROUP BY project_id"
                    )
                }
    except (sqlite3.Error, OSError):
        return COUPEE
    return {
        "cartes": cartes,
        "ouvertes": ouvertes,
        "par_statut": par_statut,
        "par_assigne": par_assigne,
        **plus,
    }


def _couts(reg):
    f = C.chemin_couts(reg)
    try:
        lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return COUPEE
    for ligne in lignes[::-1]:
        try:
            d = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(d, dict):
            champs = C.lire(reg, "couts.champs")
            return {
                k: v
                for k, v in d.items()
                if k != "ts" and C.est_nombre(v) and (champs is None or k in champs)
            }
    return COUPEE


def _catalogue(reg, nom):
    try:
        d = C.lire_json(C.chemin_catalogue(reg, nom))
    except C.Coupee:
        return COUPEE
    r = d.get("resume") if isinstance(d, dict) else None
    if not isinstance(r, dict):
        return COUPEE
    if nom == "pulse":
        actives = {}
        if C.complet(reg):
            etats = [
                (c.get("par_etat") or {}).get("actif", 0)
                for c in (r.get("par_categorie") or {}).values()
            ]
            actives["actives"] = sum(n for n in etats if isinstance(n, int))
        return {
            **actives,
            "total": r.get("total", 0),
            "a_qualifier": len(r.get("a_qualifier", [])),
            "par_categorie": {
                k: v.get("total", 0) for k, v in r.get("par_categorie", {}).items()
            },
        }
    pt = {t: sum(p.values()) for t, p in r.items() if isinstance(p, dict)}
    return {
        "total": sum(pt.values()),
        "par_type": pt,
        "profils": len(d.get("profils") or []),
        "anomalies": len(d.get("anomalies") or []),
    }


def _personnel(reg):
    d = rg.dossier_personnel(reg)
    if not d.is_dir():
        return COUPEE
    f = d / "registre.jsonl"
    if not f.is_file():
        return {"fiches": 0}
    lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
    return {"fiches": sum(1 for ligne in lignes if ligne.strip())}


def _routines(reg):
    racine = rg.dossier_hermes(reg)
    magasins = [("default", racine / "cron" / "jobs.json")] + [
        (p.name, p / "cron" / "jobs.json") for p in sorted(racine.glob("profiles/*"))
    ]
    out = {"total": 0, "actives": 0, "en_echec": 0, "par_profil": {}}
    for profil, f in magasins:
        if not f.is_file():
            continue
        try:
            brut = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return COUPEE
        jobs = brut["jobs"] if isinstance(brut, dict) and "jobs" in brut else brut
        if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
            return COUPEE
        actifs = [j for j in jobs if etat_job(j) == "actif"]
        echecs = [
            j
            for j in actifs
            if isinstance(s := j.get("last_status"), str) and s.strip() and s != "ok"
        ]
        n = {"total": len(jobs), "actives": len(actifs), "en_echec": len(echecs)}
        out["par_profil"][profil] = n
        for cle, x in n.items():
            out[cle] += x
    return out if out["par_profil"] else COUPEE


def _effet(reg, quand):
    try:
        regl = effet_routines.lire_reglages(reg)
        recette = regl["recette"]
        if recette is None or not recette.is_file():
            return COUPEE
        verifies, total = effet_routines.compter_recette(recette, regl["statuts"])
        debut = regl["campagne"][0] if regl["campagne"] else None
        fichiers = effet_routines._fichiers(reg, debut, quand.astimezone().date())
        dep = budget.depense(fichiers=fichiers)
        foyer = rg.dossier_hermes(reg)
        orch = config.valeur(reg, "profils.orchestrateur", "default")
        if orch != "default":
            foyer = foyer / "profiles" / orch
        memoire = etat_routines.dossier_etat(reg, foyer) / "memoire.json"
        jours = {}
        if memoire.is_file():
            doc = json.loads(memoire.read_text(encoding="utf-8"))
            jours = ((doc or {}).get("effet") or {}).get("jours") or {}
    except (OSError, ValueError, AttributeError, TypeError):
        return COUPEE
    out = {
        "parcours_verifies": verifies,
        "parcours_total": total,
        "elements_verifies": verifies,
        "depense_usd": round(dep["depense_usd"], 8),
        "appels_sans_cout": dep["appels_sans_cout"],
        "burnup": [
            {"jour": j, "verifies": n, "prevus": total}
            for j, n in sorted(jours.items())[-regl["points"] :]
        ],
    }
    if verifies:
        out["cout_par_element_usd"] = round(dep["depense_usd"] / verifies, 8)
    return out


def _projets(reg):
    d = C.dossier_projets(reg)
    if not d.is_dir():
        return COUPEE
    vus, mauvaises = set(), 0
    for f in sorted(d.glob("*.md")):
        if not f.is_file():
            continue
        try:
            texte = f.read_text(encoding="utf-8")
            m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(\n|$)", texte, re.DOTALL)
            if texte.startswith("---") and not m:
                raise ValueError("en-tête ouvert")
            tete = yaml.safe_load(m.group(1)) if m else {}
            if not isinstance(tete, dict):
                raise ValueError("en-tête sans table")
        except (OSError, ValueError, yaml.YAMLError):
            mauvaises += 1
            continue
        ident = tete.get("id")
        ident = ident if isinstance(ident, str) and ident.strip() else f.stem
        if ident in vus:
            mauvaises += 1
        vus.add(ident)
    return {"total": len(vus), "illisibles": mauvaises}


def _refaire(reg, nom, quand):
    if nom == "routines":
        return _routines(reg)
    if nom == "effet":
        return _effet(reg, quand)
    if nom == "projets":
        return _projets(reg)
    if nom == "flux":
        return _flux(reg, quand)
    if nom.startswith("tableau:"):
        return _tableau(reg, nom.split(":", 1)[1])
    if nom == "couts":
        return _couts(reg)
    if nom in ("pulse", "armurerie"):
        return _catalogue(reg, nom)
    return _personnel(reg)


def _chiffres(obj, prefixe=""):
    out = {}
    if isinstance(obj, dict):
        items = obj.items()
    elif isinstance(obj, list):
        items = enumerate(obj)
    else:
        if C.est_nombre(obj):
            out[prefixe] = obj
        return out
    for k, v in items:
        out.update(_chiffres(v, f"{prefixe}.{k}" if prefixe else str(k)))
    return out


def comparer(instantane: dict, reg: dict) -> list[dict]:
    C.valider(reg)
    quand = datetime.fromisoformat(instantane["genere_le"])
    mots = C.motifs(reg)
    vues = instantane.get("sources", {})
    ecarts = []
    for nom in C.noms(reg):
        refait = _refaire(reg, nom, quand)
        s = vues.get(nom)
        attendu = "coupee" if refait is COUPEE else "lisible"
        if s is None:
            ecarts.append(
                {"source": nom, "chemin": "statut", "affiche": None, "attendu": attendu}
            )
            continue
        if (s.get("statut") == "coupee") != (refait is COUPEE):
            ecarts.append(
                {
                    "source": nom,
                    "chemin": "statut",
                    "affiche": s.get("statut"),
                    "attendu": attendu,
                }
            )
            continue
        if refait is COUPEE:
            continue
        a = _chiffres(s.get("valeur"))
        b = _chiffres(C.masquer_arbre(refait, mots))
        for chemin in sorted(set(a) | set(b)):
            x, y = a.get(chemin), b.get(chemin)
            if x is None or y is None or round(x, 8) != round(y, 8):
                ecarts.append(
                    {"source": nom, "chemin": chemin, "affiche": x, "attendu": y}
                )
    return ecarts

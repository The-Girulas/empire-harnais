"""L'instantané complet d'orion (V20-3 à V20-7) : les ajouts du Tableau et les sources neuves.

Rien du corps d'une carte, de `task_runs` ni d'une fiche n'entre dans l'instantané : seuls le
niveau du patron, la date d'échéance et la condition d'une porte en sortent.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.evaluateur import budget
from empire_harnais.flux import reglages as rg
from empire_harnais.patron import contrats
from empire_harnais.patron.documents import ErreurDocument
from empire_harnais.patron.passation import entete_de_carte
from empire_harnais.pulse.src_cron import etat_job
from empire_harnais.routines import effet as effet_routines
from empire_harnais.routines import etat as etat_routines
from empire_harnais.routines.tableau import Board, echeance

from . import commun as C
from .commun import Coupee

FERMES = ("done", "archived")
NIVEAUX_QUETE = ("quete", "campagne")
PORTE = re.compile(r"P[0-9]")
ENTETE = re.compile(r"---[ \t]*\n(.*?)\n---[ \t]*(\n|$)", re.DOTALL)


def lire_extras(con: sqlite3.Connection) -> dict[str, Any]:
    """Ce que le Tableau complet lit en plus : corps (pour l'en-tête seul), liens, runs."""
    runs: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for carte, fin, brut in con.execute(
        "SELECT task_id, ended_at, metadata FROM task_runs "
        "WHERE metadata IS NOT NULL AND ended_at IS NOT NULL ORDER BY ended_at, id"
    ):
        try:
            meta = json.loads(brut)
        except (TypeError, ValueError):
            continue
        if isinstance(meta, dict):
            runs.setdefault(str(carte), []).append((int(fin), meta))
    return {
        "corps": {str(i): b for i, b in con.execute("SELECT id, body FROM tasks")},
        "liens": [
            (str(p), str(c))
            for p, c in con.execute("SELECT parent_id, child_id FROM task_links")
        ],
        "runs": runs,
    }


def _niveau(corps: Any) -> str | None:
    try:
        entete = entete_de_carte(corps)
    except ErreurDocument:
        return None
    return entete.niveau if entete else None


def _descendants(racine: str, enfants: dict[str, list[str]]) -> set[str]:
    vus: set[str] = set()
    a_voir = list(enfants.get(racine, []))
    while a_voir:
        c = a_voir.pop()
        if c not in vus and c != racine:
            vus.add(c)
            a_voir.extend(enfants.get(c, []))
    return vus


def ajouter(
    v: dict[str, Any], lignes: list, extras: dict[str, Any], board: str, reg: dict
) -> None:
    """Pose `limite`, `manque`, `quetes` et `par_projet` sur la valeur d'un board (V20-3)."""
    mots = C.motifs(reg)
    titre_max = C.entier(reg, "tableau.titre_max")
    max_cartes = C.entier(reg, "tableau.max_cartes")
    fiches = Board(board, runs=extras["runs"])

    def limite(ident: str) -> str | None:
        jour = echeance(fiches, ident)
        return jour.isoformat() if jour else None

    for e in v["liste"]:
        e["limite"] = limite(e["id"])
        porte = e.get("porte")
        fiche = contrats.porte(porte) if isinstance(porte, str) else None
        ok = fiche is not None and PORTE.fullmatch(porte)
        e["manque"] = C.masquer(str(fiche["condition"]), mots) if ok else None
    for e in v["attente"]:
        e["limite"] = limite(e["id"])
    enfants: dict[str, list[str]] = {}
    for parent, enfant in extras["liens"]:
        enfants.setdefault(parent, []).append(enfant)
    sont_enfants = {enfant for _p, enfant in extras["liens"]}
    statut = {str(ligne[0]): ligne[3] for ligne in lignes}
    v["quetes"] = []
    for ligne in lignes:
        ident, titre, st = str(ligne[0]), ligne[1], ligne[3]
        niveau = _niveau(extras["corps"].get(ident))
        if ident in sont_enfants or st == "archived" or niveau not in NIVEAUX_QUETE:
            continue
        if len(v["quetes"]) >= max_cartes:
            break
        sous = [statut[d] for d in _descendants(ident, enfants) if d in statut]
        v["quetes"].append(
            {
                "id": ident,
                "nature": niveau,
                "titre": C.masquer(str(titre or ""), mots)[:titre_max],
                "statut": st,
                "cartes_ouvertes": sum(1 for s in sous if s not in FERMES),
                "cartes_finies": sum(1 for s in sous if s == "done"),
            }
        )
    v["par_projet"] = {}
    for ligne in lignes:
        projet, st = ligne[7], ligne[3]
        if projet:
            p = v["par_projet"].setdefault(str(projet), {"ouvertes": 0, "finies": 0})
            p["ouvertes"] += st not in FERMES
            p["finies"] += st == "done"


# ---------------------------------------------------------------- les routines (V20-5)


def _magasins(reg: dict) -> list[tuple[str, Path]]:
    racine = rg.dossier_hermes(reg)
    liste = [("default", racine / "cron" / "jobs.json")]
    profils = racine / "profiles"
    if profils.is_dir():
        liste += [(p.name, p / "cron" / "jobs.json") for p in sorted(profils.iterdir())]
    return [(nom, f) for nom, f in liste if f.is_file()]


def _echec(job: dict) -> bool:
    etat = job.get("last_status")
    return isinstance(etat, str) and bool(etat.strip()) and etat != "ok"


def lire_routines(reg: dict) -> tuple[dict, datetime]:
    magasins = _magasins(reg)
    if not magasins:
        raise Coupee("aucun magasin de routines")
    valeur: dict[str, Any] = {"total": 0, "actives": 0, "en_echec": 0, "par_profil": {}}
    heure = 0.0
    for profil, f in magasins:
        brut = C.lire_json(f)
        jobs = brut.get("jobs") if isinstance(brut, dict) else brut
        if not isinstance(jobs, list) or not all(isinstance(j, dict) for j in jobs):
            raise Coupee("un magasin de routines n'a pas la forme attendue")
        actives = [j for j in jobs if etat_job(j) == "actif"]
        compte = {
            "total": len(jobs),
            "actives": len(actives),
            "en_echec": sum(1 for j in actives if _echec(j)),
        }
        valeur["par_profil"][profil] = compte
        for cle, n in compte.items():
            valeur[cle] += n
        heure = max(heure, f.stat().st_mtime)
    return valeur, C.depuis_epoque(heure)


# ---------------------------------------------------------------- l'effet (V20-6)


def foyer(reg: dict) -> Path:
    orchestrateur = config.valeur(
        reg, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
    )
    racine = rg.dossier_hermes(reg)
    return racine if orchestrateur == "default" else racine / "profiles" / orchestrateur


def _depense(reg: dict, regl: dict, maintenant: datetime) -> tuple[float, int]:
    """(dépense, appels sans coût) du début de `effet.campagne`, tout le flux si elle est
    nulle, jusqu'au jour de l'instantané inclus (V20-6)."""
    debut = regl["campagne"][0] if regl["campagne"] else None
    jour = effet_routines._jour(maintenant.timestamp())
    rendu = budget.depense(fichiers=effet_routines._fichiers(reg, debut, jour))
    return rendu["depense_usd"], rendu["appels_sans_cout"]


def lire_effet(reg: dict, maintenant: datetime) -> tuple[dict, datetime]:
    regl = effet_routines.lire_reglages(reg)
    if regl["recette"] is None:
        raise Coupee("effet.recette n'est pas réglé")
    if not regl["recette"].is_file():
        raise Coupee("le registre de recette est absent")
    verifies, total = effet_routines.compter_recette(regl["recette"], regl["statuts"])
    depense, sans_cout = _depense(reg, regl, maintenant)
    memoire = etat_routines.dossier_etat(reg, foyer(reg)) / "memoire.json"
    jours: Any = {}
    if memoire.is_file():
        brut = C.lire_json(memoire)
        if not isinstance(brut, dict):
            raise Coupee("la mémoire des routines est illisible")
        bloc = brut.get("effet")
        jours = bloc.get("jours") if isinstance(bloc, dict) else {}
    jours = jours if isinstance(jours, dict) else {}
    burnup = [
        {"jour": str(j), "verifies": n, "prevus": total}
        for j, n in sorted(jours.items())[-regl["points"] :]
        if isinstance(n, int) and not isinstance(n, bool)
    ]
    valeur = {
        "parcours_verifies": verifies,
        "parcours_total": total,
        "elements_verifies": verifies,
        "depense_usd": round(depense, 8),
        "appels_sans_cout": sans_cout,
        "cout_par_element_usd": round(depense / verifies, 8) if verifies else None,
        "burnup": burnup,
    }
    return valeur, C.depuis_epoque(regl["recette"].stat().st_mtime)


# ---------------------------------------------------------------- les projets (V20-7)


def _note(texte: str) -> dict[str, Any] | None:
    """L'en-tête YAML d'une note : {} sans en-tête, None s'il ne se lit pas."""
    if not texte.startswith("---"):
        return {}
    m = ENTETE.match(texte)
    if not m:
        return None
    try:
        entete = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return None
    return entete if isinstance(entete, dict) else None


def lire_projets(reg: dict) -> tuple[dict, datetime | None]:
    dossier = C.dossier_projets(reg)
    if not dossier.is_dir():
        raise Coupee("le dossier des notes de projet est absent")
    titre_max = C.entier(reg, "tableau.titre_max")
    mots = C.motifs(reg)
    notes = sorted(p for p in dossier.glob("*.md") if p.is_file())
    liste: dict[str, str] = {}
    illisibles = 0
    for f in notes:
        try:
            entete = _note(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            entete = None
        ident = (entete or {}).get("id")
        ident = ident if isinstance(ident, str) and ident.strip() else f.stem
        if entete is None or ident in liste:
            illisibles += 1
            continue
        titre = entete.get("titre")
        titre = titre if isinstance(titre, str) and titre.strip() else f.stem
        liste[ident] = C.masquer(titre, mots)[:titre_max]
    valeur = {
        "total": len(liste),
        "illisibles": illisibles,
        "liste": [{"id": i, "titre": t} for i, t in sorted(liste.items())],
    }
    heure = max((f.stat().st_mtime for f in notes), default=None)
    return valeur, None if heure is None else C.depuis_epoque(heure)

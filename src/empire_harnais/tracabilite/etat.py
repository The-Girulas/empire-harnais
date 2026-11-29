"""R95 : l'état de la campagne recalculé depuis zéro, et le diff de deux états.

Les sources sont le Tableau (en mode `ro`) et les fichiers `AAAA-MM-JJ.jsonl` du flux. Aucun
curseur, aucun état tenu n'est lu. « Dernière » suit le `ts`, puis le nom du fichier, puis
l'ordre des lignes.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import datetime
from typing import Any, NamedTuple

from empire_harnais.flux import reglages as rg

from . import reglages as rt
from . import tableau

JOUR_DU_FLUX = re.compile(r"\d{4}-\d{2}-\d{2}\.jsonl")
REQUETE_STATUTS = "SELECT id, status FROM tasks ORDER BY id"
SANS_PROFIL = "sans_profil"
TOLERANCE = 1e-6


class Ligne(NamedTuple):
    ts: datetime
    fichier: str
    rang: int
    champs: dict[str, Any]


def _ligne(brut: str, fichier: str, rang: int) -> Ligne | None:
    try:
        champs = json.loads(brut)
        ts = champs.get("ts") if isinstance(champs, dict) else None
        date = datetime.fromisoformat(ts) if isinstance(ts, str) else None
    except (ValueError, RecursionError):
        return None
    if date is None or date.tzinfo is None:
        return None
    return Ligne(date, fichier, rang, champs)


def lire_flux(reglages: dict[str, Any]) -> tuple[list[Ligne], int]:
    """Les lignes valides du flux, dans l'ordre du temps, et le nombre de lignes illisibles."""
    dossier = rg.dossier_flux(reglages)
    lignes: list[Ligne] = []
    illisibles = 0
    if dossier.is_dir():
        for fichier in sorted(dossier.iterdir()):
            if not JOUR_DU_FLUX.fullmatch(fichier.name) or not fichier.is_file():
                continue
            texte = fichier.read_bytes().decode("utf-8", errors="replace")
            for rang, brut in enumerate(texte.split("\n")):
                if not brut.strip():
                    continue
                ligne = _ligne(brut, fichier.name, rang)
                if ligne is None:
                    illisibles += 1
                else:
                    lignes.append(ligne)
    lignes.sort(key=lambda x: (x.ts, x.fichier, x.rang))
    return lignes, illisibles


def _texte(valeur: Any) -> str | None:
    return valeur if isinstance(valeur, str) and valeur else None


def _cartes(
    reglages: dict[str, Any], boards: list[str], lignes: list[Ligne]
) -> dict[str, dict[str, dict[str, Any]]]:
    cartes: dict[str, dict[str, dict[str, Any]]] = {b: {} for b in boards}
    for board in boards:
        for ident, statut in tableau.lire(reglages, board, REQUETE_STATUTS):
            cartes[board][str(ident)] = {"statut": statut, "etat": None, "etape": None}
    for ligne in lignes:
        board, carte = (
            _texte(ligne.champs.get("board")),
            _texte(ligne.champs.get("carte")),
        )
        if board not in cartes or carte is None:
            continue
        entree = cartes[board].setdefault(
            carte, {"statut": None, "etat": None, "etape": None}
        )
        if ligne.champs.get("type") == "carte":
            entree["etat"] = _texte(ligne.champs.get("statut"))
        if ligne.champs.get("etape") is not None:
            entree["etape"] = ligne.champs["etape"]
    return cartes


def _depenses(lignes: list[Ligne]) -> dict[str, float]:
    par_profil: dict[str, list[float]] = {}
    for ligne in lignes:
        cout = ligne.champs.get("cout_usd")
        if isinstance(cout, bool) or not isinstance(cout, (int, float)):
            continue
        if not math.isfinite(cout):
            continue
        profil = _texte(ligne.champs.get("profil")) or SANS_PROFIL
        par_profil.setdefault(profil, []).append(float(cout))
    return {p: round(math.fsum(v), 6) for p, v in par_profil.items()}


def _irreversibles(lignes: list[Ligne]) -> dict[str, int]:
    compte: Counter[str] = Counter()
    for ligne in lignes:
        statut = ligne.champs.get("statut")
        if (
            ligne.champs.get("type") == "irreversible"
            and isinstance(statut, str)
            and statut.startswith("permis_")
        ):
            compte[_texte(ligne.champs.get("profil")) or SANS_PROFIL] += 1
    return dict(compte)


def _portes(lignes: list[Ligne]) -> dict[str, int]:
    compte: Counter[str] = Counter()
    for ligne in lignes:
        porte = _texte(ligne.champs.get("porte"))
        if (
            ligne.champs.get("type") == "porte"
            and ligne.champs.get("statut") == "bloque"
            and porte
        ):
            compte[porte] += 1
    return dict(compte)


def calculer(reglages: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """L'état recalculé et le nombre de lignes illisibles du flux."""
    boards = rt.boards(reglages)
    lignes, illisibles = lire_flux(reglages)
    etat = {
        "cartes": _cartes(reglages, boards, lignes),
        "depenses": _depenses(lignes),
        "irreversibles": _irreversibles(lignes),
        "portes": _portes(lignes),
    }
    return etat, illisibles


def calculer_etat(reglages: dict[str, Any]) -> dict[str, Any]:
    """L'état de la campagne, recalculé du seul Tableau et du flux ; il n'écrit rien."""
    return calculer(reglages)[0]


# ---------------------------------------------------------------- le diff


def _nombre(valeur: Any) -> bool:
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)


def _egaux(a: Any, b: Any) -> bool:
    if _nombre(a) and _nombre(b):
        return abs(a - b) <= TOLERANCE
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_egaux(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_egaux(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def _ecart(chemin: list[str], sorte: str, tenu: Any, calcule: Any) -> dict[str, Any]:
    return {"chemin": chemin, "sorte": sorte, "tenu": tenu, "calcule": calcule}


def _comparer(tenu: Any, calcule: Any, chemin: list[str], sortie: list) -> None:
    if isinstance(tenu, dict) and isinstance(calcule, dict):
        for cle in sorted(tenu.keys() | calcule.keys(), key=str):
            suite = [*chemin, str(cle)]
            if cle not in calcule:
                sortie.append(_ecart(suite, "absent_du_calcul", tenu[cle], None))
            elif cle not in tenu:
                sortie.append(_ecart(suite, "absent_du_tenu", None, calcule[cle]))
            else:
                _comparer(tenu[cle], calcule[cle], suite, sortie)
    elif not _egaux(tenu, calcule):
        sortie.append(_ecart(chemin, "different", tenu, calcule))


def comparer(tenu: Any, calcule: Any) -> list[dict[str, Any]]:
    """Les écarts entre l'état tenu et l'état calculé, triés par chemin ; vide si égaux."""
    sortie: list[dict[str, Any]] = []
    _comparer(tenu, calcule, [], sortie)
    sortie.sort(key=lambda e: e["chemin"])
    return sortie

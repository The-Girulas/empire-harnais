"""Les réglages du module traçabilité, lus par leur nom pointé entier, et les zones interdites.

Chaque clé absente vaut son défaut ; une valeur hors de sa forme lève `config.ReglagesInvalides`,
dont le motif nomme la clé. Un chemin relatif d'un réglage part de `chemins.empire`.
Les défauts sont dans ce code : le module n'a pas de `defauts.yaml`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

CLE_RECETTE = "tracabilite.recette"
CLE_BOARDS = "tracabilite.boards"
CLE_STATUTS_IGNORES = "tracabilite.statuts_ignores"
CLE_TESTS = "tracabilite.tests"
CLE_EXPLICATIONS = "tracabilite.explications"
CLE_TENU = "tracabilite.rejeu.tenu"
CLE_ARCHIVE = "tracabilite.revue.archive"
CLE_TAILLE_MAX = "tracabilite.revue.taille_max"
CLE_QUESTIONS = "tracabilite.revue.questions"

STATUTS_IGNORES_DEFAUT = ("archived",)
TAILLE_MAX_DEFAUT = 200000
QUESTIONS_DEFAUT = (
    "Construit-on toujours ce qui a été demandé ?",
    "Que manque-t-il ?",
    "Qu'y a-t-il en trop ?",
)
DOSSIER_ARCHIVE_DEFAUT = "revues-intention"

NOM_DE_BOARD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def refus(cle: str, valeur: Any, attendu: str) -> config.ReglagesInvalides:
    return config.ReglagesInvalides([config.Erreur(cle, valeur, attendu)])


def _texte_plein(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _liste_de_textes(reglages: dict[str, Any], cle: str, attendu: str) -> list[str]:
    valeur = config.valeur(reglages, cle, None)
    if not isinstance(valeur, (list, tuple)) or not all(
        isinstance(x, str) for x in valeur
    ):
        raise refus(cle, valeur, attendu)
    return list(valeur)


def chemin_ou_nul(reglages: dict[str, Any], cle: str) -> str | None:
    valeur = config.valeur(reglages, cle, None)
    if valeur is None:
        return None
    if not _texte_plein(valeur):
        raise refus(cle, valeur, "un chemin (chaîne non vide) ou nul")
    return valeur


def boards(reglages: dict[str, Any]) -> list[str]:
    """`tracabilite.boards`, sinon `[boards.campagne]` ; les deux nuls : ValueError."""
    attendu = "une liste non vide de noms de board, ou nul"
    valeur = config.valeur(reglages, CLE_BOARDS, None)
    if valeur is None:
        campagne = config.valeur(reglages, "boards.campagne", None)
        if campagne is None:
            raise ValueError(
                f"{CLE_BOARDS} : aucun board réglé (ni lui ni boards.campagne)"
            )
        valeur = [campagne]
    if not isinstance(valeur, (list, tuple)) or not valeur:
        raise refus(CLE_BOARDS, valeur, attendu)
    for nom in valeur:
        if not isinstance(nom, str) or not NOM_DE_BOARD.fullmatch(nom):
            raise refus(CLE_BOARDS, valeur, attendu)
    return list(dict.fromkeys(valeur))


def statuts_ignores(reglages: dict[str, Any]) -> frozenset[str]:
    if config.valeur(reglages, CLE_STATUTS_IGNORES, None) is None:
        return frozenset(STATUTS_IGNORES_DEFAUT)
    return frozenset(
        _liste_de_textes(reglages, CLE_STATUTS_IGNORES, "une liste de chaînes")
    )


def motifs_de_tests(reglages: dict[str, Any]) -> list[str]:
    if config.valeur(reglages, CLE_TESTS, None) is None:
        return []
    return _liste_de_textes(reglages, CLE_TESTS, "une liste de globs (chaînes)")


def taille_max(reglages: dict[str, Any]) -> int:
    valeur = config.valeur(reglages, CLE_TAILLE_MAX, TAILLE_MAX_DEFAUT)
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        raise refus(CLE_TAILLE_MAX, valeur, "un entier, au moins 1")
    return valeur


def questions(reglages: dict[str, Any]) -> list[str]:
    valeur = config.valeur(reglages, CLE_QUESTIONS, None)
    if valeur is None:
        return list(QUESTIONS_DEFAUT)
    if (
        not isinstance(valeur, (list, tuple))
        or not valeur
        or not all(_texte_plein(q) for q in valeur)
    ):
        raise refus(CLE_QUESTIONS, valeur, "une liste non vide de chaînes non vides")
    return list(valeur)


# ---------------------------------------------------------------- les chemins


def empire(reglages: dict[str, Any]) -> Path:
    return rg.dossier_empire(reglages)


def resoudre(reglages: dict[str, Any], brut: str | os.PathLike[str]) -> Path:
    """Un chemin de réglage ou de pièce : `~` développé, relatif à `chemins.empire`."""
    chemin = Path(os.path.expanduser(os.fspath(brut)))
    return chemin if chemin.is_absolute() else empire(reglages) / chemin


def zones_interdites(reglages: dict[str, Any]) -> list[Path]:
    """Hermes, le dossier personnel et le banc caché, liens résolus."""
    cle = "chemins.banc_cache"
    banc = config.valeur(reglages, cle, config.du_socle(cle))
    zones = [
        rg.dossier_hermes(reglages),
        rg.dossier_personnel(reglages),
        Path(os.path.expanduser(str(banc))),
    ]
    return [z.resolve() for z in zones]


def sous(chemin: Path, zone: Path) -> bool:
    resolu = chemin.resolve()
    return resolu == zone or zone in resolu.parents


def dans_une_zone(chemin: Path, zones: list[Path]) -> bool:
    return any(sous(chemin, z) for z in zones)

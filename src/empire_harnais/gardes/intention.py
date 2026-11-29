"""Le bloc d'intention d'une carte neuve (V22-9) : lire, hors de l'en-tête, les lignes demandées.

Une ligne est présente sous l'une des deux formes : `<nom> : <texte non vide>`, ou un titre
`#... <nom>` suivi d'une ligne non vide qui n'est pas un titre. La comparaison se fait en NFC,
sans casse, `’` valant `'`. Les marques `#`, `-`, `*`, `>` et les blancs avant le nom sont
ignorés, et des `*` après lui.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

BLANCS_DE_TETE = re.compile(r"\A[\s﻿]+")
MARQUES = " \t-*>#"
TITRE = re.compile(r"^[\s>*-]*#")


def _norme(texte: str) -> str:
    return unicodedata.normalize("NFC", texte).replace("’", "'").casefold()


def sans_entete(corps: str) -> str:
    """Le corps sans son en-tête `---` ... `---` de tête (le corps entier s'il n'en a pas)."""
    texte = BLANCS_DE_TETE.sub("", corps)
    lignes = texte.splitlines()
    if not lignes or lignes[0].strip() != "---":
        return texte
    for i, ligne in enumerate(lignes[1:], start=1):
        if ligne.strip() == "---":
            return "\n".join(lignes[i + 1 :])
    return ""


def _forme_deux_points(ligne: str, nom: str) -> bool:
    reste = ligne.lstrip(MARQUES)
    if not reste.startswith(nom):
        return False
    reste = reste[len(nom) :].lstrip("*").lstrip()
    return reste.startswith(":") and bool(reste[1:].strip())


def _forme_titre(lignes: list[str], i: int, nom: str) -> bool:
    if not TITRE.match(lignes[i]):
        return False
    if lignes[i].lstrip(MARQUES).rstrip("* \t") != nom:
        return False
    for suivante in lignes[i + 1 :]:
        if suivante.strip():
            return not TITRE.match(suivante)
    return False


def manques(corps: str, noms: Iterable[str]) -> list[str]:
    """Les noms d'intention qu'aucune ligne du corps (hors en-tête) ne porte, dans l'ordre."""
    lignes = [_norme(x) for x in sans_entete(corps).splitlines()]
    absents = []
    for nom in noms:
        n = _norme(nom).strip()
        present = any(
            _forme_deux_points(x, n) or _forme_titre(lignes, i, n)
            for i, x in enumerate(lignes)
        )
        if not present:
            absents.append(nom)
    return absents

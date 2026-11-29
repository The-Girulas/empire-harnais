"""Le diagnostic du Juriste : dates, citations de droit, chronologie, nom d'une pièce, liens.

Les écarts viennent de sa fiche d'arme (`[source privée]` de la
campagne). Critères C6-2 à C6-6.
"""

from __future__ import annotations

import os
import re

from .commun import Index, avis, date_existe, lignes_lues_md, nfc
from .notes import liens_morts

DOSSIER_PIECES = "PIECES"
NOM_CHRONOLOGIE = "CHRONOLOGIE.md"

# ---------------------------------------------------------------- C6-2, les dates

_MOTS_ECHEANCE = re.compile(
    r"échéance|echeance|date limite|délai|delai|au plus tard", re.IGNORECASE
)
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_NUMERIQUE = r"(?<!\d)\d{1,2}([/.-])\d{1,2}\1(?:\d{4}|\d{2})(?!\d)"
_MOIS = (
    "janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre"
    "|novembre|décembre"
)
_EN_LETTRES = rf"(?<!\d)\d{{1,2}}(?:er)?\s+(?i:{_MOIS})\b(?:\s+\d{{4}}(?!\d))?"
_HORS_FORMAT = re.compile(rf"{_NUMERIQUE}|{_EN_LETTRES}")


def _dates(numero: int, ligne: str) -> list[dict]:
    trouves = []
    if _MOTS_ECHEANCE.search(ligne):
        for m in _HORS_FORMAT.finditer(ligne):
            trouves.append(
                avis(
                    "date_hors_format",
                    numero,
                    m.group(0),
                    "date d'échéance hors de la forme AAAA-MM-JJ",
                )
            )
    for m in _ISO.finditer(ligne):
        if not date_existe(int(m.group(1)), int(m.group(2)), int(m.group(3))):
            trouves.append(
                avis(
                    "date_impossible",
                    numero,
                    m.group(0),
                    "cette date n'existe pas au calendrier",
                )
            )
    return trouves


# ---------------------------------------------------------------- C6-3, les citations

_CITATION = re.compile(
    r"(?:(?i:\barticle\s+|\bart\.\s*)(?:[LRD]\.?\s*)?\d+(?:-\d+)*)"
    r"|(?:n°\s*\d{2}-\d{2}\.\d{3}(?!\d))"
    r"|(?:\bECLI:[A-Za-z]{2}:[A-Za-z0-9]+:\d{4}:[A-Za-z0-9.]*\d)"
)
_ADRESSE = re.compile(r"https?://")
_CONSULTATION = re.compile(
    r"consult(?:ée|é|e)\s+le\s+\d{4}-\d{2}-\d{2}(?!\d)", re.IGNORECASE
)


def citations(ligne: str) -> list[str]:
    """L'objet de chaque citation de la ligne : son texte, blancs réduits à un espace."""
    return [re.sub(r"\s+", " ", m.group(0)) for m in _CITATION.finditer(ligne)]


def _citations(numero: int, ligne: str) -> list[dict]:
    objets = citations(ligne)
    if not objets:
        return []
    trouves = []
    if not _ADRESSE.search(ligne):
        trouves += [
            avis(
                "citation_sans_adresse",
                numero,
                objet,
                "citation sans adresse http:// ou https:// sur sa ligne",
            )
            for objet in objets
        ]
    if not _CONSULTATION.search(ligne):
        trouves += [
            avis(
                "citation_sans_consultation",
                numero,
                objet,
                "citation sans « consulté le AAAA-MM-JJ » sur sa ligne",
            )
            for objet in objets
        ]
    return trouves


# ---------------------------------------------------------------- C6-4, la chronologie

_ENTREE = re.compile(r"^\s*(?:[-*+]\s+|\|\s*)\d{4}-\d{2}-\d{2}(?!\d)")
_SOURCE = re.compile(r"\bsource ?:\s*[^\s|]", re.IGNORECASE)
_LIEN = re.compile(r"\[\[[^\[\]\n]*[^\[\]\s][^\[\]\n]*\]\]")


def _chronologie(numero: int, ligne: str) -> list[dict]:
    if not _ENTREE.match(ligne) or _SOURCE.search(ligne) or _LIEN.search(ligne):
        return []
    return [
        avis(
            "chronologie_sans_source",
            numero,
            ligne.strip(),
            "entrée de chronologie sans « source : » ni lien [[...]]",
        )
    ]


# ---------------------------------------------------------------- C6-5, le nom d'une pièce


def _mot(texte: str) -> bool:
    """Un mot de minuscules (accents admis) ou de chiffres."""
    return bool(texte) and all(c.islower() or c in "0123456789" for c in texte)


def nom_de_piece_valide(nom: str) -> bool:
    """`AAAA-MM-JJ-type-description.ext` : une date qui existe, au moins deux mots séparés
    par `-`, un point et une extension (C6-5)."""
    nom = nfc(nom)
    base, point, extension = nom.rpartition(".")
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})-(.+)", base) if point else None
    if m is None or not _mot(extension):
        return False
    if not date_existe(int(m.group(1)), int(m.group(2)), int(m.group(3))):
        return False
    mots = m.group(4).split("-")
    return len(mots) >= 2 and all(_mot(x) for x in mots)


def est_piece(chemin: str) -> bool:
    """Vrai si un dossier parent du fichier s'appelle exactement `PIECES`."""
    parents = os.path.dirname(os.path.abspath(chemin)).split(os.sep)
    return DOSSIER_PIECES in parents


def _piece(chemin: str) -> list[dict]:
    nom = os.path.basename(chemin)
    if nom_de_piece_valide(nom):
        return []
    return [
        avis(
            "piece_hors_format",
            0,
            nom,
            "nom de pièce hors de la forme AAAA-MM-JJ-type-description.ext",
        )
    ]


# ---------------------------------------------------------------- le diagnostic


def lit_le_texte(chemin: str) -> bool:
    return chemin.endswith(".md")


def concerne(chemin: str) -> bool:
    return lit_le_texte(chemin) or est_piece(chemin)


def diagnostiquer(chemin: str, texte: str, index: Index) -> list[dict]:
    """Les avis du Juriste sur un fichier et son texte ; le texte n'est lu que pour un `.md`."""
    trouves = _piece(chemin) if est_piece(chemin) else []
    if not lit_le_texte(chemin):
        return trouves
    chronologie = os.path.basename(chemin) == NOM_CHRONOLOGIE
    for numero, ligne in lignes_lues_md(texte):
        trouves += _dates(numero, ligne)
        trouves += _citations(numero, ligne)
        if chronologie:
            trouves += _chronologie(numero, ligne)
        trouves += liens_morts(numero, ligne, index)
    return trouves

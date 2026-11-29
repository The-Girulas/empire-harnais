"""La SOUL de la Maréchale : ses sections, sa mesure en pages, et les motifs de refus.

Une SOUL est jugée par `motifs_de_refus` : une liste vide veut dire acceptée. Chaque motif
commence par son nom (« section », « page », « contenu », « noyau », « plafond d'outils »,
« outil interdit »), puis dit ce qui manque.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Une page vaut 500 mots ; un mot est une suite que sépare str.split() (A1-2, arbitrage C3).
MOTS_PAR_PAGE = 500

ROLE = "## Mon rôle"
JAMAIS = "## Ce que je ne fais jamais"
OUTILS = "## Mes outils"
CLASSEMENT = "## Le classement"
ROUTAGE = "## Le routage des cartes"
REGLE = "## La règle de la Maréchale"
NIVEAUX = "## Les niveaux d'alerte"
INDEX = "## L'index de mes skills"
TITRES = (ROLE, JAMAIS, OUTILS, CLASSEMENT, ROUTAGE, REGLE, NIVEAUX, INDEX)

# Décision du 18/11, « Amadeus maîtresse du Mac » : un terminal local, qui porte aussi
# `process_manage` (toolsets.py:102 de Hermes) ; pas d'exécution de code. Décision du 19/11,
# « Navigateur à la demande » : le navigateur se charge à la demande, jamais en ensemble permanent.
PHRASE_OUTILS = "Le terminal, local."
OUTILS_INTERDITS = (
    "execute_code",
    "code_execution",
    "browser",
    "navigateur",
)
# Les lignes hors liste que « Mes outils » porte (décision du 19/11) : le navigateur à la demande,
# l'exécution de code coupée.
_NAVIGATEUR_A_LA_DEMANDE = ("navigateur", "à la demande")
_CODE_COUPE = re.compile(
    r"\b(pas|ni|jamais|aucune?|sans)\b[^.\n]*exécution de code"
    r"|exécution de code[^.\n]*\bcoupée\b",
    re.IGNORECASE,
)
# Ce que chaque section doit nommer (sans égard à la casse).
EXIGES = {
    ROLE: ("classer", "cadrer", "affecter", "suivre", "briefer", "apprendre"),
    JAMAIS: (
        "produire",
        "trancher l'irréversible",
        "parler au-dehors",
        "réécrire un critère",
        "kanban_create",
    ),
    OUTILS: (PHRASE_OUTILS,),
    CLASSEMENT: (
        "patron",
        "fiche de classement",
        "carte racine",
        "kanban_create",
        "parents",
    ),
    ROUTAGE: ("assignee", "skipped_nonspawnable", "parents"),
    REGLE: ("général", "playbook"),
}
INTERDITS = {CLASSEMENT: ("decompose",)}
_ENTREE_INDEX = re.compile(r"^- `([^`]+)` : \S")


@dataclass(frozen=True)
class Bornes:
    """Les réglages qui jugent une SOUL, lus dans empire.yaml."""

    pages: int
    noyau: tuple[str, ...]
    plafond: int
    seuil: int


def _nom(titre: str) -> str:
    return titre.lstrip("#").strip()


def sections(texte: str) -> dict[str, str]:
    """Le corps de chaque section de niveau 2, par sa ligne de titre (la première l'emporte)."""
    corps: dict[str, list[str]] = {}
    courant: list[str] | None = None
    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            titre = ligne.rstrip()
            courant = None if titre in corps else corps.setdefault(titre, [])
        elif courant is not None:
            courant.append(ligne)
    return {titre: "\n".join(lignes) for titre, lignes in corps.items()}


def elements(corps: str) -> list[str]:
    """Les éléments de liste d'un corps : une ligne qui commence par `- `."""
    return [ligne for ligne in corps.splitlines() if ligne.startswith("- ")]


def nombres(texte: str) -> set[str]:
    """Les nombres écrits en chiffres ; « D3 » ou « N2 » n'en sont pas."""
    return set(re.findall(r"\b\d+\b", texte))


def mots(texte: str) -> int:
    return len(texte.split())


def noms_de_l_index(texte: str) -> list[str] | None:
    """Les noms de l'index des skills, dans leur ordre ; None si la section manque."""
    corps = sections(texte).get(INDEX)
    if corps is None:
        return None
    trouves = (_ENTREE_INDEX.match(ligne) for ligne in corps.splitlines())
    return [m.group(1) for m in trouves if m]


def motifs_de_refus(texte: str, bornes: Bornes) -> list[str]:
    """Les motifs de refus d'une SOUL, un par manque ; vide si elle est acceptée."""
    corps = sections(texte)
    return [
        *_titres(texte, corps),
        *_page(texte, bornes),
        *_contenus(corps, bornes),
        *_outils(corps.get(OUTILS), bornes),
    ]


def _titres(texte: str, corps: dict[str, str]) -> list[str]:
    motifs = []
    premiere = next((x for x in texte.splitlines() if x.strip()), "")
    if not premiere.startswith("# "):
        motifs.append("section : titre de niveau 1 absent en tête")
    motifs += [f"section : « {_nom(t)} » absente" for t in TITRES if t not in corps]
    presents = [t for t in corps if t in TITRES]
    attendus = [t for t in TITRES if t in corps]
    ecart = next((i for i, t in enumerate(presents) if t != attendus[i]), None)
    if ecart is not None:
        motifs.append(
            f"section : « {_nom(presents[ecart])} » hors de son ordre, "
            f"« {_nom(attendus[ecart])} » attendue à sa place"
        )
    return motifs


def _page(texte: str, bornes: Bornes) -> list[str]:
    compte, borne = mots(texte), MOTS_PAR_PAGE * bornes.pages
    if compte <= borne:
        return []
    return [
        f"page : {compte} mots, au-delà de {borne} ({bornes.pages} page(s) de {MOTS_PAR_PAGE})"
    ]


def _contenus(corps: dict[str, str], bornes: Bornes) -> list[str]:
    motifs = []
    for titre, exiges in EXIGES.items():
        if titre in corps:
            bas = corps[titre].lower()
            motifs += [
                f"contenu : « {mot} » absent de « {_nom(titre)} »"
                for mot in exiges
                if mot.lower() not in bas
            ]
    for titre, interdits in INTERDITS.items():
        bas = corps.get(titre, "").lower()
        motifs += [
            f"contenu : « {mot} » interdit dans « {_nom(titre)} »"
            for mot in interdits
            if mot in bas
        ]
    if REGLE in corps and str(bornes.seuil) not in nombres(corps[REGLE]):
        motifs.append(f"contenu : le seuil {bornes.seuil} absent de « {_nom(REGLE)} »")
    return motifs


def _lignes_hors_liste(corps: str) -> list[str]:
    """Les manques de « Mes outils » sur le navigateur à la demande et l'exécution de code coupée."""
    hors = [
        x.lower() for x in corps.splitlines() if x.strip() and not x.startswith("- ")
    ]
    motifs = []
    if not any(all(mot in x for mot in _NAVIGATEUR_A_LA_DEMANDE) for x in hors):
        motifs.append(
            "contenu : le navigateur « à la demande », hors liste, absent de « Mes outils »"
        )
    if not any(_CODE_COUPE.search(x) for x in hors):
        motifs.append(
            "contenu : l'exécution de code coupée (« exécution de code »), absente de « Mes outils »"
        )
    return motifs


def _outils(corps: str | None, bornes: Bornes) -> list[str]:
    if corps is None:
        return []
    liste = elements(corps)
    motifs = []
    noyau = [x for x in liste if x.startswith("- Le noyau")]
    if len(noyau) != 1:
        motifs.append(
            f"noyau : {len(noyau)} élément(s) commencent par « Le noyau », un seul attendu"
        )
    else:
        motifs += [
            f"noyau : « {outil} » absent de l'élément du noyau"
            for outil in bornes.noyau
            if outil not in noyau[0]
        ]
    if len(liste) > bornes.plafond:
        motifs.append(
            f"plafond d'outils : {len(liste)} éléments, au-delà de {bornes.plafond}"
        )
    motifs += _lignes_hors_liste(corps)
    for ligne in liste:
        motifs += [
            f"outil interdit : {outil} (« {ligne} »)"
            for outil in OUTILS_INTERDITS
            if outil in ligne.lower()
        ]
    return motifs

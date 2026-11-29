"""L'écart entre un catalogue et l'inventaire de J0 (C3-10 à C3-12).

La base est `[source privée]` (dépôt de la campagne). Deux tableaux y comptent :
- celui du § 1, d'en-tête `| Catégorie | <profils...> | Source |` : cinq lignes, le premier
  entier de chaque cellule (`LIGNES_J0`) ;
- le premier tableau d'en-tête `| Nom | Profil | ... |` (§ 4) : les serveurs MCP nommés.

`outil` et `modele` n'ont pas de base en J0 : ils vont sous `sans_base`, jamais en écart.

Un écart porte `type`, `profil`, `cle`, `j0`, `catalogue`, `explique` et `raison`. Trois sortes :
un compte qui diffère (`cle` vaut `compte`, deux entiers) ; un serveur MCP nommé d'un seul côté
(`cle` est son `id`, deux booléens) ; un profil d'un seul côté (`type` et `cle` valent `profil`,
deux booléens ; ses comptes ne sont pas comparés).

Les explications : `explications: [{type, profil, cle, raison}]` ; `type` et `raison` exigés,
`profil` ou `cle` absent vaut pour tous. La première qui répond à un écart l'explique.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from .commun import PROFIL_COMMUN, TYPES, ErreurUsage, Illisible, lire_json, lire_texte

LIGNES_J0 = {
    "skill": "Skills installées (actives)",
    "plugin": "Plugins hors livrés (activés)",
    "mcp": "Serveurs MCP",
    "routine": "Routines (actives)",
    "script": "Scripts de profil",
}
SANS_BASE = tuple(sorted(set(TYPES) - set(LIGNES_J0)))
TYPE_PROFIL = "profil"
TYPES_ECART = (*LIGNES_J0, TYPE_PROFIL)
ENTIER = re.compile(r"\d+")


# ---------------------------------------------------------------- la base de J0


def _cellules(ligne: str) -> list[str]:
    return [c.strip() for c in ligne.strip().strip("|").split("|")]


def tableaux(texte: str) -> Iterator[tuple[list[str], list[list[str]]]]:
    """Chaque tableau Markdown : son en-tête et ses lignes, la ligne de séparation sautée."""
    lignes = texte.splitlines()
    i = 0
    while i < len(lignes):
        if not lignes[i].lstrip().startswith("|"):
            i += 1
            continue
        bloc = []
        while i < len(lignes) and lignes[i].lstrip().startswith("|"):
            bloc.append(_cellules(lignes[i]))
            i += 1
        corps = (
            bloc[2:]
            if len(bloc) > 1 and all(set(c) <= set("-: ") for c in bloc[1])
            else bloc[1:]
        )
        yield bloc[0], corps


def _nom(cellule: str) -> str:
    return cellule.replace("`", "").strip()


def lire_base(fichier: Path) -> dict[str, Any]:
    """`{"profils": [...], "comptes": {profil: {type: n}}, "mcp": {profil: {noms}}}`."""
    try:
        texte = lire_texte(fichier)
    except Illisible as e:
        raise ErreurUsage(f"--base : {e}") from e
    vue = mcp = None
    for entete, corps in tableaux(texte):
        if (
            vue is None
            and len(entete) > 2
            and entete[0] == "Catégorie"
            and entete[-1] == "Source"
        ):
            vue = (entete, corps)
        elif mcp is None and entete[:2] == ["Nom", "Profil"]:
            mcp = corps
    if vue is None:
        raise ErreurUsage(
            "--base : le tableau du § 1 (| Catégorie | ... | Source |) manque"
        )
    if mcp is None:
        raise ErreurUsage(
            "--base : le tableau des serveurs MCP (| Nom | Profil | ...) manque"
        )
    entete, corps = vue
    profils = entete[1:-1]
    par_libelle = {ligne[0]: ligne for ligne in corps if ligne}
    comptes: dict[str, dict[str, int]] = {p: {} for p in profils}
    for type_, libelle in LIGNES_J0.items():
        ligne = par_libelle.get(libelle)
        if ligne is None or len(ligne) < len(entete):
            raise ErreurUsage(
                f"--base : la ligne « {libelle} » du § 1 manque ou est courte"
            )
        for rang, profil in enumerate(profils, start=1):
            entier = ENTIER.search(ligne[rang])
            if entier is None:
                raise ErreurUsage(f"--base : « {libelle} », {profil} : aucun entier")
            comptes[profil][type_] = int(entier.group())
    noms: dict[str, set[str]] = {}
    for ligne in mcp:
        if len(ligne) >= 2 and _nom(ligne[0]):
            noms.setdefault(_nom(ligne[1]), set()).add(_nom(ligne[0]))
    return {"profils": profils, "comptes": comptes, "mcp": noms}


# ---------------------------------------------------------------- le catalogue et les explications


def lire_catalogue(fichier: Path, option: str) -> dict[str, Any]:
    try:
        donnees = lire_json(fichier)
    except Illisible as e:
        raise ErreurUsage(f"{option} : {e}") from e
    armes = donnees.get("armes") if isinstance(donnees, dict) else None
    if not isinstance(armes, list) or not isinstance(donnees.get("profils"), list):
        raise ErreurUsage(
            f"{option} : un catalogue de l'Armurerie est attendu (profils, armes)"
        )
    for a in armes:
        if not isinstance(a, dict) or not all(
            isinstance(a.get(c), str) for c in ("id", "type", "profil", "nom")
        ):
            raise ErreurUsage(f"{option} : une arme sans id, type, profil ou nom")
    return donnees


def lire_explications(fichier: Path | None) -> list[dict[str, Any]]:
    if fichier is None:
        return []
    try:
        texte = lire_texte(fichier)
        donnees = yaml.safe_load(texte)
    except (Illisible, yaml.YAMLError) as e:
        raise ErreurUsage(
            f"--explications : {fichier} illisible ({type(e).__name__})"
        ) from e
    liste = donnees.get("explications") if isinstance(donnees, dict) else None
    if not isinstance(liste, list):
        raise ErreurUsage("--explications : une liste « explications » est attendue")
    refus = []
    for rang, e in enumerate(liste, start=1):
        if not isinstance(e, dict):
            refus.append(f"explication n° {rang} : une table est attendue")
            continue
        if e.get("type") not in TYPES_ECART:
            refus.append(f"explication n° {rang} : type parmi {', '.join(TYPES_ECART)}")
        if not isinstance(e.get("raison"), str) or not e["raison"].strip():
            refus.append(f"explication n° {rang} : raison absente")
        for cle in ("profil", "cle"):
            if cle in e and not isinstance(e[cle], str):
                refus.append(f"explication n° {rang} : {cle}, un texte est attendu")
    if refus:
        raise ErreurUsage("--explications : " + " ; ".join(refus))
    return liste


# ---------------------------------------------------------------- les écarts


def _ecart(
    type_: str, profil: str, cle: str, j0: Any, catalogue: Any
) -> dict[str, Any]:
    return {"type": type_, "profil": profil, "cle": cle, "j0": j0, "catalogue": catalogue,
            "explique": False, "raison": None}  # fmt: skip


def _comptes(
    catalogue: dict[str, Any],
) -> tuple[dict[tuple[str, str], int], dict[str, set[str]]]:
    comptes: dict[tuple[str, str], int] = {}
    mcp: dict[str, set[str]] = {}
    for a in catalogue["armes"]:
        comptes[(a["profil"], a["type"])] = comptes.get((a["profil"], a["type"]), 0) + 1
        if a["type"] == "mcp":
            mcp.setdefault(a["profil"], set()).add(a["nom"])
    return comptes, mcp


def comparer(base: dict[str, Any], catalogue: dict[str, Any]) -> list[dict[str, Any]]:
    """Les écarts, rangés par type, profil et clé."""
    profils_cat = {p for p in catalogue["profils"] if p != PROFIL_COMMUN}
    profils_j0 = set(base["profils"])
    ecarts = [_ecart(TYPE_PROFIL, p, TYPE_PROFIL, p in profils_j0, p in profils_cat)
              for p in sorted(profils_cat ^ profils_j0)]  # fmt: skip
    comptes, mcp = _comptes(catalogue)
    for profil in sorted(profils_cat & profils_j0):
        for type_ in LIGNES_J0:
            j0, vu = base["comptes"][profil][type_], comptes.get((profil, type_), 0)
            if j0 != vu:
                ecarts.append(_ecart(type_, profil, "compte", j0, vu))
        noms_j0, noms_cat = base["mcp"].get(profil, set()), mcp.get(profil, set())
        for nom in sorted(noms_j0 ^ noms_cat):
            ecarts.append(
                _ecart(
                    "mcp",
                    profil,
                    f"mcp:{profil}:{nom}",
                    nom in noms_j0,
                    nom in noms_cat,
                )
            )
    return sorted(ecarts, key=lambda e: (e["type"], e["profil"], e["cle"]))


def _repond(explication: dict[str, Any], ecart: dict[str, Any]) -> bool:
    return explication["type"] == ecart["type"] and all(
        cle not in explication or explication[cle] == ecart[cle]
        for cle in ("profil", "cle")
    )


def expliquer(
    ecarts: list[dict[str, Any]], explications: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Chaque écart, expliqué par la première explication qui lui répond."""
    sortie = []
    for ecart in ecarts:
        trouvee = next((x for x in explications if _repond(x, ecart)), None)
        if trouvee is None:
            sortie.append(ecart)
        else:
            sortie.append(
                {**ecart, "explique": True, "raison": trouvee["raison"].strip()}
            )
    return sortie


def rapport(
    base: dict[str, Any], catalogue: dict[str, Any], explications: list[dict[str, Any]]
) -> dict[str, Any]:
    """Le document de `ecarts --json` : écarts, compte des non expliqués, types sans base."""
    ecarts = expliquer(comparer(base, catalogue), explications)
    return {
        "ecarts": ecarts,
        "non_expliques": sum(1 for e in ecarts if not e["explique"]),
        "sans_base": list(SANS_BASE),
    }


def lignes_texte(document: dict[str, Any]) -> list[str]:
    lignes = []
    for e in document["ecarts"]:
        tete = f"{e['type']} {e['profil']} {e['cle']} : J0 {e['j0']}, catalogue {e['catalogue']}"
        suite = f"expliqué ({e['raison']})" if e["explique"] else "non expliqué"
        lignes.append(f"écart : {tete} ; {suite}")
    lignes.append(
        f"{len(document['ecarts'])} écarts, {document['non_expliques']} non expliqués ; "
        f"sans base en J0 : {', '.join(document['sans_base'])}"
    )
    return lignes

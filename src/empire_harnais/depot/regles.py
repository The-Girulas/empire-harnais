"""Les règles d'exclusion du dépôt : la liste permise (depot.permis), puis le modèle
d'exclusions (exclusions.gitignore : la liste de la doc, les corrections de J0, les magasins de
secrets du code), puis les exclus de l'utilisateur (depot.exclus). La dernière règle gagne.

Rendues pour chaque racine de profil : `/` seulement en mode distribution (un dépôt par
profil), `/` et `/profiles/*/` en mode ensemble (un dépôt pour toute l'installation).
"""

from __future__ import annotations

from importlib import resources
from typing import Any

from empire_harnais.depot import reglages as rg

MODELE = resources.files("empire_harnais.depot").joinpath("exclusions.gitignore")
RACINE, PROFILS = "/", "/profiles/*/"
# La ligne de la doc qui retire les profils voisins : en mode ensemble, la liste permise de
# chaque profil la remplace à la racine.
LIGNE_PROFILS = "/profiles/"

ENTETE = """\
# Règles du dépôt de configuration de Hermes, rendues par `empire depot regles` (paquet B2).
# Ne pas modifier à la main : régler depot.permis et depot.exclus dans empire.yaml.
"""


def modele() -> str:
    return MODELE.read_text(encoding="utf-8")


def prefixes(reglages: dict[str, Any]) -> list[str]:
    return [RACINE] if rg.mode(reglages) == rg.DISTRIBUTION else [RACINE, PROFILS]


def _rouvrir(entree: str, prefixe: str) -> list[str]:
    """Les lignes qui rouvrent un chemin permis sous un `/*` : chaque dossier parent est rouvert,
    son contenu refermé, puis le chemin lui-même rouvert."""
    dossier = entree.endswith("/")
    parties = entree.strip("/").split("/")
    lignes = []
    for i in range(1, len(parties)):
        parent = "/".join(parties[:i])
        lignes += [f"!{prefixe}{parent}/", f"{prefixe}{parent}/*"]
    lignes.append(f"!{prefixe}{'/'.join(parties)}{'/' if dossier else ''}")
    return lignes


def lignes_permises(reglages: dict[str, Any]) -> list[str]:
    permis = list(rg.v(reglages, "permis"))
    lignes = ["/*"]
    for prefixe in prefixes(reglages):
        if prefixe == PROFILS:
            # Rouvrir chaque dossier de profil, refermer son contenu ; un nom caché
            # (profiles/.deleted, les profils supprimés) reste fermé.
            lignes += [
                "!/profiles/",
                "/profiles/*",
                "!/profiles/*/",
                "/profiles/.*",
                "/profiles/*/*",
            ]
        for entree in permis:
            lignes += _rouvrir(entree, prefixe)
    return list(dict.fromkeys(lignes))


def _vise_la_racine(motif: str) -> bool:
    """Un motif à / intérieur ou en tête vise la racine du fichier de règles (gitignore(5))."""
    nu = motif[1:] if motif.startswith("!") else motif
    return "/" in nu.rstrip("/") and not nu.startswith("**/")


def lignes_exclues(reglages: dict[str, Any]) -> list[str]:
    lignes = []
    for ligne in modele().splitlines():
        if not ligne.strip() or ligne.startswith("#") or not _vise_la_racine(ligne):
            lignes.append(ligne)
            continue
        negation = "!" if ligne.startswith("!") else ""
        nu = ligne[len(negation) :].lstrip("/")
        for prefixe in prefixes(reglages):
            if (
                f"/{nu}" == LIGNE_PROFILS
                and prefixe == RACINE
                and len(prefixes(reglages)) > 1
            ):
                continue
            lignes.append(f"{negation}{prefixe}{nu}")
    return lignes


def rendre(reglages: dict[str, Any]) -> str:
    """Le texte complet des règles, pour info/exclude (ensemble) ou .gitignore (distribution)."""
    exclus = list(rg.v(reglages, "exclus") or [])
    parties = [
        ENTETE,
        f"# 0. Tout est ignoré, sauf la liste permise (depot.permis, mode {rg.mode(reglages)}).",
        *lignes_permises(reglages),
        "",
        *lignes_exclues(reglages),
        "",
        "# 5. Les exclus de l'utilisateur (depot.exclus).",
        *exclus,
    ]
    return "\n".join(parties).rstrip("\n") + "\n"

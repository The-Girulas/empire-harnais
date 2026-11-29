"""Le relevé des secrets écrits en clair dans les fichiers de réglages, profil par profil.

Une clé est un secret si son nom le dit, selon la règle de Hermes lui-même
(`_is_secret_config_key`, hermes_cli/config.py:2952-2971 : nom exact ou fin de nom, le dernier
segment en minuscules, - lu comme _), avec password_hash en plus. Sa valeur est en clair si elle
n'est ni vide, ni une référence : une valeur qui porte `${…}` est résolue par Hermes depuis le
.env du profil (user-guide/configuration.md:140-160 ; hermes_cli/config.py:1583-1591).

Rien n'est jamais rendu de la valeur : ni elle, ni sa longueur. Seuls le profil, le fichier, le
chemin de la clé, la raison et la variable à poser sortent d'ici.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.depot import reglages as rg

REFERENCE = re.compile(r"\$\{[^}]+\}")
NOM_DE_VARIABLE = re.compile(r"[^A-Za-z0-9]+")


@dataclass(frozen=True)
class Constat:
    """Un secret en clair : où il est, jamais ce qu'il vaut."""

    profil: str
    fichier: str
    cle: str
    raison: str  # « nom de clé » ou « illisible »
    variable: str = ""
    source: str = ""

    def en_dict(self) -> dict[str, str]:
        return asdict(self)

    def ligne(self) -> str:
        if self.raison == "illisible":
            return f"{self.profil} : {self.fichier} illisible (YAML), relevé impossible"
        texte = f"{self.profil} : {self.fichier}, clé {self.cle} en clair ; poser ${{{self.variable}}}"
        return f"{texte} ({self.source})" if self.source else texte


def _est_secret(chemin: str, feuille: str, regles: dict[str, Any]) -> bool:
    nom = feuille.lower().replace("-", "_")
    if any(fnmatchcase(chemin, m) for m in regles.get("exceptions") or []):
        return False
    return nom in set(regles["cles"]) or nom.endswith(tuple(regles["suffixes"]))


def _en_clair(valeur: Any) -> bool:
    if isinstance(valeur, bool) or valeur is None:
        return False
    if isinstance(valeur, (int, float)):
        return True
    return (
        isinstance(valeur, str)
        and bool(valeur.strip())
        and not REFERENCE.search(valeur)
    )


def _variable(
    segments: list[str], chemin: str, regles: dict[str, Any]
) -> tuple[str, str]:
    """La variable à poser : celle que Hermes lit déjà, sinon le nom d'une table env (la clé
    est déjà un nom de variable), sinon le chemin de la clé en majuscules."""
    for ref in regles.get("references") or []:
        if fnmatchcase(chemin, ref["cle"]):
            return ref["variable"], ref["source"]
    if (
        len(segments) >= 2
        and segments[-2] == "env"
        and re.fullmatch(r"[A-Za-z_]\w*", segments[-1])
    ):
        return segments[-1], ""
    nom = NOM_DE_VARIABLE.sub("_", "_".join(segments)).strip("_").upper()
    return nom, ""


def _parcourir(noeud: Any, chemin: str, segments: list[str]):
    """(chemin pointé, segments pour le nom de variable, feuille, valeur) de chaque feuille."""
    if isinstance(noeud, dict):
        for cle, x in noeud.items():
            ici = f"{chemin}.{cle}" if chemin else str(cle)
            yield from _parcourir(x, ici, [*segments, str(cle)])
    elif isinstance(noeud, list):
        for i, x in enumerate(noeud):
            nom = x.get("name") or x.get("id") if isinstance(x, dict) else None
            yield from _parcourir(x, f"{chemin}[{i}]", [*segments, str(nom or i)])
    elif segments:
        yield chemin, segments, segments[-1], noeud


def relever_donnees(donnees: Any, regles: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(clé, variable, source) de chaque secret en clair d'un document YAML déjà lu."""
    trouves = []
    for chemin, segments, feuille, valeur in _parcourir(donnees, "", []):
        if _en_clair(valeur) and _est_secret(chemin, feuille, regles):
            trouves.append((chemin, *_variable(segments, chemin, regles)))
    return trouves


def relever_texte(
    texte: str, reglages: dict[str, Any], profil: str = "", fichier: str = ""
) -> list[Constat]:
    try:
        donnees = yaml.safe_load(texte)
    except yaml.YAMLError:
        return [Constat(profil, fichier, "", "illisible")]
    regles = rg.v(reglages, "releve")
    return [
        Constat(profil, fichier, cle, "nom de clé", variable, source)
        for cle, variable, source in relever_donnees(donnees, regles)
    ]


def relever_fichier(
    chemin: Path, reglages: dict[str, Any], profil: str, affiche: str
) -> list[Constat]:
    try:
        texte = chemin.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return [Constat(profil, affiche, "", "illisible")]
    return relever_texte(texte, reglages, profil, affiche)


def relever(reglages: dict[str, Any]) -> list[Constat]:
    """Le relevé de chaque profil : ses fichiers de réglages (depot.releve.fichiers) à sa racine."""
    racine = rg.hermes(reglages)
    constats = []
    for profil, dossier in rg.profils(racine).items():
        for nom in rg.v(reglages, "releve.fichiers"):
            chemin = dossier / nom
            if chemin.is_file():
                affiche = abreger(chemin)
                constats += relever_fichier(chemin, reglages, profil, affiche)
    return constats


def abreger(chemin: Path) -> str:
    texte, maison = str(chemin), str(Path.home())
    return "~" + texte[len(maison) :] if texte.startswith(maison + "/") else texte


def lignes(constats: list[Constat]) -> list[str]:
    return [c.ligne() for c in constats] or ["aucun secret en clair"]

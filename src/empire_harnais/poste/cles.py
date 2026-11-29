"""Les clés des boîtes, lues par le script lui-même dans le `.env` du profil (C13-11, P6).

Chaque script lit, dans `$HERMES_HOME/.env`, les seules clés que nomment ses boîtes, par leur
nom (`NOM=valeur`, `export ` et guillemets admis). Rien n'entre dans l'environnement du
processus, aucun fichier entier n'est chargé, rien ne passe à un sous-processus : les noms des
clés des boîtes sont retirés de l'environnement donné à `hermes`, même hérités (l'environnement
d'un script de routine n'est nettoyé que des secrets que Hermes gère, cron.md:932 et :944).
Une clé absente du fichier du profil refuse le passage, même si l'environnement ou le `.env` de
la racine la porte. Aucune valeur n'est écrite nulle part : `masquer` la retire d'un texte.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from .reglages import Boite

FICHIER = ".env"
MASQUE = "(masquée)"


class CleAbsente(Exception):
    """Une clé d'une boîte manque au `.env` du profil ; le message ne porte que son nom."""

    def __init__(self, nom: str):
        self.nom = nom
        super().__init__(f"clé absente du fichier .env du profil : {nom}")


def _valeur(brut: str) -> str:
    texte = brut.strip()
    if len(texte) >= 2 and texte[0] == texte[-1] and texte[0] in "\"'":
        return texte[1:-1]
    coupure = texte.find(" #")
    return (texte[:coupure] if coupure >= 0 else texte).strip()


def lire_cles(fichier: Path, noms: Iterable[str]) -> dict[str, str]:
    """Les valeurs des seules clés `noms` trouvées dans `fichier` ; un fichier absent n'en
    donne aucune. Une valeur vide compte pour absente."""
    voulues = set(noms)
    if not voulues:
        return {}
    try:
        texte = fichier.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    trouvees: dict[str, str] = {}
    for ligne in texte.splitlines():
        brut = ligne.strip()
        if not brut or brut.startswith("#"):
            continue
        if brut.startswith("export "):
            brut = brut[len("export ") :].lstrip()
        nom, egal, reste = brut.partition("=")
        nom = nom.strip()
        if egal and nom in voulues:
            valeur = _valeur(reste)
            if valeur:
                trouvees[nom] = valeur
    return trouvees


def noms_des_cles(boites: Iterable[Boite]) -> list[str]:
    noms: list[str] = []
    for boite in boites:
        noms += [n for n in boite.cles() if n not in noms]
    return noms


def exiger(foyer: Path, boites: Iterable[Boite]) -> dict[str, str]:
    """Les valeurs de chaque clé de chaque boîte, lues dans `<foyer>/.env` ; CleAbsente pour la
    première qui manque, avant toute connexion."""
    liste = list(boites)
    noms = noms_des_cles(liste)
    trouvees = lire_cles(Path(foyer) / FICHIER, noms)
    for nom in noms:
        if nom not in trouvees:
            raise CleAbsente(nom)
    return trouvees


def environnement_sans(boites: Iterable[Boite]) -> dict[str, str]:
    """L'environnement du processus sans aucun nom de clé des boîtes : celui des `hermes`."""
    retires = set(noms_des_cles(boites))
    return {k: v for k, v in os.environ.items() if k not in retires}


def masquer(texte: str, valeurs: Iterable[str]) -> str:
    """Le texte sans aucune des valeurs données, chacune remplacée par le masque."""
    for v in sorted({v for v in valeurs if v}, key=len, reverse=True):
        texte = texte.replace(v, MASQUE)
    return texte

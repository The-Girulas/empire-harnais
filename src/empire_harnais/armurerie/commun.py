"""Les briques communes de l'Armurerie : réglages lus, masque des secrets, lectures, écriture.

Le module lit quatre clés, toutes par `config.valeur` (K1) : `chemins.hermes`, `secrets.motifs`,
`extensions.armurerie.onglet` et `extensions.armurerie.regle`. Il ne pose aucun `defauts.yaml` :
quand une clé de l'extension manque, la valeur de l'exemple (`empire.yaml`) vaut, écrite ici.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

TYPES = ("skill", "outil", "mcp", "plugin", "script", "modele", "routine")
PROFIL_COMMUN = "commun"
MASQUE = "<masqué>"

CLE_HERMES = "chemins.hermes"
CLE_MOTIFS = "secrets.motifs"
CLE_ONGLET = "extensions.armurerie.onglet"
CLE_REGLE = "extensions.armurerie.regle"
# Les valeurs de l'exemple (`empire.yaml`, `extensions.armurerie`) quand la clé manque.
ONGLET_PAR_DEFAUT = True
REGLE_PAR_DEFAUT = ("utiliser", "chercher", "creer")


class ErreurUsage(ValueError):
    """Une erreur d'usage : la commande rend le code 2 et la nomme sur l'erreur."""


class Illisible(ValueError):
    """Un fichier qui ne se lit pas ; le message nomme le fichier, jamais son contenu."""


# ---------------------------------------------------------------- les réglages


def motifs(reglages: dict[str, Any]) -> list[re.Pattern[str]]:
    """Les motifs de `secrets.motifs`, compilés ; le socle si la clé manque."""
    brutes = config.valeur(reglages, CLE_MOTIFS, config.du_socle(CLE_MOTIFS))
    try:
        return [re.compile(str(m)) for m in brutes or []]
    except re.error as e:
        raise ErreurUsage(f"{CLE_MOTIFS} : motif illisible ({e})") from e


def dossier_hermes(reglages: dict[str, Any]) -> Path:
    """`chemins.hermes`, `~` développé."""
    brut = config.valeur(reglages, CLE_HERMES, config.du_socle(CLE_HERMES))
    return Path(os.path.expanduser(str(brut)))


def onglet_demande(reglages: dict[str, Any]) -> bool:
    valeur = config.valeur(reglages, CLE_ONGLET, ONGLET_PAR_DEFAUT)
    if not isinstance(valeur, bool):
        raise ErreurUsage(f"{CLE_ONGLET} : un booléen est attendu (reçu : {valeur!r})")
    return valeur


def regle(reglages: dict[str, Any]) -> tuple[str, ...]:
    """Les étapes de la règle « utiliser, sinon chercher, sinon créer », dans leur ordre."""
    valeur = config.valeur(reglages, CLE_REGLE, list(REGLE_PAR_DEFAUT))
    if not isinstance(valeur, list) or not valeur:
        raise ErreurUsage(f"{CLE_REGLE} : une liste d'étapes non vide est attendue")
    etapes = tuple(str(x).strip() for x in valeur)
    if not all(etapes) or len(set(etapes)) != len(etapes):
        raise ErreurUsage(f"{CLE_REGLE} : chaque étape une fois, chacune nommée")
    return etapes


# ---------------------------------------------------------------- le masque


def masquer(valeur: Any, compiles: list[re.Pattern[str]]) -> Any:
    """Chaque texte de `valeur` (clés comprises) passé au masque de `secrets.motifs`."""
    if isinstance(valeur, str):
        for motif in compiles:
            valeur = motif.sub(MASQUE, valeur)
        return valeur
    if isinstance(valeur, list):
        return [masquer(x, compiles) for x in valeur]
    if isinstance(valeur, dict):
        return {masquer(k, compiles): masquer(v, compiles) for k, v in valeur.items()}
    return valeur


# ---------------------------------------------------------------- les chemins


def abreger(chemin: Path | str) -> str:
    """Le chemin écrit `~/...` sous le dossier personnel (C3-3)."""
    texte = str(chemin)
    maison = os.path.expanduser("~")
    if texte == maison:
        return "~"
    if texte.startswith(maison.rstrip(os.sep) + os.sep):
        return "~" + texte[len(maison.rstrip(os.sep)) :]
    return texte


def sous(chemin: Path, racine: Path) -> bool:
    """Vrai si `chemin`, liens résolus, est `racine` ou vit dessous."""
    reel = Path(os.path.realpath(chemin))
    base = Path(os.path.realpath(racine))
    return reel == base or base in reel.parents


# ---------------------------------------------------------------- les lectures


def lire_texte(fichier: Path) -> str:
    try:
        return fichier.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise Illisible(f"{abreger(fichier)} : illisible ({type(e).__name__})") from e


def lire_yaml(fichier: Path) -> Any:
    """Le YAML d'un fichier ; une erreur dit la ligne et le problème, jamais le texte lu."""
    texte = lire_texte(fichier)
    try:
        return yaml.safe_load(texte)
    except yaml.YAMLError as e:
        marque = getattr(e, "problem_mark", None)
        ligne = f", ligne {marque.line + 1}" if marque is not None else ""
        probleme = getattr(e, "problem", None) or "YAML invalide"
        raise Illisible(
            f"{abreger(fichier)} : YAML illisible{ligne} ({probleme})"
        ) from e


def lire_json(fichier: Path) -> Any:
    texte = lire_texte(fichier)
    try:
        return json.loads(texte)
    except json.JSONDecodeError as e:
        raise Illisible(
            f"{abreger(fichier)} : JSON illisible, ligne {e.lineno} ({e.msg})"
        ) from e


def texte_non_vide(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


# ---------------------------------------------------------------- l'écriture


def texte_json(objet: Any) -> str:
    """Le JSON stable de l'Armurerie : clés triées, indenté, une fin de ligne."""
    return json.dumps(objet, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def ecrire_atomique(chemin: Path, texte: str) -> None:
    """Écrit `texte` dans `chemin` par un fichier voisin renommé : jamais de fichier à moitié."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(f".{chemin.name}.{os.getpid()}.provisoire")
    try:
        provisoire.write_text(texte, encoding="utf-8")
        os.replace(provisoire, chemin)
    finally:
        if provisoire.exists():
            provisoire.unlink()

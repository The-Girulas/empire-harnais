"""Ce que partagent les contrôles des généraux (J3, paquet C7) : réglages, profils, masque.

Les quatre actions de `empire generaux` (soul, outils, echanges, scripts) chargent leurs
réglages par `config.charger`, puis lisent chaque clé par son nom pointé entier. Une erreur
d'usage lève `ErreurUsage`, que la commande rend en code 2 ; son message nomme la clé ou le
fichier, jamais une valeur secrète. Tout ce qui sort passe par le masque de `secrets.motifs`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.pulse.masque import MASQUE
from empire_harnais.pulse.reglages import abreger

PROFIL_RACINE = "default"
CLE_HERMES = "chemins.hermes"
CLE_SECRETS = "secrets.motifs"


class ErreurUsage(ValueError):
    """Une erreur d'usage : la commande rend 2 et écrit le message sur l'erreur standard."""


# ---------------------------------------------------------------- les réglages


def charger(chemin: str | None) -> dict[str, Any]:
    """Les réglages de `--config` (ou des lieux par défaut) ; un fichier nommé absent refusé."""
    try:
        return config.charger(chemin)
    except FileNotFoundError as e:
        raise ErreurUsage(str(e)) from None
    except config.ReglagesInvalides as e:
        raise ErreurUsage(f"réglages refusés : {e}") from None
    except OSError as e:
        raise ErreurUsage(f"réglages illisibles : {chemin} ({e.strerror})") from None


def exiger(reglages: dict[str, Any], cle: str) -> Any:
    """La valeur de la clé pointée `cle` ; absente ou nulle, une erreur qui la nomme."""
    try:
        valeur = config.valeur(reglages, cle)
    except KeyError:
        valeur = None
    if valeur is None:
        raise ErreurUsage(f"{cle} absente des réglages")
    return valeur


def entier(reglages: dict[str, Any], cle: str, minimum: int = 0) -> int:
    """Une clé entière, d'au moins `minimum`."""
    valeur = exiger(reglages, cle)
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < minimum:
        raise ErreurUsage(f"{cle} : un entier d'au moins {minimum} attendu")
    return valeur


def motifs_secrets(reglages: dict[str, Any] | None) -> list[str]:
    """Les motifs de `secrets.motifs`, ceux du socle si la clé manque."""
    brut = config.valeur(reglages or {}, CLE_SECRETS, config.du_socle(CLE_SECRETS))
    return [str(m) for m in brut or []]


def compiler(motifs: list[str]) -> list[re.Pattern[str]]:
    """Les motifs compilés ; un motif illisible est une erreur d'usage, nommée par sa clé."""
    try:
        return [re.compile(m) for m in motifs]
    except re.error:
        raise ErreurUsage(
            f"{CLE_SECRETS} : une liste d'expressions régulières attendue"
        ) from None


def dossier_hermes(reglages: dict[str, Any]) -> Path:
    """`chemins.hermes`, le tilde développé, sans résoudre les liens."""
    brut = config.valeur(reglages, CLE_HERMES, config.du_socle(CLE_HERMES))
    return Path(os.path.expanduser(str(brut)))


# ---------------------------------------------------------------- les profils de Hermes


def profils_hermes(racine: Path) -> dict[str, Path]:
    """`default`, la racine elle-même, puis chaque `profiles/<nom>/` qui porte un
    `config.yaml` : la règle de Pulse quand `pulse.profils` vaut null (`pulse/defauts.yaml`)."""
    trouves = {PROFIL_RACINE: racine}
    dossier = racine / "profiles"
    if dossier.is_dir():
        for sous in sorted(dossier.iterdir()):
            if sous.is_dir() and (sous / "config.yaml").is_file():
                trouves[sous.name] = sous
    return trouves


# ---------------------------------------------------------------- les fichiers donnés


def developper(brut: str) -> Path:
    return Path(os.path.expanduser(brut))


def fichier_donne(brut: str, option: str) -> Path:
    """Le fichier nommé par une option ; introuvable, une erreur qui le nomme."""
    chemin = developper(brut)
    if not chemin.is_file():
        raise ErreurUsage(f"{option} introuvable : {brut}")
    return chemin


def dossier_donne(brut: str, option: str) -> Path:
    """Le dossier nommé par une option ; introuvable, une erreur qui le nomme."""
    chemin = developper(brut)
    if not chemin.exists():
        raise ErreurUsage(f"{option} introuvable : {brut}")
    if not chemin.is_dir():
        raise ErreurUsage(f"{option} n'est pas un dossier : {brut}")
    return chemin


def rendu(chemin: Path | str) -> str:
    """Un chemin rendu : `~/...` sous le dossier personnel."""
    return abreger(chemin)


def lire_texte(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- le masque


def masquer(valeur: Any, compiles: list[re.Pattern[str]]) -> Any:
    """Chaque chaîne (clé ou valeur, à toute profondeur) où un motif de secret est masqué."""
    if isinstance(valeur, str):
        for motif in compiles:
            valeur = motif.sub(MASQUE, valeur)
        return valeur
    if isinstance(valeur, dict):
        return {masquer(k, compiles): masquer(v, compiles) for k, v in valeur.items()}
    if isinstance(valeur, (list, tuple)):
        return [masquer(v, compiles) for v in valeur]
    return valeur

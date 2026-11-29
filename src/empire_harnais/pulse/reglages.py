"""Réglages du module pulse : lus dans les réglages chargés par `config.charger`, chemins, profils.

Le chargeur du harnais garantit les défauts du module et du socle (docs/INTERFACES.md, § 2,
règle 3) : rien n'est refusionné ici. Trois clés du socle sont partagées avec d'autres modules :
`secrets.motifs` (avec le flux), `commandes.hermes` (avec le garde, la relève, les playbooks et
l'observateur) et `chemins.services_demarrage` (avec le garde).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

CHEMIN_HERMES = "~/.hermes"
PROFIL_RACINE = "default"


def _socle(reglages: dict[str, Any], cle: str) -> Any:
    return config.valeur(reglages or {}, cle, config.du_socle(cle))


def motifs_secrets(reglages: dict[str, Any]) -> list[str]:
    """Les valeurs à masquer partout, clé du socle `secrets.motifs`."""
    return [str(m) for m in _socle(reglages, "secrets.motifs") or []]


def commande_hermes(reglages: dict[str, Any]) -> list[str]:
    """La commande hermes du relevé, clé du socle `commandes.hermes`."""
    return config.commande_hermes(reglages or {})


def dossiers_launchd(reglages: dict[str, Any]) -> list[str]:
    """Les dossiers de plists recensés, clé du socle `chemins.services_demarrage`."""
    return [str(d) for d in _socle(reglages, "chemins.services_demarrage") or []]


def launchd(reglages: dict[str, Any]) -> dict[str, Any]:
    """`pulse.launchd` (domaine système, passerelle) et les dossiers du socle."""
    return {
        **(v(reglages, "launchd", {}) or {}),
        "dossiers": dossiers_launchd(reglages),
    }


def v(reglages: dict[str, Any], cle: str, defaut: Any = None) -> Any:
    """Une clé pointée sous `pulse.` (ou absolue si elle commence par `chemins.`)."""
    complete = cle if cle.startswith("chemins.") else f"pulse.{cle}"
    return config.valeur(reglages, complete, defaut)


def developper(chemin: str | os.PathLike) -> Path:
    return Path(os.path.expanduser(str(chemin)))


def dossier_hermes(reglages: dict[str, Any]) -> Path:
    return developper(v(reglages, "chemins.hermes") or CHEMIN_HERMES)


def dossier_code(reglages: dict[str, Any]) -> Path:
    brut = v(reglages, "hermes_code")
    return developper(brut) if brut else dossier_hermes(reglages) / "hermes-agent"


def sources(reglages: dict[str, Any]) -> list[str]:
    return list(v(reglages, "sources", []) or [])


def profils(reglages: dict[str, Any]) -> dict[str, Path]:
    """Nom du profil -> son dossier. `default` est la racine (cron/jobs.py:77-90)."""
    racine = dossier_hermes(reglages)
    voulus = v(reglages, "profils")
    trouves = {PROFIL_RACINE: racine}
    dossier = racine / "profiles"
    if dossier.is_dir():
        for sous in sorted(dossier.iterdir()):
            if sous.is_dir() and (sous / "config.yaml").is_file():
                trouves[sous.name] = sous
    if voulus:
        return {nom: trouves.get(nom, racine / "profiles" / nom) for nom in voulus}
    return trouves


def abreger(chemin: str | os.PathLike) -> str:
    """Un chemin sous le dossier personnel s'écrit `~/...`."""
    texte = str(chemin)
    maison = os.path.expanduser("~")
    if texte == maison or texte.startswith(maison + os.sep):
        return "~" + texte[len(maison) :]
    return texte


def lire_explications(
    reglages: dict[str, Any], fichier: str | None = None
) -> dict[str, Any]:
    """Les explications de la machine : `regles` (écarts) et `changements` (notes)."""
    brut = fichier or v(reglages, "explications")
    donnees: dict[str, Any] = {}
    if brut:
        with open(developper(brut), encoding="utf-8") as f:
            donnees = yaml.safe_load(f) or {}
    regles = list(v(reglages, "regles", []) or []) + list(donnees.get("regles") or [])
    return {
        "regles": regles,
        "changements": list(donnees.get("changements") or []),
        "notes": [str(n) for n in donnees.get("notes") or []],
    }

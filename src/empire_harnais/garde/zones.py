"""Les zones protégées : à quel profil, quel fichier ou quel service touche un chemin.

Faits Hermes v0.22.5 (code installé, `~/.hermes/hermes-agent`) :
- dossier d'un profil : `default` est la racine, les autres sont sous `<racine>/profiles/<id>`
  (`hermes_cli/profiles.py:283-286`, `433-445`) ;
- nom canonique : `strip()` puis minuscules, `default` sans casse (`profiles.py:362-387`) ;
- profil garé : le marqueur `gateway.parked` existe dans le dossier du profil, son contenu
  ne compte pas (`profiles.py:1124-1130`) ; il est ignoré pour `default` (`profiles.py:1150-1154`).

Chaque comparaison de chemins passe par la fonction du socle (`empire_harnais.chemins`, V2) :
identité de fichier quand le chemin existe, règle mesurée du volume pour la partie absente.
Une zone protégée se juge du côté du refus (`si_doute=True`) ; une autorisation, du côté qui ne
permet pas (garde/autorisations.py).
"""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass

from empire_harnais import chemins
from empire_harnais.garde.reglages import Reglages, normaliser_profil

MARQUEUR_GARE = "gateway.parked"


@dataclass(frozen=True)
class Atteinte:
    """Une zone protégée touchée par une écriture.

    code : profil_en_service, config_racine, services_demarrage, crontab,
    autorisations, ancetre_protege.
    cible : profil:<nom>, config_racine, services_demarrage, crontab, autorisations.
    """

    code: str
    cible: str
    chemin: str | None = None


def sous(chemin: str, base: str, si_doute: bool = True) -> bool:
    """Vrai si `chemin` est `base` ou se trouve dessous, sur le volume réel (`chemins.sous`).
    Par défaut le doute refuse : c'est le sens des zones protégées."""
    return chemins.sous(chemin, base, si_doute=si_doute)


def dossier_profil(nom: str, reg: Reglages) -> str:
    nom = normaliser_profil(nom)
    if nom == "default":
        return reg.racine_hermes
    return os.path.join(reg.racine_hermes, "profiles", nom)


def est_en_service(nom: str, reg: Reglages) -> bool:
    return normaliser_profil(nom) in reg.profils_en_service


def est_essai(nom: str, reg: Reglages) -> bool:
    nom = normaliser_profil(nom)
    return any(fnmatch.fnmatchcase(nom, m) for m in reg.motifs_essai)


def est_gare(nom: str, reg: Reglages) -> bool:
    nom = normaliser_profil(nom)
    if nom == "default":
        return False
    return os.path.exists(os.path.join(dossier_profil(nom, reg), MARQUEUR_GARE))


def profil_du_chemin(chemin: str, reg: Reglages) -> str | None:
    """Profil dont le dossier contient `chemin` ; None hors de Hermes ou pour `profiles/` lui-même."""
    if not sous(chemin, reg.racine_hermes):
        return None
    profils = os.path.join(reg.racine_hermes, "profiles")
    rel = chemins.relatif(chemin, profils, si_doute=True)
    if rel is None:
        return "default"
    return normaliser_profil(rel[0]) if rel else None


def _zones(reg: Reglages) -> list[tuple[str, str]]:
    """(chemin, cible) de chaque zone protégée, pour le contrôle des dossiers parents."""
    zones = [(reg.config_racine, "config_racine")]
    zones += [(dossier_profil(p, reg), f"profil:{p}") for p in reg.profils_en_service]
    zones += [(s, "services_demarrage") for s in reg.services_demarrage]
    zones += [(c, "crontab") for c in reg.crontab_chemins]
    if reg.proteger_autorisations:
        zones.append((reg.dossier_autorisations, "autorisations"))
    return zones


def classer_chemin(chemin: str, reg: Reglages) -> list[Atteinte]:
    """Les zones protégées qu'une écriture sur `chemin` (absolu, résolu) toucherait."""
    atteintes: list[Atteinte] = []
    if reg.proteger_autorisations and sous(chemin, reg.dossier_autorisations):
        atteintes.append(Atteinte("autorisations", "autorisations", chemin))
    for base in reg.services_demarrage:
        if sous(chemin, base):
            atteintes.append(
                Atteinte("services_demarrage", "services_demarrage", chemin)
            )
    for base in reg.crontab_chemins:
        if sous(chemin, base):
            atteintes.append(Atteinte("crontab", "crontab", chemin))
    if chemins.meme(chemin, reg.config_racine, si_doute=True):
        atteintes.append(Atteinte("config_racine", "config_racine", chemin))
    else:
        profil = profil_du_chemin(chemin, reg)
        if profil and est_en_service(profil, reg):
            atteintes.append(Atteinte("profil_en_service", f"profil:{profil}", chemin))
    atteintes += _ancetres(chemin, reg, deja={a.cible for a in atteintes})
    return atteintes


def _ancetres(chemin: str, reg: Reglages, deja: set[str]) -> list[Atteinte]:
    """Un dossier parent d'une zone protégée (rm -r, mv) la toucherait tout entière."""
    for zone, cible in _zones(reg):
        if cible in deja or chemins.meme(zone, chemin, si_doute=True):
            continue
        if sous(zone, chemin):
            return [Atteinte("ancetre_protege", cible, chemin)]
    return []

"""Réglages du module flux : chemins et attente de lecture, dans les réglages chargés.

Le chargeur du harnais (`empire_harnais.config.charger`) garantit les défauts des modules et du
socle (docs/INTERFACES.md, § 2, règle 3) : rien n'est refusionné ici, dans la passerelle Hermes
comme ailleurs. L'attente sur une base verrouillée et les motifs de secrets sont au socle
(`bases.attente_verrou_ms`, `secrets.motifs`), partagés avec d'autres modules.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from empire_harnais import config

CLE_ATTENTE = "bases.attente_verrou_ms"

# Valeurs par défaut des chemins (docs/INTERFACES.md, § 4), si empire.yaml ne les donne pas.
CHEMIN_EMPIRE = "~/empire/Bibliotheque"
CHEMIN_PERSONNEL = "~/empire/Prive"
CHEMIN_HERMES = "~/.hermes"
JETON_EMPIRE = "<chemins.empire>"


def attente_verrou_ms(reglages: dict[str, Any] | None) -> int:
    """L'attente sur une base de Hermes verrouillée (state.db, kanban.db), clé du socle."""
    return int(config.valeur(reglages or {}, CLE_ATTENTE, config.du_socle(CLE_ATTENTE)))


def motifs_secrets(reglages: dict[str, Any] | None) -> list[str]:
    """Les motifs refusés dans toute valeur du flux, clé du socle `secrets.motifs`."""
    cle = "secrets.motifs"
    return [str(m) for m in config.valeur(reglages or {}, cle, config.du_socle(cle)) or []]


def _chemin(reglages: dict[str, Any], cle: str, defaut: str) -> Path:
    brut = config.valeur(reglages, cle, None) or defaut
    return Path(os.path.expanduser(str(brut)))


def dossier_empire(reglages: dict[str, Any]) -> Path:
    return _chemin(reglages, "chemins.empire", CHEMIN_EMPIRE)


def dossier_personnel(reglages: dict[str, Any]) -> Path:
    return _chemin(reglages, "chemins.personnel", CHEMIN_PERSONNEL)


def dossier_hermes(reglages: dict[str, Any]) -> Path:
    return _chemin(reglages, "chemins.hermes", CHEMIN_HERMES)


def dossier_flux(reglages: dict[str, Any]) -> Path:
    """`chemins.flux`, sinon `<chemins.empire>/Flux` (le jeton `<chemins.empire>` est remplacé)."""
    brut = config.valeur(reglages, "chemins.flux", None)
    if not brut:
        return dossier_empire(reglages) / "Flux"
    texte = str(brut).replace(JETON_EMPIRE, str(dossier_empire(reglages)))
    return Path(os.path.expanduser(texte))


def dossier_curseurs(reglages: dict[str, Any]) -> Path:
    brut = config.valeur(reglages, "flux.kanban.curseurs", None)
    if brut:
        return Path(os.path.expanduser(str(brut)))
    etat = os.environ.get("XDG_STATE_HOME") or "~/.local/state"
    return Path(os.path.expanduser(etat)) / "empire-harnais" / "flux"

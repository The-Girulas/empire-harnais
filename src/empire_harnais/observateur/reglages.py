"""Les réglages de l'observateur, lus par `config.valeur` dans les réglages fusionnés.

Le chargeur (docs/INTERFACES.md, § 2, règle 3) garantit les défauts du module : aucune
valeur n'est repliée ici. Les chemins viennent du socle (`chemins.empire`, `chemins.hermes`)
et du flux (dossier du flux), par les fonctions publiques du flux.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as reglages_flux

RACINE = "observateur"


def _lire(reglages: dict[str, Any], cle: str) -> Any:
    return config.valeur(reglages, f"{RACINE}.{cle}")


def stale_max(reglages: dict[str, Any]) -> int:
    return int(_lire(reglages, "stale_max"))


def redacteur(reglages: dict[str, Any]) -> str:
    return str(_lire(reglages, "redacteur"))


def commande_hermes(reglages: dict[str, Any]) -> list[str]:
    """La commande hermes, clé du socle `commandes.hermes` ; vide, elle est refusée (lève
    `config.ReglagesInvalides`, nommée). Le schéma la refuse aussi au chargement (`minItems`,
    S1) ; ce refus-ci vaut pour des réglages partiels jamais validés."""
    return config.commande_hermes(reglages)


def delai_commande_s(reglages: dict[str, Any]) -> float:
    return float(_lire(reglages, "delai_commande_s"))


def registre_problemes(reglages: dict[str, Any]) -> Path:
    """`observateur.registre_problemes`, sinon `<chemins.empire>/Registres/problemes.md`."""
    brut = _lire(reglages, "registre_problemes")
    if brut:
        return Path(os.path.expanduser(str(brut)))
    return reglages_flux.dossier_empire(reglages) / "Registres" / "problemes.md"


def dossier_etat(reglages: dict[str, Any]) -> Path:
    """`observateur.etat`, sinon `$XDG_STATE_HOME/empire-harnais/observateur` (hors du vault)."""
    brut = _lire(reglages, "etat")
    if brut:
        return Path(os.path.expanduser(str(brut)))
    etat = os.environ.get("XDG_STATE_HOME") or "~/.local/state"
    return Path(os.path.expanduser(etat)) / "empire-harnais" / "observateur"


def dossier_hermes(reglages: dict[str, Any]) -> Path:
    """La racine de Hermes, où vit le Tableau (`chemins.hermes`)."""
    return reglages_flux.dossier_hermes(reglages)


def delai_lecture_ms(reglages: dict[str, Any]) -> int:
    """L'attente sur une base verrouillée, clé du socle `bases.attente_verrou_ms`."""
    return reglages_flux.attente_verrou_ms(reglages)


def fille_max_runtime_s(reglages: dict[str, Any]) -> int:
    """La durée maximale d'une fille dont la mère n'en a pas (W2)."""
    return int(_lire(reglages, "fille.max_runtime_s"))


def fille_max_retries(reglages: dict[str, Any]) -> int:
    """Les échecs tolérés d'une fille dont la mère n'en fixe pas (W2)."""
    return int(_lire(reglages, "fille.max_retries"))


def lot(reglages: dict[str, Any]) -> int:
    """Le nombre d'événements lus par lot, celui du lecteur de task_events du flux."""
    return int(config.valeur(reglages, "flux.kanban.lot"))

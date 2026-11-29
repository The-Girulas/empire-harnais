"""Montages des tests de Pulse : les relevés réels du 28 octobre, enregistrés en fixtures.

`donnees/machine/` est produit par `tests/pulse/enregistrer.py` sur le Mac de l'Empire :
arbre Hermes réduit (champs listés, masqués), plists réduits, crontab, extrait du code
installé (v0.22.5), relevé brut (`releve/`), extrait de l'inventaire de J0.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from empire_harnais.config import defauts_modules, fusionner
from empire_harnais.pulse.recenser import recenser

MACHINE = Path(__file__).resolve().parent / "donnees" / "machine"


def reglages_pour(machine: Path, **pulse: Any) -> dict[str, Any]:
    """Défauts réels du module, chemins pointés vers un arbre enregistré."""
    pointes = {
        "chemins": {
            "hermes": str(machine / "hermes"),
            "services_demarrage": [
                str(machine / "launchd" / "LaunchAgents"),
                str(machine / "launchd" / "LaunchDaemons"),
            ],
        },
        "pulse": {
            "hermes_code": str(machine / "hermes-agent"),
            "launchd": {
                "domaine_systeme": [str(machine / "launchd" / "LaunchDaemons")],
            },
        },
    }
    return fusionner(
        fusionner(defauts_pulse(), pointes), {"pulse": pulse} if pulse else {}
    )


def defauts_pulse() -> dict[str, Any]:
    """Les défauts réels du module pulse (sous sa clé racine), lus par le chargeur."""
    return defauts_modules()[0]["pulse"]


@pytest.fixture
def reglages() -> dict[str, Any]:
    return reglages_pour(MACHINE)


@pytest.fixture
def crontab() -> str:
    return (MACHINE / "crontab.txt").read_text(encoding="utf-8")


@pytest.fixture
def catalogue(reglages: dict[str, Any], crontab: str) -> dict[str, Any]:
    return recenser(reglages, crontab_texte=crontab)


@pytest.fixture
def machine(tmp_path: Path) -> Path:
    """Une copie modifiable de l'arbre enregistré (pour les essais de dérive)."""
    copie = tmp_path / "machine"
    shutil.copytree(MACHINE, copie, copy_function=shutil.copy2)
    return copie


def par_id(catalogue: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {d["id"]: d for d in catalogue["declencheurs"]}

"""R39 (AP55) : l'essai à deux valeurs des clés lues que nul autre test ne joue.

Chaque essai lit la clé par le lecteur du code, avec deux valeurs du même cas, et vérifie deux
comportements attendus et différents. Le relevé `tests/config/donnees/releve_r39.yaml` les nomme.
Les réglages partent de l'exemple `empire.yaml`, chaque chemin sous le dossier du test.

H4-1 : seuls restent les essais qui jouent deux valeurs d'une clé et jugent deux sorties du
harnais ; les essais qui jugeaient l'accesseur sont sortis du fichier et du relevé.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais import config
from empire_harnais.flux import appels, crochets
from empire_harnais.irreversible import sources
from empire_harnais.pulse import reglages as pulse

EXEMPLE = Path(__file__).resolve().parents[2] / "empire.yaml"


def avec(reglages: dict[str, Any], cle: str, valeur: Any) -> dict[str, Any]:
    """Une copie des réglages où `cle` (pointée) vaut `valeur`."""
    copie = copy.deepcopy(reglages)
    noeud = copie
    *chemin, dernier = cle.split(".")
    for partie in chemin:
        noeud = noeud.setdefault(partie, {})
    noeud[dernier] = valeur
    return copie


@pytest.fixture
def exemple() -> dict[str, Any]:
    return config.charger(EXEMPLE)


# ---------------------------------------------------------------- flux


def test_r39_flux__statuts_sous_agent():
    charge = {"child_status": "completed"}
    a = {"flux": {"statuts_sous_agent": {"completed": "fini"}}}
    b = {"flux": {"statuts_sous_agent": {"completed": "termine"}}}
    assert crochets.depuis_subagent_stop(charge, a)["statut"] == "fini"
    assert crochets.depuis_subagent_stop(charge, b)["statut"] == "termine"


def test_r39_flux__statuts_approbation():
    charge = {"choice": "once", "decided_by": "aux_llm"}
    a = {"flux": {"statuts_approbation": {"once": "accorde"}}}
    b = {"flux": {"statuts_approbation": {"once": "autorise"}}}
    assert appels.depuis_post_approval_response(charge, a)["statut"] == "accorde"
    assert appels.depuis_post_approval_response(charge, b)["statut"] == "autorise"


def test_r39_flux__types_approbation():
    charge = {"choice": "once", "decided_by": "aux_llm"}
    a = {"flux": {"types_approbation": {"aux_llm": "approbation_juge_a"}}}
    b = {"flux": {"types_approbation": {"aux_llm": "approbation_juge_b"}}}
    assert (
        appels.depuis_post_approval_response(charge, a)["type"] == "approbation_juge_a"
    )
    assert (
        appels.depuis_post_approval_response(charge, b)["type"] == "approbation_juge_b"
    )


def test_r39_flux__outils_approbation():
    charge = {"choice": "once", "pattern_key": "terminal:rm"}
    a = {"flux": {"outils_approbation": [{"motif": "terminal:*", "outil": "terminal"}]}}
    b = {"flux": {"outils_approbation": [{"motif": "terminal:*", "outil": "shell"}]}}
    assert appels.depuis_post_approval_response(charge, a)["outil"] == "terminal"
    assert appels.depuis_post_approval_response(charge, b)["outil"] == "shell"


# ---------------------------------------------------------------- irreversible, pulse


def test_r39_irreversible__outils_ecriture(exemple, tmp_path):
    base = avec(exemple, "garde.dossier_autorisations", str(tmp_path / "autorisations"))
    cible = {"path": str(tmp_path / "autorisations" / "go.yaml")}
    avec_outil = avec(base, "irreversible.outils_ecriture", ["write_file"])
    sans_outil = avec(base, "irreversible.outils_ecriture", [])
    assert sources.ecrit_une_autorisation("write_file", cible, avec_outil) is True
    assert sources.ecrit_une_autorisation("write_file", cible, sans_outil) is False


def test_r39_pulse__explications(exemple, tmp_path):
    fichier = tmp_path / "explications.yaml"
    fichier.write_text(
        yaml.safe_dump({"regles": [{"id": "r-fichier"}]}), encoding="utf-8"
    )
    a = avec(exemple, "pulse.explications", str(fichier))
    b = avec(exemple, "pulse.explications", None)
    assert {"id": "r-fichier"} in pulse.lire_explications(a)["regles"]
    assert {"id": "r-fichier"} not in pulse.lire_explications(b)["regles"]

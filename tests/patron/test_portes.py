"""Le tableau des portes (EX-325) : pour chacune, un test qui la fait buter.

Chaque porte P0 à P9 est nommée dans contrats.yaml avec `test_butee: test_porte_bute[Px]`.
Ici, la sortie valide de l'étape qui mène à la porte perd un champ qui la tient : refusée.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES, copie

# Le champ qui tient chaque porte : sans lui, la porte ne peut pas se fermer.
TENUE = {
    "P0": "terrain",
    "P1": "backbrief",
    "P2": "manques",
    "P3": "choix",
    "P4": "cartes",
    "P5": "lignes",
    "P6": "preuves",
    "P7": "verdict",
    "P8": "acceptation",
    "P9": "debrief",
}


@pytest.mark.parametrize("porte", list(TENUE))
def test_porte_bute(porte: str, sorties: dict, dossier):
    etape = contrats.porte(porte)["etape"]
    sortie = copie(sorties[etape])
    assert verifier_sortie(etape, sortie, reglages=REGLAGES, base=dossier) == []
    del sortie[TENUE[porte]]
    manques = verifier_sortie(etape, sortie, reglages=REGLAGES, base=dossier)
    assert f"champ absent : {TENUE[porte]}" in manques


def test_chaque_porte_nomme_son_test():
    for p in contrats.charger()["portes"]:
        assert p["test_butee"] == f"test_porte_bute[{p['id']}]"
        assert p["id"] in TENUE


def test_chaque_porte_a_gardien_et_mecanisme():
    for p in contrats.charger()["portes"]:
        assert p["gardiens"] and p["mecanisme"] and p["condition"], p["id"]

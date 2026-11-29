"""P1-10 : les tests existants et les sorties d'exemple sont au nouveau compte."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES

ETAPE_9 = (
    "tests_avant",
    "gel_critere",
    "carnet_de_marche",
    "enlisement_budgets_releve",
    "socle_vert",
    "assemblage",
)


def test_fin_p1_correction_boite_a_67_outils():
    assert len(contrats.charger()["outils"]) == 67


@pytest.mark.parametrize("n", [7, 8, 9, 11])
def test_fin_p1_correction_exemples_acceptes_a_loperation(n, sorties, dossier):
    assert verifier_sortie(n, sorties[n], reglages=REGLAGES, base=dossier) == []


def test_fin_p1_correction_exemples_portent_les_traces(sorties):
    assert "registre_recette" in sorties[7]["outils"]
    assert len(sorties[7]["matrice_decisions"]) >= 1
    assert "gel_critere" in sorties[8]["outils"]
    assert {"gel_critere", "socle_vert"} <= set(sorties[9]["outils"])
    assert "registre_recette" in sorties[11]["outils"]


def test_fin_p1_correction_listes_de_letape_9_exactes():
    dossier_tests = Path(__file__).parent
    for nom in ("test_controle_etape.py", "test_passation.py"):
        texte = (dossier_tests / nom).read_text(encoding="utf-8")
        assert "socle_vert" in texte, nom
        assert "gel_critere" in texte, nom

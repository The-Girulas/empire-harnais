"""Correction du paquet L2 : budget_de_carte lit l'en-tête comme le harnais (critère L2-8)."""

from __future__ import annotations

import pytest

from empire_harnais.patron.passation import entete_de_carte
from empire_harnais.portes import longcours as lc

CORPS = "patron: {etape: 7, niveau: eclair}\nbudget: {plafond_usd: 1, estimation_usd: 0.5}\n"
FORMES = {
    "LF": "---\n" + CORPS + "---\nx\n",
    "espace": "--- \n" + CORPS + "---\nx\n",
    "CRLF": ("---\n" + CORPS + "---\nx\n").replace("\n", "\r\n"),
    "BOM": "﻿---\n" + CORPS + "---\nx\n",
    "blancs": "\n\n---\n" + CORPS + "---\nx\n",
    "fermeture_espacee": "---\n" + CORPS + "--- \nx\n",
}


@pytest.mark.parametrize("nom", sorted(FORMES))
def test_fin_l2_correction_le_budget_se_lit_comme_l_en_tete_du_harnais(nom):
    carte = FORMES[nom]
    assert entete_de_carte(carte).etape == 7
    assert lc.budget_de_carte(carte) == {"plafond_usd": 1.0, "estimation_usd": 0.5}

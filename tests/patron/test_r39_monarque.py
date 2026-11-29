"""R39, clé `monarque` (arbitrage 30 de l'intégration de la vague 2).

V2-7 retire la clé de la Maréchale et de ses pièces (V27-11) ; elle reste lue par le patron :
la porte P8 de l'étape 11 juge `acceptation.par` contre elle (`patron/contrats.yaml`, règle
`egal_reglage`, `regles.REGLAGES_LUS`). Deux valeurs, deux verdicts : l'accord signé par la
valeur réglée passe, l'autre est refusé, la clé nommée.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.patron.controle_etape import verifier_sortie
from empire_harnais.patron.regles import REGLAGES_LUS

from .exemples import copie

VALEURS = ("le Monarque", "Alix Martin")


def test_r39_monarque_est_un_reglage_lu_par_le_patron():
    assert "monarque" in REGLAGES_LUS


@pytest.mark.parametrize("valeur", VALEURS)
def test_r39_monarque(sorties: dict, dossier: Path, valeur: str):
    autre = next(v for v in VALEURS if v != valeur)
    sortie = copie(sorties[11])
    sortie["acceptation"]["par"] = valeur
    assert verifier_sortie(11, sortie, {"monarque": valeur}, base=dossier) == []
    assert verifier_sortie(11, sortie, {"monarque": autre}, base=dossier) == [
        f"porte mal tenue : acceptation.par = « {valeur} », attendu « {autre} » "
        "(réglage monarque)"
    ]

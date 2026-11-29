"""P1 · essais du soldat : une matrice présente mais fausse est jugée même hors de P4."""

from __future__ import annotations

from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES, copie
from .test_fin_p1_operation import operation


def test_matrice_fausse_jugee_en_quete(sorties, dossier):
    sortie = operation(7, sorties, "quete")
    sortie["matrice_decisions"][0]["heure_limite"] = "bientot"
    manques = verifier_sortie(7, sortie, reglages=REGLAGES, base=dossier)
    assert any("matrice_decisions[0].heure_limite" in m for m in manques), manques


def test_matrice_non_mutee(sorties, dossier):
    sortie = operation(7, sorties)
    avant = copie(sortie)
    verifier_sortie(7, sortie, reglages=REGLAGES, base=dossier)
    assert sortie == avant

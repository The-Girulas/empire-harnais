"""V2-1, correction du bloquant 1 (critère V21-2) : `patron.fin.etapes` agit à toute étape.

Rapport : [source privée] (campagne).
La clé admet les étapes 1 à 12. Avant la correction, la règle n'était posée qu'aux étapes 9
et 12 du contrat : une étape 10 réglée sans passation passait. Chaque essai part d'une sortie
complète et ne touche que la passation ou le réglage.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron.controle_etape import verifier_sortie

from .test_v2_1_blocs import PASSATION, REGLAGES_V21, c, complete, nomme

AUTRES = [n for n in range(1, 13) if n not in (9, 12)]


def _avec(**patron) -> dict:
    return {**c(REGLAGES_V21), "patron": patron}


def _verifier(n: int, sortie: dict, dossier, reglages: dict) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages, base=dossier)


def test_la_sonde_du_controleur_etape_10_sans_passation(sorties, dossier):
    s = complete(10, sorties, niveau="operation")
    s.pop("passation", None)
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [9, 10, 12]}))
    assert "champ absent : passation" in manques, manques


@pytest.mark.parametrize("n", AUTRES)
def test_chaque_etape_reglee_exige_la_passation(n, sorties, dossier):
    s = complete(n, sorties, niveau="operation")
    s.pop("passation", None)
    manques = _verifier(n, s, dossier, _avec(fin={"etapes": [n]}))
    assert "champ absent : passation" in manques, manques


@pytest.mark.parametrize("n", AUTRES)
def test_hors_du_reglage_rien_n_est_exige(n, sorties, dossier):
    s = complete(n, sorties, niveau="operation")
    s.pop("passation", None)
    manques = _verifier(n, s, dossier, _avec(fin={"etapes": [9, 12]}))
    assert not nomme(manques, "passation"), manques


def test_etape_10_reglee_passation_complete_acceptee(sorties, dossier):
    s = complete(10, sorties, niveau="operation")
    s["passation"] = c(PASSATION)
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [9, 10, 12]}))
    assert not nomme(manques, "passation"), manques


@pytest.mark.parametrize("champ", ["notes_reprise", "risque_residuel", "etat"])
def test_etape_10_reglee_champ_de_passation_absent(champ, sorties, dossier):
    s = complete(10, sorties, niveau="operation")
    s["passation"] = c(PASSATION)
    del s["passation"][champ]
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [10]}))
    assert nomme(manques, f"passation.{champ}"), manques


def test_etape_10_reglee_etat_impossible_refuse(sorties, dossier):
    s = complete(10, sorties, niveau="operation")
    s["passation"] = {**c(PASSATION), "etat": "impossible"}
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [10]}))
    assert nomme(manques, "passation.etat"), manques


def test_etape_10_reglee_bloque_sans_raison(sorties, dossier):
    s = complete(10, sorties, niveau="operation")
    s["passation"] = {**c(PASSATION), "etat": "bloque"}
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [10]}))
    assert nomme(manques, "passation.raison_blocage"), manques


def test_etape_10_reglee_niveau_hors_reglage(sorties, dossier):
    s = complete(10, sorties, niveau="eclair")
    s.pop("passation", None)
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [10]}))
    assert not nomme(manques, "passation"), manques


@pytest.mark.parametrize("n", [9, 12])
def test_un_seul_manque_aux_etapes_du_contrat(n, sorties, dossier):
    s = complete(n, sorties, niveau="operation")
    del s["passation"]
    manques = _verifier(n, s, dossier, _avec(fin={"etapes": [9, 10, 12]}))
    assert manques.count("champ absent : passation") == 1, manques


def test_la_sortie_impossible_garde_son_contrat(sorties, dossier):
    s = {
        "etape": 10,
        "niveau": "operation",
        "sources": sorties[10]["sources"],
        "impossible": {"raison": "le banc manque", "preuve": "la commande rend 2"},
    }
    manques = _verifier(10, s, dossier, _avec(fin={"etapes": [10]}))
    assert not nomme(manques, "passation"), manques

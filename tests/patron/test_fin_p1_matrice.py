"""P1 · R84, première part : la matrice des décisions existe à P4 (étape 7).

Spécification : `[source privée]` de la campagne, critères P1-6 à P1-8.
EX-245 (`[source privée]`) : « décision, décideur, indicateur déclencheur, heure limite de
valeur, options, choix par défaut ». La matrice est exigée quand la porte de l'étape est dans
`patron.matrice_portes` (défaut `[P4]`) et que le niveau exige cette porte.
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.patron import skill
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES, copie
from .test_fin_p1_operation import MATRICE, operation

CHAMPS = ("decision", "decideur", "indicateur", "heure_limite", "options", "defaut")


def _verifier(sortie: dict, dossier, reglages: dict | None = None) -> list[str]:
    return verifier_sortie(7, sortie, reglages=reglages or REGLAGES, base=dossier)


def _nomme(manques: list[str], fragment: str) -> bool:
    return any(fragment in m for m in manques)


def _portes(portes: list[str]) -> dict:
    return {**REGLAGES, "patron": {"matrice_portes": portes}}


# ------------------------------------------------------------------ P1-6


def test_p1_6_matrice_valide_acceptee(sorties, dossier):
    assert _verifier(operation(7, sorties), dossier) == []


def test_p1_6_refus_sans_matrice(sorties, dossier):
    sortie = operation(7, sorties)
    del sortie["matrice_decisions"]
    manques = _verifier(sortie, dossier)
    assert any(m.startswith("champ absent : matrice_decisions") for m in manques), (
        manques
    )


def test_p1_6_refus_matrice_vide(sorties, dossier):
    sortie = operation(7, sorties)
    sortie["matrice_decisions"] = []
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, "matrice_decisions"), manques


@pytest.mark.parametrize("champ", CHAMPS)
def test_p1_6_refus_ligne_sans_un_champ(champ, sorties, dossier):
    sortie = operation(7, sorties)
    del sortie["matrice_decisions"][0][champ]
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, f"matrice_decisions[0].{champ}"), manques


@pytest.mark.parametrize("champ", ("decision", "decideur", "indicateur", "defaut"))
def test_p1_6_refus_ligne_champ_vide(champ, sorties, dossier):
    sortie = operation(7, sorties)
    sortie["matrice_decisions"][1][champ] = ""
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, f"matrice_decisions[1].{champ}"), manques


def test_p1_6_refus_heure_limite_qui_n_est_pas_une_date(sorties, dossier):
    sortie = operation(7, sorties)
    sortie["matrice_decisions"][0]["heure_limite"] = "avant la fin"
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, "matrice_decisions[0].heure_limite"), manques


def test_p1_6_refus_une_seule_option(sorties, dossier):
    sortie = operation(7, sorties)
    sortie["matrice_decisions"][0]["options"] = ["prolonger"]
    sortie["matrice_decisions"][0]["defaut"] = "prolonger"
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, "matrice_decisions[0].options"), manques


def test_p1_6_refus_defaut_hors_des_options(sorties, dossier):
    sortie = operation(7, sorties)
    sortie["matrice_decisions"][0]["defaut"] = "ouvrir"
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, "matrice_decisions[0].defaut"), manques


def test_p1_6_defaut_lu_dans_sa_propre_ligne(sorties, dossier):
    """« ouvrir » est une option de la ligne 1, pas de la ligne 0 : la ligne 0 reste refusée."""
    sortie = operation(7, sorties)
    assert "ouvrir" in sortie["matrice_decisions"][1]["options"]
    sortie["matrice_decisions"][0]["defaut"] = "ouvrir"
    manques = _verifier(sortie, dossier)
    assert _nomme(manques, "matrice_decisions[0].defaut"), manques
    assert not _nomme(manques, "matrice_decisions[1]"), manques


# ------------------------------------------------------------------ P1-7


def test_p1_7_cle_a_deux_valeurs(sorties, dossier):
    sortie = operation(7, sorties)
    del sortie["matrice_decisions"]
    refus = _verifier(sortie, dossier, _portes(["P4"]))
    assert any(m.startswith("champ absent : matrice_decisions") for m in refus), refus
    accord = _verifier(sortie, dossier, _portes([]))
    assert not _nomme(accord, "matrice_decisions"), accord
    assert accord == [], accord


def test_p1_7_defaut_exige_p4(sorties, dossier):
    """Le défaut est `[P4]` : sans réglage, la matrice est exigée."""
    sortie = operation(7, sorties)
    del sortie["matrice_decisions"]
    manques = verifier_sortie(
        7, sortie, reglages={"monarque": "Monarque"}, base=dossier
    )
    assert any(m.startswith("champ absent : matrice_decisions") for m in manques), (
        manques
    )


def test_p1_7_quete_n_exige_pas_la_matrice(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["niveau"] = "quete"
    sortie.pop("matrice_decisions", None)
    manques = _verifier(sortie, dossier)
    assert not _nomme(manques, "matrice_decisions"), manques


def test_p1_7_campagne_exige_la_matrice(sorties, dossier):
    sortie = operation(7, sorties, "campagne")
    del sortie["matrice_decisions"]
    manques = _verifier(sortie, dossier)
    assert any(m.startswith("champ absent : matrice_decisions") for m in manques), (
        manques
    )


# ------------------------------------------------------------------ P1-8


def test_p1_8_gabarit_de_l_etape_7():
    texte = skill.rendre()["templates/etape-07-planifier.yaml"]
    gabarit = yaml.safe_load(texte)
    assert "matrice_decisions" in gabarit, texte
    ligne = gabarit["matrice_decisions"]
    assert isinstance(ligne, list) and ligne, texte
    assert set(CHAMPS) <= set(ligne[0]), ligne[0]


def test_p1_8_matrice_d_essai_complete():
    """Garde de l'essai : la matrice de référence porte les six champs sur chaque ligne."""
    for ligne in MATRICE:
        assert set(CHAMPS) == set(ligne)
        assert ligne["defaut"] in ligne["options"]

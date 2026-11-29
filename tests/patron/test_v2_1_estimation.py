"""V2-1 · l'estimation courante lisible par machine : critère V21-12.

Spécification : [source privée] (campagne).
EX-140 (faits, hypothèses avec propriétaire et expiration, état par rapport à la référence,
risques, conclusions et recommandations en tête) ; P45 (mise à jour sur événement autant qu'à
heure fixe) ; part de R33 (un fait porte sa preuve, sinon il reste une hypothèse).
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.patron import skill
from empire_harnais.patron.controle_etape import verifier_sortie

from .test_v2_1_blocs import REGLAGES_V21, complete, nomme


def _verifier(sortie: dict, dossier) -> list[str]:
    return verifier_sortie(9, sortie, reglages=REGLAGES_V21, base=dossier)


def test_v21_12_estimation_complete_acceptee(sorties, dossier):
    assert _verifier(complete(9, sorties), dossier) == []


def test_v21_12_sans_estimation_refusee(sorties, dossier):
    s = complete(9, sorties)
    del s["estimation"]
    manques = _verifier(s, dossier)
    assert "champ absent : estimation" in manques, manques


@pytest.mark.parametrize(
    "champ",
    [
        "conclusions",
        "recommandations",
        "faits",
        "hypotheses",
        "etat_reference",
        "risques",
        "mise_a_jour",
    ],
)
def test_v21_12_champ_absent_refuse(champ, sorties, dossier):
    s = complete(9, sorties)
    del s["estimation"][champ]
    manques = _verifier(s, dossier)
    assert nomme(manques, f"estimation.{champ}"), manques


@pytest.mark.parametrize("champ", ["conclusions", "recommandations"])
def test_v21_12_tete_vide_refusee(champ, sorties, dossier):
    s = complete(9, sorties)
    s["estimation"][champ] = []
    manques = _verifier(s, dossier)
    assert nomme(manques, f"estimation.{champ}"), manques


@pytest.mark.parametrize("champ", ["faits", "hypotheses", "risques"])
def test_v21_12_listes_vides_permises(champ, sorties, dossier):
    s = complete(9, sorties)
    s["estimation"][champ] = []
    assert _verifier(s, dossier) == []


def test_v21_12_fait_sans_preuve_refuse(sorties, dossier):
    s = complete(9, sorties)
    del s["estimation"]["faits"][0]["preuve"]
    manques = _verifier(s, dossier)
    assert nomme(manques, "estimation.faits[0].preuve"), manques


@pytest.mark.parametrize("champ", ["enonce", "proprietaire", "expire_le", "origine"])
def test_v21_12_hypothese_incomplete_refusee(champ, sorties, dossier):
    s = complete(9, sorties)
    del s["estimation"]["hypotheses"][0][champ]
    manques = _verifier(s, dossier)
    assert nomme(manques, f"estimation.hypotheses[0].{champ}"), manques


def test_v21_12_expiration_qui_n_est_pas_une_date(sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["hypotheses"][0]["expire_le"] = "bientôt"
    manques = _verifier(s, dossier)
    assert nomme(manques, "estimation.hypotheses[0].expire_le"), manques


def test_v21_12_hypothese_expiree_refusee(sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["hypotheses"][0]["expire_le"] = "2026-11-20"
    manques = _verifier(s, dossier)
    assert any("expir" in m and "estimation.hypotheses[0]" in m for m in manques), (
        manques
    )


def test_v21_12_hypothese_du_jour_acceptee(sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["hypotheses"][0]["expire_le"] = "2026-11-29"
    assert _verifier(s, dossier) == []


@pytest.mark.parametrize(
    "ecart", ["en_avance", "conforme", "en_retard", "hors_tolerance"]
)
def test_v21_12_les_quatre_ecarts_permis(ecart, sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["etat_reference"]["ecart"] = ecart
    assert _verifier(s, dossier) == []


def test_v21_12_ecart_inconnu_refuse(sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["etat_reference"]["ecart"] = "bien"
    manques = _verifier(s, dossier)
    assert nomme(manques, "estimation.etat_reference.ecart"), manques


@pytest.mark.parametrize("motif", ["heure_fixe", "porte", "surprise", "seuil"])
def test_v21_12_mise_a_jour_sur_evenement(motif, sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["mise_a_jour"]["motif"] = motif
    assert _verifier(s, dossier) == []


def test_v21_12_motif_inconnu_refuse(sorties, dossier):
    s = complete(9, sorties)
    s["estimation"]["mise_a_jour"]["motif"] = "au_hasard"
    manques = _verifier(s, dossier)
    assert nomme(manques, "estimation.mise_a_jour.motif"), manques


def test_v21_12_conclusions_et_recommandations_en_tete():
    gabarit = yaml.safe_load(skill.rendre()["templates/etape-09-executer.yaml"])
    estimation = gabarit["estimation"]
    assert list(estimation)[:2] == ["conclusions", "recommandations"], list(estimation)


def test_v21_12_estimation_courante_reste_un_texte(sorties, dossier):
    s = complete(9, sorties)
    s["estimation_courante"] = {"conclusions": ["le rythme tient"]}
    manques = _verifier(s, dossier)
    assert nomme(manques, "estimation_courante"), manques

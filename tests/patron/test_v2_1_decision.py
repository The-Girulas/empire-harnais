"""V2-1 · le classement, la fiche de décision, les questions qui manquent : V21-7 à V21-11.

Spécification : [source privée] (campagne).
EX-105 (la forme du classement, aucune carte fille avant une fiche complète), EX-109 (la
version réversible obligatoire), EX-117 (la règle d'arrêt nommée), EX-158 (le Contrôleur
demande quelles questions manquent, avant P2) ; P68 du tour à l'aveugle (les rôles de décision).
"""

from __future__ import annotations

import pytest

from empire_harnais.patron import passation
from empire_harnais.patron.controle_etape import verifier_sortie

from .test_v2_1_blocs import REGLAGES_V21, c, complete, nomme


def _verifier(n: int, sortie: dict, dossier, reglages: dict | None = None) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages or REGLAGES_V21, base=dossier)


# ------------------------------------------------------------------ V21-7


def test_v21_7_classement_complet_accepte(sorties, dossier):
    assert _verifier(1, complete(1, sorties), dossier) == []


@pytest.mark.parametrize("champ", ["forme", "moteur", "portes", "roles_decision"])
def test_v21_7_champ_absent_refuse(champ, sorties, dossier):
    s = complete(1, sorties)
    del s[champ]
    manques = _verifier(1, s, dossier)
    assert f"champ absent : {champ}" in manques, manques


@pytest.mark.parametrize(
    "champ, valeur",
    [("forme", "mixte"), ("moteur", "au_hasard")],
)
def test_v21_7_valeur_hors_choix_refusee(champ, valeur, sorties, dossier):
    s = complete(1, sorties)
    s[champ] = valeur
    manques = _verifier(1, s, dossier)
    assert nomme(manques, champ), manques


@pytest.mark.parametrize("forme", ["parallele", "sequentielle"])
def test_v21_7_les_deux_formes_permises(forme, sorties, dossier):
    s = complete(1, sorties)
    s["forme"] = forme
    assert _verifier(1, s, dossier) == []


@pytest.mark.parametrize("moteur", ["playbook", "expert", "essais", "stabiliser"])
def test_v21_7_les_quatre_moteurs_permis(moteur, sorties, dossier):
    s = complete(1, sorties)
    s["moteur"] = moteur
    assert _verifier(1, s, dossier) == []


def test_v21_7_porte_exigee_absente_refusee(sorties, dossier):
    s = complete(1, sorties)
    s["portes"] = [p for p in s["portes"] if p != "P4"]
    manques = _verifier(1, s, dossier)
    assert any("portes" in m and "P4" in m for m in manques), manques


@pytest.mark.parametrize("champ", ["recommande", "decide"])
def test_v21_7_role_de_decision_absent(champ, sorties, dossier):
    s = complete(1, sorties)
    del s["roles_decision"][champ]
    manques = _verifier(1, s, dossier)
    assert nomme(manques, f"roles_decision.{champ}"), manques


def test_v21_7_urgence_exige_le_confinement(sorties, dossier):
    s = complete(1, sorties)
    s["urgence"] = True
    manques = _verifier(1, s, dossier)
    assert nomme(manques, "confinement"), manques
    s["confinement"] = {"mesure": "l'envoi est suspendu", "alerte": "N2"}
    assert _verifier(1, s, dossier) == []


def test_v21_7_alerte_hors_n1_n2_refusee(sorties, dossier):
    s = complete(1, sorties)
    s["urgence"] = True
    s["confinement"] = {"mesure": "l'envoi est suspendu", "alerte": "N3"}
    manques = _verifier(1, s, dossier)
    assert nomme(manques, "confinement.alerte"), manques


# ------------------------------------------------------------------ V21-8


def test_v21_8_sans_fiche_aucune_fille():
    manques = passation.fille_permise(None, reglages=REGLAGES_V21)
    assert nomme(manques, "fiche de classement"), manques


def test_v21_8_fiche_incomplete_aucune_fille(sorties):
    s = complete(1, sorties)
    del s["forme"]
    manques = passation.fille_permise(s, reglages=REGLAGES_V21)
    assert "champ absent : forme" in manques, manques


def test_v21_8_fiche_complete_fille_permise(sorties):
    assert passation.fille_permise(complete(1, sorties), reglages=REGLAGES_V21) == []


# ------------------------------------------------------------------ V21-9


def test_v21_9_fiche_complete_acceptee(sorties, dossier):
    assert _verifier(6, complete(6, sorties), dossier) == []


def test_v21_9_sans_version_reversible_refusee(sorties, dossier):
    s = complete(6, sorties)
    del s["version_reversible"]
    manques = _verifier(6, s, dossier)
    assert "champ absent : version_reversible" in manques, manques


@pytest.mark.parametrize("champ", ["cherchee", "retenue"])
def test_v21_9_champ_absent(champ, sorties, dossier):
    s = complete(6, sorties)
    del s["version_reversible"][champ]
    manques = _verifier(6, s, dossier)
    assert nomme(manques, f"version_reversible.{champ}"), manques


def test_v21_9_retenue_exige_le_palier_initial(sorties, dossier):
    s = complete(6, sorties)
    s["version_reversible"]["retenue"] = True
    manques = _verifier(6, s, dossier)
    assert nomme(manques, "version_reversible.palier_initial"), manques


def test_v21_9_descente_d_un_cran_acceptee(sorties, dossier):
    s = complete(6, sorties)  # palier D1
    s["version_reversible"].update(retenue=True, palier_initial="D2")
    assert _verifier(6, s, dossier) == []


@pytest.mark.parametrize("initial", ["D1", "D3"])
def test_v21_9_descente_fausse_refusee(initial, sorties, dossier):
    s = complete(6, sorties)  # palier D1 : D2 seul est un cran au-dessus
    s["version_reversible"].update(retenue=True, palier_initial=initial)
    manques = _verifier(6, s, dossier)
    assert nomme(manques, "version_reversible"), manques


def test_v21_9_d0_reste_d0(sorties, dossier):
    s = complete(6, sorties)
    s["palier"] = "D0"
    s["version_reversible"].update(retenue=True, palier_initial="D0")
    manques = _verifier(6, s, dossier)
    assert not nomme(manques, "version_reversible"), manques


def test_v21_9_non_retenue_ne_touche_pas_le_palier(sorties, dossier):
    s = complete(6, sorties)
    s["version_reversible"].update(retenue=False, palier_initial="D3")
    manques = _verifier(6, s, dossier)
    assert not nomme(manques, "version_reversible"), manques


# ------------------------------------------------------------------ V21-10


def test_v21_10_sans_regle_d_arret_refusee(sorties, dossier):
    s = complete(6, sorties)
    del s["arret"]
    manques = _verifier(6, s, dossier)
    assert "champ absent : arret" in manques, manques


@pytest.mark.parametrize(
    "regle", ["valeur_information", "cout_au_dela", "saturation", "temps_ecoule"]
)
def test_v21_10_les_quatre_regles_permises(regle, sorties, dossier):
    s = complete(6, sorties)
    s["arret"]["regle"] = regle
    assert _verifier(6, s, dossier) == []


def test_v21_10_regle_inconnue_refusee(sorties, dossier):
    s = complete(6, sorties)
    s["arret"]["regle"] = "intuition"
    manques = _verifier(6, s, dossier)
    assert nomme(manques, "arret.regle"), manques


def test_v21_10_constat_absent_refuse(sorties, dossier):
    s = complete(6, sorties)
    del s["arret"]["constat"]
    manques = _verifier(6, s, dossier)
    assert nomme(manques, "arret.constat"), manques


# ------------------------------------------------------------------ V21-11


def test_v21_11_operation_complete_acceptee(sorties, dossier):
    assert _verifier(4, complete(4, sorties), dossier) == []


def test_v21_11_operation_sans_questions_refusee(sorties, dossier):
    s = complete(4, sorties)
    del s["questions_manquantes"]
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "champ absent : questions_manquantes"), manques


def test_v21_11_campagne_sans_questions_refusee(sorties, dossier):
    s = complete(4, sorties, niveau="campagne")
    del s["questions_manquantes"]
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "champ absent : questions_manquantes"), manques


def test_v21_11_quete_n_exige_rien(sorties, dossier):
    s = complete(4, sorties, niveau="quete")
    del s["questions_manquantes"]
    manques = _verifier(4, s, dossier, reglages={"monarque": "Monarque"})
    assert not nomme(manques, "questions_manquantes"), manques


def test_v21_11_par_un_autre_que_le_controleur_refuse(sorties, dossier):
    s = complete(4, sorties)
    s["questions_manquantes"]["par"] = "pilote"
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "questions_manquantes.par"), manques


def test_v21_11_ticket_sans_identifiant_refuse(sorties, dossier):
    s = complete(4, sorties)
    del s["questions_manquantes"]["reponses"][0]["ticket"]
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "questions_manquantes.reponses[0].ticket"), manques


def test_v21_11_refus_sans_raison_refuse(sorties, dossier):
    s = complete(4, sorties)
    del s["questions_manquantes"]["reponses"][1]["raison"]
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "questions_manquantes.reponses[1].raison"), manques


def test_v21_11_sort_inconnu_refuse(sorties, dossier):
    s = complete(4, sorties)
    s["questions_manquantes"]["reponses"][0]["sort"] = "plus_tard"
    manques = _verifier(4, s, dossier)
    assert nomme(manques, "questions_manquantes.reponses[0].sort"), manques


def test_v21_11_aucune_question_manquante_permise(sorties, dossier):
    s = complete(4, sorties)
    s["questions_manquantes"]["reponses"] = []
    assert _verifier(4, s, dossier) == []

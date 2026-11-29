"""V2-1 · la fin de carte et la passation : critères V21-1 à V21-6.

Spécification : [source privée] (campagne).
EX-066 (contrat de fin en cinq rubriques), EX-067 (fin jugée hors de l'exécutant, états
distincts), EX-069 (métadonnées de passation), EX-070 (une carte finie ne se rouvre jamais).
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.patron import passation, skill
from empire_harnais.patron.controle_etape import verifier_sortie
from empire_harnais.patron.documents import extraire_frontmatter
from empire_harnais.patron.formes import sans_accents

from .test_v2_1_blocs import (
    CONTRAT_FIN,
    PASSATION,
    REGLAGES_V21,
    c,
    complete,
    module,
    nomme,
)

RUBRIQUES = ("resultat", "verification", "contraintes", "perimetre", "arret")
CHAMPS_PASSATION = (
    "etat",
    "resume",
    "fichiers_changes",
    "verification",
    "dependances",
    "notes_reprise",
    "risque_residuel",
)


def _verifier(n: int, sortie: dict, dossier, reglages: dict | None = None) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages or REGLAGES_V21, base=dossier)


def _corps_a_la_main(fin: dict | None, etape: int = 9, niveau: str = "quete") -> str:
    patron = {"etape": etape, "niveau": niveau}
    if fin is not None:
        patron["fin"] = fin
    entete = yaml.safe_dump({"patron": patron}, allow_unicode=True, sort_keys=False)
    return f"---\n{entete}---\n\nLe récit de la carte.\n"


# ------------------------------------------------------------------ V21-1


def test_v21_1_plan_complet_accepte(sorties, dossier):
    assert _verifier(7, complete(7, sorties), dossier) == []


def test_v21_1_carte_sans_contrat_refusee(sorties, dossier):
    s = complete(7, sorties)
    del s["cartes"][0]["contrat_fin"]
    manques = _verifier(7, s, dossier)
    assert nomme(manques, "cartes[0].contrat_fin"), manques


@pytest.mark.parametrize("rubrique", RUBRIQUES)
def test_v21_1_rubrique_absente_refusee(rubrique, sorties, dossier):
    s = complete(7, sorties)
    del s["cartes"][1]["contrat_fin"][rubrique]
    manques = _verifier(7, s, dossier)
    assert nomme(manques, f"cartes[1].contrat_fin.{rubrique}"), manques


def test_v21_1_verification_sans_critere_refusee(sorties, dossier):
    s = complete(7, sorties)
    s["cartes"][0]["contrat_fin"]["verification"] = []
    manques = _verifier(7, s, dossier)
    assert nomme(manques, "cartes[0].contrat_fin.verification"), manques


def test_v21_1_contraintes_vides_permises(sorties, dossier):
    s = complete(7, sorties)
    s["cartes"][0]["contrat_fin"]["contraintes"] = []
    assert _verifier(7, s, dossier) == []


def test_v21_1_corps_ecrit_a_la_main_accepte():
    fin = module("fin")
    assert fin.contrat_de_carte(_corps_a_la_main(c(CONTRAT_FIN))) == []


def test_v21_1_corps_sans_entete_refuse():
    fin = module("fin")
    manques = fin.contrat_de_carte("Une carte sans en-tête.\n")
    assert nomme(manques, "contrat de fin"), manques


def test_v21_1_entete_sans_fin_refuse():
    fin = module("fin")
    manques = fin.contrat_de_carte(_corps_a_la_main(None))
    assert nomme(manques, "contrat de fin"), manques


@pytest.mark.parametrize("rubrique", RUBRIQUES)
def test_v21_1_corps_rubrique_absente_refuse(rubrique):
    fin = module("fin")
    contrat = c(CONTRAT_FIN)
    del contrat[rubrique]
    manques = fin.contrat_de_carte(_corps_a_la_main(contrat))
    assert nomme(manques, rubrique), manques


def test_v21_1_entete_au_dela_de_2000_refuse():
    fin = module("fin")
    contrat = {**c(CONTRAT_FIN), "resultat": "un rythme " * 260}
    manques = fin.contrat_de_carte(_corps_a_la_main(contrat))
    assert nomme(manques, "2000"), manques


def test_v21_1_corps_ecrit_par_le_patron():
    fin = module("fin")
    recit = "Le récit, très long. " * 600
    corps = fin.corps_de_carte(
        etape=9, niveau="quete", contrat_fin=c(CONTRAT_FIN), recit=recit
    )
    assert fin.contrat_de_carte(corps) == []
    entete = passation.entete_de_carte(corps)
    assert (entete.etape, entete.niveau) == (9, "quete")
    assert corps.index(recit.strip()[:30]) > 0
    fermeture = corps.index("\n---", 4)
    assert fermeture <= 2000, fermeture


def test_v21_1_corps_refuse_contrat_incomplet():
    fin = module("fin")
    contrat = c(CONTRAT_FIN)
    del contrat["arret"]
    with pytest.raises(ValueError):
        fin.corps_de_carte(etape=9, niveau="quete", contrat_fin=contrat)


def test_v21_1_corps_refuse_contrat_trop_long():
    fin = module("fin")
    contrat = {**c(CONTRAT_FIN), "resultat": "un rythme " * 260}
    with pytest.raises(ValueError):
        fin.corps_de_carte(etape=9, niveau="quete", contrat_fin=contrat)


# ------------------------------------------------------------------ V21-2


@pytest.mark.parametrize("n", [9, 12])
def test_v21_2_sortie_complete_acceptee(n, sorties, dossier):
    assert _verifier(n, complete(n, sorties), dossier) == []


@pytest.mark.parametrize("n", [9, 12])
def test_v21_2_sans_passation_refusee(n, sorties, dossier):
    s = complete(n, sorties)
    del s["passation"]
    manques = _verifier(n, s, dossier)
    assert "champ absent : passation" in manques, manques


@pytest.mark.parametrize("champ", CHAMPS_PASSATION)
def test_v21_2_champ_de_passation_absent(champ, sorties, dossier):
    s = complete(9, sorties)
    del s["passation"][champ]
    manques = _verifier(9, s, dossier)
    assert nomme(manques, f"passation.{champ}"), manques


@pytest.mark.parametrize("champ", ("fichiers_changes", "dependances"))
def test_v21_2_listes_vides_permises(champ, sorties, dossier):
    s = complete(9, sorties)
    s["passation"][champ] = []
    assert _verifier(9, s, dossier) == []


def test_v21_2_bloque_exige_sa_raison(sorties, dossier):
    s = complete(9, sorties)
    s["passation"]["etat"] = "bloque"
    manques = _verifier(9, s, dossier)
    assert nomme(manques, "passation.raison_blocage"), manques
    s["passation"]["raison_blocage"] = "l'accès au journal manque"
    assert _verifier(9, s, dossier) == []


def test_v21_2_budget_exige_le_budget_atteint(sorties, dossier):
    s = complete(9, sorties)
    s["passation"]["etat"] = "budget"
    manques = _verifier(9, s, dossier)
    assert nomme(manques, "passation.budget_atteint"), manques
    s["passation"]["budget_atteint"] = "deux jours d'agents consommés"
    assert _verifier(9, s, dossier) == []


# ------------------------------------------------------------------ V21-3


@pytest.mark.parametrize("etat", ["impossible", "fini", ""])
def test_v21_3_etat_hors_des_trois_refuse(etat, sorties, dossier):
    s = complete(9, sorties)
    s["passation"]["etat"] = etat
    manques = _verifier(9, s, dossier)
    assert nomme(manques, "passation.etat"), manques


def test_v21_3_etat_de_fin_distingue_les_quatre(sorties):
    fin = module("fin")
    s = complete(9, sorties)
    assert fin.etat_de_fin(s) == "termine"
    for etat in ("budget", "bloque"):
        s["passation"]["etat"] = etat
        assert fin.etat_de_fin(s) == etat
    impossible = {
        "etape": 9,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "impossible": {"raison": "l'accès manque", "preuve": "la commande rend 1"},
    }
    assert fin.etat_de_fin(impossible) == "impossible"
    assert fin.etat_de_fin(c(sorties[3])) is None


def test_v21_3_metadonnees_de_kanban_complete(sorties):
    fin = module("fin")
    s = complete(9, sorties)
    chemin = "/tmp/essai/preuves.md"
    meta = fin.metadonnees(s, etape=9, chemin=chemin)
    assert meta["changed_files"] == PASSATION["fichiers_changes"]
    assert meta["patron"]["etape"] == 9
    assert meta["patron"]["sortie"] == chemin
    assert meta["patron"]["etat"] == "termine"
    assert meta["patron"]["passation"] == PASSATION
    assert passation.chemin_sortie({"metadata": meta, "artifacts": [chemin]}) == chemin


# ------------------------------------------------------------------ V21-4


def test_v21_4_fin_sans_action_refusee(sorties):
    fin = module("fin")
    j = fin.juger_cloture(
        complete(9, sorties), actions_executees=0, preuve_montree=True
    )
    assert j.issue == "refus"
    assert "sans action" in j.message


def test_v21_4_premiere_declaration_montre_la_preuve(sorties):
    fin = module("fin")
    s = complete(9, sorties)
    j = fin.juger_cloture(s, actions_executees=3, preuve_montree=False)
    assert j.issue == "reconfirmer"
    for preuve in s["preuves"]:
        assert preuve["reference"] in j.message


def test_v21_4_reconfirmee_acceptee(sorties):
    fin = module("fin")
    j = fin.juger_cloture(
        complete(9, sorties), actions_executees=3, preuve_montree=True
    )
    assert j.issue == "accepte"


@pytest.mark.parametrize("etat", ["budget", "bloque"])
def test_v21_4_budget_et_bloque_ne_disent_pas_fini(etat, sorties):
    fin = module("fin")
    s = complete(9, sorties)
    s["passation"]["etat"] = etat
    s["passation"]["raison_blocage"] = "l'accès manque"
    s["passation"]["budget_atteint"] = "deux jours"
    j = fin.juger_cloture(s, actions_executees=0, preuve_montree=False)
    assert j.issue == "accepte"


def test_v21_4_impossible_ne_dit_pas_fini():
    fin = module("fin")
    s = {
        "etape": 9,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "impossible": {"raison": "l'accès manque", "preuve": "la commande rend 1"},
    }
    j = fin.juger_cloture(s, actions_executees=0, preuve_montree=False)
    assert j.issue == "accepte"


# ------------------------------------------------------------------ V21-5


def test_v21_5_verdict_bloque_avec_sa_raison(sorties, dossier):
    s = c(sorties[10])
    s["verdict"] = "bloque"
    s["raison_blocage"] = "la commande de vérification ne tourne pas sans l'accès"
    assert _verifier(10, s, dossier) == []


def test_v21_5_verdict_bloque_sans_raison_refuse(sorties, dossier):
    s = c(sorties[10])
    s["verdict"] = "bloque"
    manques = _verifier(10, s, dossier)
    assert nomme(manques, "raison_blocage"), manques


def test_v21_5_l_orchestrateur_n_est_pas_verificateur(sorties, dossier):
    s = c(sorties[10])
    s["verificateur"] = "orchestrateur"
    manques = _verifier(10, s, dossier)
    assert nomme(manques, "verificateur"), manques


def test_v21_5_sans_reglage_la_regle_se_tait(sorties, dossier):
    s = c(sorties[10])
    s["verificateur"] = "orchestrateur"
    manques = _verifier(10, s, dossier, reglages={"monarque": "Monarque"})
    assert not nomme(manques, "verificateur"), manques


# ------------------------------------------------------------------ V21-6


def _fille(**dessus):
    fin = module("fin")
    args = dict(
        parent="t_parent",
        titre="la suite du rythme",
        resume="le rythme est écrit ; il reste à le tenir un mois",
        passation=c(PASSATION),
        etape=9,
        niveau="quete",
        contrat_fin=c(CONTRAT_FIN),
    )
    args.update(dessus)
    return fin.carte_fille(**args)


def test_v21_6_carte_fille_liee_et_nourrie():
    fin = module("fin")
    args = _fille()
    assert args["parents"] == ["t_parent"]
    assert args["title"] == "la suite du rythme"
    assert set(args) <= {"title", "assignee", "body", "parents", "tenant", "priority"}
    entete = extraire_frontmatter(args["body"])["patron"]
    assert entete["parent"] == "t_parent"
    assert (
        entete["resume_parent"] == "le rythme est écrit ; il reste à le tenir un mois"
    )
    assert entete["passation_parent"] == PASSATION
    assert fin.contrat_de_carte(args["body"]) == []


def test_v21_6_resume_vide_refuse():
    with pytest.raises(ValueError, match="resume"):
        _fille(resume="  ")


def test_v21_6_passation_incomplete_refusee():
    incomplete = c(PASSATION)
    del incomplete["notes_reprise"]
    with pytest.raises(ValueError, match="notes_reprise"):
        _fille(passation=incomplete)


def test_v21_6_la_reference_dit_la_carte_fille():
    texte = sans_accents(skill.rendre()["references/etape-12-clore.md"])
    assert "ne se rouvre jamais" in texte
    assert "carte fille" in texte

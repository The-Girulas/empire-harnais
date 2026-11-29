"""V2-1, essais du soldat : les cas que les tests de l'auteur ne couvrent pas.

Spécification : [source privée] (campagne).
Chaque essai joue un bord d'une fonction de V2-1 : le gabarit du brief rempli, la clôture d'une
sortie sans passation, la carte fille trop longue, les règles sans réglage posé.
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.patron import brief, contrats, fin, passation, skill
from empire_harnais.patron.controle_etape import verifier_sortie

from .test_v2_1_blocs import CONTRAT_FIN, PASSATION, REGLAGES_V21, c, complete, nomme
from .test_v2_1_brief import BRIEF


def _fille(**dessus):
    args = dict(
        parent="t_parent",
        titre="la suite",
        resume="il reste à tenir le rythme",
        passation=c(PASSATION),
        etape=9,
        niveau="quete",
        contrat_fin=c(CONTRAT_FIN),
    )
    args.update(dessus)
    return fin.carte_fille(**args)


def test_le_gabarit_du_brief_porte_les_six_champs_dans_l_ordre():
    gabarit = yaml.safe_load(skill.rendre()["templates/brief-soldat.yaml"])
    assert tuple(gabarit) == brief.CHAMPS


def test_le_gabarit_du_brief_rempli_passe_le_controle():
    gabarit = yaml.safe_load(skill.rendre()["templates/brief-soldat.yaml"])
    gabarit.update(
        objectif="relever les créneaux",
        outils=["lecture"],
        limites=["lecture seule"],
        angle="par l'agenda",
        brouillon="/tmp/essai/b1",
    )
    assert brief.verifier_brief(gabarit) == []


def test_le_gabarit_du_brief_vide_est_refuse():
    gabarit = yaml.safe_load(skill.rendre()["templates/brief-soldat.yaml"])
    manques = brief.verifier_brief(gabarit)
    for champ in ("objectif", "outils", "limites", "angle", "brouillon"):
        assert nomme(manques, champ), manques


def test_les_contrats_restent_coherents():
    assert contrats.incoherences({}) == []


def test_brief_sur_plusieurs_lignes_refuse_pour_l_angle_et_le_brouillon():
    b = c(BRIEF)
    b["angle"] = "un angle\nsur deux lignes"
    b["brouillon"] = "/tmp/essai/b\n/tmp/autre"
    manques = brief.verifier_brief(b)
    assert nomme(manques, "angle"), manques
    assert nomme(manques, "brouillon"), manques


def test_resultat_sans_dictionnaire_refuse():
    assert nomme(brief.resultat_valide(None), "schema")
    assert nomme(brief.resultat_valide({"schema_valid": "oui"}), "schema")


def test_lot_de_forme_inconnue_refuse():
    manques = brief.verifier_lot([c(BRIEF)], forme="mixte")
    assert nomme(manques, "forme"), manques


def test_taches_au_brouillon_imbrique_refusees():
    autre = c(BRIEF)
    autre["angle"] = "un autre angle"
    autre["brouillon"] = BRIEF["brouillon"] + "/sous"
    taches = [brief.tache_hermes(c(BRIEF)), brief.tache_hermes(autre)]
    assert nomme(brief.verifier_taches(taches), "brouillon")


def test_taches_au_brouillon_relatif_refusees():
    taches = [
        {
            "goal": "a",
            "output_schema": c(BRIEF["format_sortie"]),
            "context": f"Angle : {angle}\nBrouillon : {chemin}",
        }
        for angle, chemin in (("un", "brouillons/a"), ("deux", "/tmp/essai/b"))
    ]
    assert nomme(brief.verifier_taches(taches), "taches[0].brouillon")


def test_cloture_d_une_sortie_sans_passation_accepte():
    j = fin.juger_cloture({"etape": 3}, actions_executees=0, preuve_montree=False)
    assert j.issue == "accepte"


def test_etat_de_fin_ignore_un_etat_mal_forme():
    assert fin.etat_de_fin({"passation": {"etat": 3}}) is None
    assert fin.etat_de_fin("texte") is None


def test_metadonnees_d_une_sortie_impossible_sans_passation():
    sortie = {"impossible": {"raison": "x", "preuve": "y"}}
    meta = fin.metadonnees(sortie, etape=9, chemin="/tmp/s.md")
    assert meta["changed_files"] == []
    assert meta["patron"]["etat"] == "impossible"
    assert "passation" not in meta["patron"]


def test_metadonnees_ne_partagent_pas_la_passation(sorties):
    s = complete(9, sorties)
    meta = fin.metadonnees(s, etape=9, chemin="/tmp/s.md")
    meta["patron"]["passation"]["resume"] = "changé"
    assert s["passation"]["resume"] == PASSATION["resume"]


def test_carte_fille_trop_longue_pour_la_tete_refusee():
    longue = {**c(PASSATION), "notes_reprise": "relire tout le dossier " * 120}
    with pytest.raises(ValueError, match="2000"):
        _fille(passation=longue)


def test_carte_fille_d_une_passation_bloquee_sans_raison_refusee():
    bloquee = {**c(PASSATION), "etat": "bloque"}
    with pytest.raises(ValueError, match="raison_blocage"):
        _fille(passation=bloquee)


@pytest.mark.parametrize("champ", ["parent", "titre"])
def test_carte_fille_sans_parent_ni_titre_refusee(champ):
    with pytest.raises(ValueError, match=champ):
        _fille(**{champ: " "})


def test_carte_fille_reste_une_carte_au_patron():
    entete = passation.entete_de_carte(_fille()["body"])
    assert (entete.etape, entete.niveau) == (9, "quete")


def test_contrat_de_carte_d_un_en_tete_illisible_est_un_manque():
    manques = fin.contrat_de_carte("---\npatron: [\n---\ncorps\n")
    assert manques and nomme(manques, "en-tête")


def test_contrat_de_carte_hors_patron_se_dit_absent():
    manques = fin.contrat_de_carte("---\nautre: 1\n---\ncorps\n")
    assert nomme(manques, "contrat de fin"), manques


def test_corps_de_carte_ecrit_pour_un_niveau_inconnu_refuse():
    with pytest.raises(ValueError):
        fin.corps_de_carte(etape=9, niveau="demi", contrat_fin=c(CONTRAT_FIN))


def test_fille_permise_d_une_fiche_illisible():
    assert passation.fille_permise("texte", reglages=REGLAGES_V21) != []


def test_controleur_sans_reglage_la_regle_se_tait(sorties, dossier):
    s = complete(4, sorties)
    s["questions_manquantes"]["par"] = "quelqu'un"
    manques = verifier_sortie(4, s, reglages={"monarque": "M"}, base=dossier)
    assert not nomme(manques, "questions_manquantes.par"), manques


@pytest.mark.parametrize("initial, palier", [("D1", "D0"), ("D3", "D2"), ("D0", "D0")])
def test_descente_d_un_cran_pour_chaque_palier(initial, palier, sorties, dossier):
    s = complete(6, sorties)
    s["palier"] = palier
    s["version_reversible"].update(retenue=True, palier_initial=initial)
    manques = verifier_sortie(6, s, reglages=REGLAGES_V21, base=dossier)
    assert not nomme(manques, "version_reversible"), manques


def test_porte_de_la_fiche_sans_les_portes_du_niveau(sorties, dossier):
    s = complete(1, sorties, niveau="quete")
    s["portes"] = ["P1", "P6", "P7"]
    manques = verifier_sortie(1, s, reglages=REGLAGES_V21, base=dossier)
    assert any("portes" in m and "P8" in m for m in manques), manques
    s["portes"] = ["P1", "P6", "P7", "P8"]
    assert verifier_sortie(1, s, reglages=REGLAGES_V21, base=dossier) == []


def test_passation_exigee_a_l_etape_12_en_campagne(sorties, dossier):
    s = complete(12, sorties, niveau="campagne")
    del s["passation"]
    manques = verifier_sortie(12, s, reglages=REGLAGES_V21, base=dossier)
    assert "champ absent : passation" in manques, manques


def test_hypothese_a_date_de_type_date_comparee(sorties, dossier):
    import datetime as dt

    s = complete(9, sorties)
    s["estimation"]["hypotheses"][0]["expire_le"] = dt.date(2026, 11, 20)
    s["estimation"]["mise_a_jour"]["le"] = dt.date(2026, 11, 29)
    manques = verifier_sortie(9, s, reglages=REGLAGES_V21, base=dossier)
    assert any("expir" in m and "estimation.hypotheses[0]" in m for m in manques)


def test_le_skill_porte_les_regles_et_les_lectures_de_l_etape_9():
    texte = skill.rendre()["references/etape-09-executer.md"]
    assert "## À lire à la demande" in texte
    assert "references/decision-pieges-et-mythes.md" in texte
    assert "`passation.etat`" in texte

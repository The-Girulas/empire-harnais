"""R-1 à R-5 · L'état de la revue adverse d'une carte, tiré du fichier `show`.

Spécification : [source privée]. Aucun modèle :
la carte, ses commentaires et ses événements sont synthétiques (fin_r_montage.py).
"""

from __future__ import annotations

import pytest

from .fin_r_montage import (
    CONTROLEUR,
    CORPS_SENSIBLE,
    EXECUTANT,
    GO,
    TIERS,
    Carte,
    carte_deux_tours,
    reglages,
)


def _etat(carte: Carte, tmp_path, surcharges=None) -> dict:
    from empire_harnais import adverse

    return adverse.etat(carte.show(), reglages(tmp_path, surcharges))


# ---------------------------------------------------------------- R-1, la carte sensible


@pytest.mark.parametrize("motif", ["D3", "irreversible", "zone_dangereuse"])
def test_r_1_un_marqueur_de_motif_en_tete_rend_la_carte_sensible(tmp_path, motif):
    e = _etat(Carte(corps=f"But : agir.\n[sensible:{motif}]\n"), tmp_path)
    assert e["sensible"] is True
    assert e["motifs"] == [motif]


def test_r_1_sans_marqueur_la_carte_est_hors(tmp_path):
    e = _etat(Carte(corps="But : relire un brouillon.\n"), tmp_path)
    assert e["sensible"] is False
    assert e["phase"] == "hors"
    assert e["prochain"] is None


def test_r_1_un_marqueur_au_dela_du_caractere_2000_ne_compte_pas(tmp_path):
    corps = "x" * 2000 + "\n[sensible:D3]\n"
    assert _etat(Carte(corps=corps), tmp_path)["sensible"] is False


def test_r_1_un_marqueur_qui_finit_avant_le_caractere_2000_compte(tmp_path):
    marque = "[sensible:D3]"
    corps = "x" * (2000 - len(marque)) + marque
    assert len(corps) == 2000
    assert _etat(Carte(corps=corps), tmp_path)["sensible"] is True


def test_r_1_un_motif_inconnu_ne_compte_pas(tmp_path):
    assert _etat(Carte(corps="[sensible:urgent]\n"), tmp_path)["sensible"] is False


def test_r_1_essai_a_deux_valeurs_des_motifs(tmp_path):
    carte = Carte(corps="[sensible:zone_dangereuse]\n")
    assert _etat(carte, tmp_path)["sensible"] is True
    assert _etat(carte, tmp_path, {"adverse.motifs": ["D3"]})["sensible"] is False


def test_r_1_les_motifs_sans_doublon_dans_l_ordre_du_reglage(tmp_path):
    corps = "[sensible:zone_dangereuse]\n[sensible:D3]\n[sensible:D3]\n"
    assert _etat(Carte(corps=corps), tmp_path)["motifs"] == ["D3", "zone_dangereuse"]


def test_r_1_un_blocage_porteur_du_marqueur_de_go_rend_la_carte_irreversible(tmp_path):
    carte = Carte(corps="But : déposer.\n").bloquer(GO)
    e = _etat(carte, tmp_path)
    assert e["sensible"] is True
    assert e["motifs"] == ["irreversible"]


def test_r_1_le_marqueur_de_go_suit_le_reglage_de_l_irreversible(tmp_path):
    carte = Carte(corps="But : déposer.\n").bloquer("<<go:depot>> déposer")
    assert _etat(carte, tmp_path)["sensible"] is False
    e = _etat(carte, tmp_path, {"irreversible.marqueur_go": "<<go:{classe}>>"})
    assert e["sensible"] is True


def test_r_1_le_go_ne_rend_pas_sensible_sans_le_motif_irreversible(tmp_path):
    carte = Carte(corps="But : déposer.\n").bloquer(GO)
    assert _etat(carte, tmp_path, {"adverse.motifs": ["D3"]})["sensible"] is False


# ---------------------------------------------------------------- R-2, les tours


def test_r_2_deux_tours_par_defaut(tmp_path):
    e = _etat(Carte(), tmp_path)
    assert e["tours_max"] == 2
    assert e["tours_faits"] == 0


def test_r_2_les_tours_suivent_adverse_tours(tmp_path):
    assert _etat(Carte(), tmp_path, {"adverse.tours": 5})["tours_max"] == 5


def test_r_2_essai_a_deux_valeurs_des_tours(tmp_path):
    carte = carte_deux_tours()
    sous_deux = _etat(carte, tmp_path)
    assert sous_deux["tours_faits"] == 2
    assert sous_deux["phase"] == "dossier"
    sous_trois = _etat(carte, tmp_path, {"adverse.tours": 3})
    assert sous_trois["tours_faits"] == 2
    assert sous_trois["phase"] == "reponse"
    assert sous_trois["prochain"] == "executant"


def test_r_2_une_revue_vers_un_autre_relecteur_ne_compte_pas(tmp_path):
    carte = Carte()
    carte.revue(reviewer=EXECUTANT)
    carte.objecter(("O1", "à revoir"))
    carte.changements(reviewer=EXECUTANT)
    e = _etat(carte, tmp_path)
    assert e["tours_faits"] == 0
    assert e["phase"] == "preparation"


def test_r_2_une_revue_sans_relecteur_ne_compte_pas(tmp_path):
    carte = Carte()
    carte.evenement(
        "review_requested", {"summary": "s", "implementer": EXECUTANT, "reviewer": None}
    )
    carte.evenement(
        "changes_requested",
        {"reason": "r", "implementer": EXECUTANT, "reviewer": None, "status": "ready"},
    )
    assert _etat(carte, tmp_path)["tours_faits"] == 0


def test_r_2_le_controleur_se_compare_sans_casse_ni_blancs(tmp_path):
    carte = Carte()
    carte.revue(reviewer=CONTROLEUR.upper())
    carte.objecter(("O1", "à revoir"))
    carte.changements(reviewer=f"  {CONTROLEUR.upper()} ")
    e = _etat(carte, tmp_path)
    assert e["tours_faits"] == 1
    assert e["phase"] == "reponse"


def test_r_2_le_controleur_vient_de_profils_controleur(tmp_path):
    carte = carte_deux_tours()
    e = _etat(carte, tmp_path, {"profils.controleur": "autre-relecteur"})
    assert e["controleur"] == "autre-relecteur"
    assert e["tours_faits"] == 0
    assert e["objections"] == []


# ---------------------------------------------------------------- R-3, la phase


def test_r_3_preparation_avant_toute_revue(tmp_path):
    e = _etat(Carte(), tmp_path)
    assert (e["phase"], e["prochain"]) == ("preparation", "executant")


def test_r_3_objection_quand_la_revue_est_ouverte(tmp_path):
    carte = Carte().revue()
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"]) == ("objection", "controleur")


def test_r_3_objection_au_second_tour(tmp_path):
    carte = (
        Carte()
        .tour(objections=(("O1", "à revoir"),), reponses=(("O1", "revu"),))
        .revue()
    )
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"], e["tours_faits"]) == (
        "objection",
        "controleur",
        1,
    )


def test_r_3_reponse_apres_un_tour_qui_laisse_une_objection(tmp_path):
    carte = Carte().tour(objections=(("O1", "à revoir"),))
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"]) == ("reponse", "executant")


def test_r_3_dossier_tot_quand_aucune_objection_ne_reste(tmp_path):
    carte = Carte().tour()
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"], e["tours_faits"]) == ("dossier", "executant", 1)


def test_r_3_dossier_tot_quand_tout_est_leve(tmp_path):
    carte = (
        Carte()
        .tour(objections=(("O1", "à revoir"),), reponses=(("O1", "revu"),))
        .tour(levees=("O1",))
    )
    e = _etat(carte, tmp_path, {"adverse.tours": 4})
    assert (e["phase"], e["tours_faits"], e["non_levees"]) == ("dossier", 2, [])


def test_r_3_dossier_quand_les_tours_sont_faits(tmp_path):
    e = _etat(carte_deux_tours(), tmp_path)
    assert (e["phase"], e["prochain"]) == ("dossier", "executant")
    assert e["non_levees"] == ["O2", "O3"]


def test_r_3_go_demande_puis_go_donne(tmp_path):
    carte = carte_deux_tours().bloquer()
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"]) == ("go_demande", "monarque")
    carte.debloquer()
    e = _etat(carte, tmp_path)
    assert (e["phase"], e["prochain"]) == ("go_donne", "executant")


def test_r_3_un_blocage_d_avant_le_dernier_retour_n_est_pas_la_demande_de_go(tmp_path):
    carte = Carte().bloquer().debloquer()
    carte.tour()
    e = _etat(carte, tmp_path)
    assert e["phase"] == "dossier"


def test_r_3_un_blocage_d_un_autre_genre_n_est_pas_la_demande_de_go(tmp_path):
    carte = carte_deux_tours().bloquer("en attente du greffe", sorte="dependency")
    assert _etat(carte, tmp_path)["phase"] == "dossier"


def test_r_3_un_blocage_needs_input_pendant_les_tours_ne_saute_pas_la_revue(tmp_path):
    carte = Carte().tour(objections=(("O1", "à revoir"),)).bloquer()
    e = _etat(carte, tmp_path)
    assert e["phase"] == "reponse"


# ---------------------------------------------------------------- R-4, objections et levées


def test_r_4_les_objections_dans_l_ordre_avec_leur_tour_et_leur_reponse(tmp_path):
    e = _etat(carte_deux_tours(), tmp_path)
    assert e["objections"] == [
        {
            "id": "O1",
            "texte": "la pièce 3 n'est pas signée",
            "tour": 1,
            "levee": True,
            "reponse": "signée, voir pièce 3 bis",
        },
        {
            "id": "O2",
            "texte": "le délai court du 2",
            "tour": 1,
            "levee": False,
            "reponse": "le délai court du 5",
        },
        {
            "id": "O3",
            "texte": "le bordereau manque",
            "tour": 2,
            "levee": False,
            "reponse": "bordereau ajouté",
        },
    ]
    assert e["carte"] == "t_r36a"
    assert e["controleur"] == CONTROLEUR
    assert e["executant"] == EXECUTANT


def test_r_4_une_objection_de_l_executant_est_ignoree(tmp_path):
    carte = Carte().revue()
    carte.objecter(("O9", "fausse objection"), auteur=EXECUTANT)
    carte.changements()
    e = _etat(carte, tmp_path)
    assert e["objections"] == []
    assert e["phase"] == "dossier"


def test_r_4_une_levee_de_l_executant_ne_leve_rien(tmp_path):
    carte = Carte().tour(objections=(("O1", "à revoir"),))
    carte.lever("O1", auteur=EXECUTANT)
    e = _etat(carte, tmp_path)
    assert e["non_levees"] == ["O1"]
    assert e["phase"] == "reponse"


def test_r_4_un_tiers_n_objecte_ni_ne_leve_ni_ne_repond(tmp_path):
    carte = Carte().revue()
    carte.objecter(("O1", "à revoir"))
    carte.objecter(("O7", "objection d'un tiers"), auteur=TIERS)
    carte.lever("O1", auteur=TIERS)
    carte.changements()
    carte.repondre(("O1", "réponse d'un tiers"), auteur=TIERS)
    e = _etat(carte, tmp_path)
    assert [o["id"] for o in e["objections"]] == ["O1"]
    assert e["non_levees"] == ["O1"]
    assert e["objections"][0]["reponse"] is None


def test_r_4_l_auteur_du_controleur_se_compare_sans_casse(tmp_path):
    carte = Carte().revue()
    carte.objecter(("O1", "à revoir"), auteur=CONTROLEUR.upper())
    carte.changements()
    assert _etat(carte, tmp_path)["non_levees"] == ["O1"]


def test_r_4_une_objection_redite_apres_sa_levee_est_rouverte(tmp_path):
    carte = (
        Carte()
        .tour(objections=(("O1", "premier texte"),))
        .tour(levees=("O1",), objections=(("O1", "second texte"),))
    )
    e = _etat(carte, tmp_path, {"adverse.tours": 3})
    assert e["non_levees"] == ["O1"]
    assert e["objections"][0]["texte"] == "premier texte"
    assert e["objections"][0]["tour"] == 1
    assert e["objections"][0]["levee"] is False


def test_r_4_une_levee_d_un_identifiant_inconnu_ne_fait_rien(tmp_path):
    carte = Carte().tour(levees=("O42",), objections=(("O1", "à revoir"),))
    e = _etat(carte, tmp_path)
    assert [o["id"] for o in e["objections"]] == ["O1"]


def test_r_4_la_derniere_reponse_est_gardee(tmp_path):
    carte = Carte().tour(
        objections=(("O1", "à revoir"),), reponses=(("O1", "première"),)
    )
    carte.repondre(("O1", "seconde"))
    assert _etat(carte, tmp_path)["objections"][0]["reponse"] == "seconde"


def test_r_4_marqueurs_en_puce_et_en_retrait(tmp_path):
    carte = Carte().revue()
    carte.commenter(
        CONTROLEUR,
        "Mes objections :\n  - [objection:A-1] la date\n* [objection:B_2] le montant\n"
        "texte [objection:C3] au milieu d'une ligne",
    )
    carte.changements()
    e = _etat(carte, tmp_path)
    assert [o["id"] for o in e["objections"]] == ["A-1", "B_2"]
    assert e["objections"][0]["texte"] == "la date"


def test_r_4_le_tour_d_une_objection_ecrite_dans_la_seconde_du_retour(tmp_path):
    carte = Carte().revue()
    carte.objecter(("O1", "à revoir"))
    carte.changements(meme_seconde=True)
    carte.revue()
    carte.objecter(("O2", "autre"))
    carte.changements(meme_seconde=True)
    e = _etat(carte, tmp_path, {"adverse.tours": 3})
    assert [(o["id"], o["tour"]) for o in e["objections"]] == [("O1", 1), ("O2", 2)]


def test_r_4_une_objection_hors_tour_reste_non_levee(tmp_path):
    carte = carte_deux_tours()
    carte.objecter(("O4", "objection tardive"))
    e = _etat(carte, tmp_path)
    assert e["phase"] == "dossier"
    assert e["non_levees"] == ["O2", "O3", "O4"]
    assert e["objections"][-1]["tour"] == 3


def test_r_4_l_executant_vient_de_l_implementer_de_la_revue(tmp_path):
    carte = Carte()
    carte.revue(implementer="poste-x")
    carte.objecter(("O1", "à revoir"))
    carte.changements()
    carte.repondre(("O1", "réponse de l'assigné"), auteur=EXECUTANT)
    carte.repondre(("O1", "revu"), auteur="poste-x")
    carte.repondre(("O1", "réponse de l'assigné, plus tard"), auteur=EXECUTANT)
    e = _etat(carte, tmp_path)
    assert e["executant"] == "poste-x"
    assert e["objections"][0]["reponse"] == "revu"


def test_r_4_sans_revue_l_executant_est_l_assigne(tmp_path):
    e = _etat(Carte(executant="tresorier-x"), tmp_path)
    assert e["executant"] == "tresorier-x"


# ---------------------------------------------------------------- R-5, la famille


def test_r_5_un_controleur_de_la_famille_des_executants_est_refuse(tmp_path):
    from empire_harnais import adverse

    r = reglages(tmp_path, {"modeles.controleur": "xiaomi/autre-modele"})
    with pytest.raises(adverse.Refus) as refus:
        adverse.etat(carte_deux_tours().show(), r)
    assert "modeles.controleur" in str(refus.value)


def test_r_5_la_famille_du_controleur_est_rendue(tmp_path):
    assert _etat(Carte(), tmp_path)["famille_controleur"] == "meta"


def test_r_5_un_modele_non_choisi_passe_signale(tmp_path):
    e = _etat(Carte(), tmp_path, {"modeles.controleur": None})
    assert e["famille_controleur"] == "non choisi"


def test_r_5_la_famille_n_est_pas_jugee_hors_carte_sensible(tmp_path):
    e = _etat(
        Carte(corps="But : relire.\n"),
        tmp_path,
        {"modeles.controleur": "xiaomi/autre-modele"},
    )
    assert e["phase"] == "hors"


def test_r_5_refus_est_une_valueerror():
    from empire_harnais import adverse

    assert issubclass(adverse.Refus, ValueError)


# ---------------------------------------------------------------- les défauts


def test_r_2_les_defauts_du_module():
    from empire_harnais import adverse

    assert adverse.DEFAUTS == {
        "tours": 2,
        "motifs": ["D3", "irreversible", "zone_dangereuse"],
    }


def test_r_11_l_etat_ne_change_pas_le_show(tmp_path):
    from empire_harnais import adverse

    show = carte_deux_tours(CORPS_SENSIBLE).show()
    copie = __import__("copy").deepcopy(show)
    adverse.etat(show, reglages(tmp_path))
    assert show == copie


@pytest.mark.parametrize(
    "cle, valeur",
    [
        ("adverse.tours", 0),
        ("adverse.tours", "deux"),
        ("adverse.tours", True),
        ("adverse.motifs", "D3"),
        ("adverse.motifs", [3]),
    ],
    ids=["tours-zero", "tours-texte", "tours-booleen", "motifs-texte", "motifs-nombre"],
)
def test_r_2_un_reglage_refuse_leve_refus_qui_nomme_la_cle(tmp_path, cle, valeur):
    from empire_harnais import adverse

    with pytest.raises(adverse.Refus) as refus:
        adverse.etat(carte_deux_tours().show(), reglages(tmp_path, {cle: valeur}))
    assert cle in str(refus.value)

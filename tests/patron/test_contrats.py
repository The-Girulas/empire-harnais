"""La cohérence des contrats : 12 étapes, 5 mouvements, 10 portes, 4 niveaux, table d'outils entière."""

from __future__ import annotations

import pytest

from empire_harnais.patron import contrats
from empire_harnais.patron.reglages import defauts

from .garde import termes_trouves


def test_contrats_coherents_avec_les_defauts():
    assert contrats.incoherences({}) == []


def test_douze_etapes_cinq_mouvements_dix_portes():
    c = contrats.charger()
    assert [e["numero"] for e in c["etapes"]] == list(range(1, 13))
    assert [m["nom"] for m in c["mouvements"]] == [
        "Comprendre",
        "Décider",
        "Organiser",
        "Conduire",
        "Conclure",
    ]
    assert [p["id"] for p in c["portes"]] == [f"P{i}" for i in range(10)]
    assert len(c["activites_continues"]) == 5
    assert list(c["niveaux"]) == ["eclair", "quete", "operation", "campagne"]


def test_chaque_etape_a_son_contrat_entier():
    for e in contrats.charger()["etapes"]:
        for cle in (
            "nom",
            "mouvement",
            "entree",
            "questions",
            "sortie",
            "test_sortie",
            "porte",
        ):
            assert cle in e, (e["numero"], cle)
        assert e["questions"], e["numero"]
        assert e["sortie"]["champs"], e["numero"]


def test_etapes_sans_porte():
    assert [
        e["numero"] for e in contrats.charger()["etapes"] if e["porte"] is None
    ] == [3, 4]


def test_table_des_outils_entiere():
    """Les 66 lignes de la boîte à outils du Codex (codex:649-716), plus le socle vert (P1), chacune avec son seuil."""
    ids = [o["id"] for o in contrats.charger()["outils"]]
    table = defauts()["patron"]["outils_obligatoires_des"]
    assert len(ids) == 67
    assert set(ids) == set(table)


def test_changer_un_seuil_garde_les_autres():
    reglages = {"patron": {"outils_obligatoires_des": {"classement": "quete"}}}
    assert contrats.incoherences(reglages) == []


def test_un_seuil_sans_outil_est_une_incoherence():
    reglages = {"patron": {"outils_obligatoires_des": {"boule_de_cristal": "eclair"}}}
    assert contrats.incoherences(reglages) == ["seuil sans outil : boule_de_cristal"]


def test_un_seuil_inconnu_est_une_incoherence():
    table = dict(defauts()["patron"]["outils_obligatoires_des"], premortem="parfois")
    manques = contrats.incoherences({"patron": {"outils_obligatoires_des": table}})
    assert "outil premortem : seuil inconnu parfois" in manques


def test_barreau_minimal_tenu_par_chaque_porte():
    """EX-325 : P1 à P9 au moins au crochet ; relever le minimum fait apparaître les portes trop faibles."""
    manques = contrats.incoherences({"patron": {"barreau_minimal": "second_avis"}})
    faibles = {m.split(" :")[0] for m in manques}
    assert faibles == {"P1", "P2", "P3", "P5", "P6", "P9"}


def test_niveaux_identiques_entre_contrats_et_reglages():
    reglages = {"patron": {"niveaux": {"quete": {"portes": ["P1", "P6"]}}}}
    assert (
        "niveau quete : portes diffère entre contrats et réglages"
        in contrats.incoherences(reglages)
    )


@pytest.mark.parametrize(
    "niveau,attendu",
    [
        ("eclair", ["P6"]),
        ("quete", ["P1", "P6", "P7", "P8"]),
        ("operation", [f"P{i}" for i in range(10)]),
        ("campagne", [f"P{i}" for i in range(10)]),
    ],
)
def test_portes_exigees_par_niveau(niveau, attendu):
    assert contrats.portes_exigees(niveau, {}) == attendu


def test_etapes_jouees_par_niveau():
    assert contrats.etapes_jouees("eclair", {}) == [9, 10, 12]
    assert contrats.etapes_jouees("quete", {}) == [1, 2, 3, 4, 5, 9, 10, 11, 12]
    assert contrats.etapes_jouees("operation", {}) == list(range(1, 13))


def test_gardiens_en_campagne():
    assert contrats.gardiens("P1", "quete", {}) == ["orchestrateur"]
    assert contrats.gardiens("P1", "campagne", {}) == ["monarque"]
    assert contrats.gardiens("P4", "campagne", {}) == ["controleur"]


def test_reglage_niveau_change_les_portes_exigees():
    reglages = {"patron": {"niveaux": {"quete": {"portes": ["P1", "P6"]}}}}
    assert contrats.portes_exigees("quete", reglages) == ["P1", "P6"]


def test_contrats_sans_mot_de_domaine():
    texte = (contrats.ICI / "contrats.yaml").read_text(encoding="utf-8")
    assert termes_trouves(texte) == []


def test_gardiens_lus_dans_les_reglages():
    assert contrats.gardiens("P2", "operation", {}) == ["orchestrateur", "monarque_si_cout"]
    assert contrats.gardiens("P5", "operation", {}) == ["general_pilote", "orchestrateur_verifie_liste"]
    assert contrats.gardiens("P3", "campagne", {}) == ["monarque"]
    reglages = {"patron": {"gardiens": {"P9": ["monarque"]}}}
    assert contrats.gardiens("P9", "operation", reglages) == ["monarque"]


def test_gardiens_differents_sont_une_incoherence():
    reglages = {"patron": {"gardiens": {"P7": ["orchestrateur"]}}}
    assert contrats.incoherences(reglages) == ["P7 : gardiens différents entre contrats et réglages"]


def test_compte_d_etapes_different_est_une_incoherence():
    assert contrats.incoherences({"patron": {"etapes": 11}}) == [
        "patron.etapes : 11 au réglage, 12 dans les contrats"]

"""V25-8 : le canal silencieux et les briefings qui cèdent au point de situation (spec du paquet
V2-5, [source privée])."""

from __future__ import annotations

from datetime import timedelta

import pytest

from .montage_k import T0, Horloge, crise, declarer, reglages_pour

ROUTINES = [
    {"profil": "poste", "routine": "tri-du-matin"},
    {"profil": "eclaireur", "routine": "veille-horaire"},
]


@pytest.fixture
def horloge():
    return Horloge()


def en_mode(tmp_path, horloge, mode, **surcharges):
    r = reglages_pour(tmp_path, **surcharges)
    declencheur = {
        "vigilance": "signal_faible",
        "alerte": "visible_exterieur",
        "crise": "enjeux_depassent",
        "crise_majeure": "plusieurs_domaines",
    }[mode]
    declarer(r, horloge, mode, declencheurs=[declencheur])
    return r


@pytest.fixture
def en_crise(tmp_path, horloge):
    return en_mode(tmp_path, horloge, "crise")


def alerte(niveau, crise_=False, previens=None):
    return {"niveau": niveau, "crise": crise_, "previens": previens}


def router(reglages, a, **k):
    return crise("silence").router(a, reglages, **k)


def ouvrir_previens(reglages, horloge, identifiant="p1"):
    crise("attente").poser(
        "d1", decision="notifier", reversibilite="irreversible", delai_dommage="4h",
        demi_vie="1h", heure_limite=T0 + timedelta(hours=6), auteur="orchestrateur",
        reglages=reglages, horloge=horloge,
    )  # fmt: skip
    crise("previens").poser(
        identifiant, condition="la preuve tombe", decision="d1",
        auteur="orchestrateur", reglages=reglages, horloge=horloge,
    )  # fmt: skip


def test_v25_8_niveaux():
    assert tuple(crise("silence").NIVEAUX) == ("N1", "N2", "N3", "N4", "N5")


def test_v25_8_actif_des_la_crise(tmp_path, horloge):
    s = crise("silence")
    assert s.actif(reglages_pour(tmp_path)) is False
    r = en_mode(tmp_path, horloge, "alerte")
    assert s.actif(r) is False
    declarer(r, horloge.avancer(hours=1), "crise", declencheurs=["enjeux_depassent"])
    assert s.actif(r) is True


@pytest.mark.parametrize("niveau", ["N1", "N2", "N3", "N4", "N5"])
def test_v25_8_hors_silence_ordinaire(tmp_path, horloge, niveau):
    r = en_mode(tmp_path, horloge, "alerte")
    assert router(r, alerte(niveau, True)) == "ordinaire"
    assert router(r, alerte(niveau, False)) == "ordinaire"


def test_v25_8_un_previens_ouvert_reveille(en_crise, horloge):
    ouvrir_previens(en_crise, horloge)
    assert router(en_crise, alerte("N3", True, "p1")) == "immediat"
    assert router(en_crise, alerte("N4", False, "p1")) == "immediat"


def test_v25_8_un_previens_clos_ne_reveille_plus(en_crise, horloge):
    ouvrir_previens(en_crise, horloge)
    crise("previens").clore("p1", auteur="orchestrateur", raison="sans objet",
                            reglages=en_crise, horloge=horloge)  # fmt: skip
    assert router(en_crise, alerte("N2", True, "p1")) == "point_situation"
    assert router(en_crise, alerte("N2", True, "inconnu")) == "point_situation"


@pytest.mark.parametrize(
    ("niveau", "de_la_crise", "route"),
    [
        ("N1", False, "immediat"),
        ("N1", True, "immediat"),
        ("N2", True, "point_situation"),
        ("N3", True, "point_situation"),
        ("N4", True, "point_situation"),
        ("N2", False, "coupe"),
        ("N3", False, "coupe"),
        ("N4", False, "coupe"),
        ("N5", False, "coupe"),
    ],
)
def test_v25_8_en_crise_tout_attend_le_point(en_crise, niveau, de_la_crise, route):
    assert router(en_crise, alerte(niveau, de_la_crise)) == route


def test_v25_8_niveau_inconnu(en_crise):
    with pytest.raises(crise("modes").ActeRefuse):
        router(en_crise, alerte("N9", True))


def test_v25_8_les_briefings_cedent(tmp_path, horloge):
    s = crise("silence")
    r = en_mode(tmp_path, horloge, "alerte")
    assert s.briefing_cede(r) is False
    declarer(r, horloge.avancer(hours=1), "crise", declencheurs=["enjeux_depassent"])
    assert s.briefing_cede(r) is True


def test_v25_8_routines_suspendues_en_crise(tmp_path, horloge):
    r = en_mode(tmp_path, horloge, "crise", crise__silence__routines=ROUTINES)
    assert crise("silence").routines(r) == [
        {"profil": "poste", "routine": "tri-du-matin", "geste": "pause"},
        {"profil": "eclaireur", "routine": "veille-horaire", "geste": "pause"},
    ]


def test_v25_8_routines_reprises_hors_silence(tmp_path, horloge):
    r = en_mode(tmp_path, horloge, "alerte", crise__silence__routines=ROUTINES)
    assert [x["geste"] for x in crise("silence").routines(r)] == ["resume", "resume"]


def test_v25_8_aucune_routine_par_defaut(en_crise):
    assert crise("silence").routines(en_crise) == []


def test_v25_8_l_exercice_ne_suspend_rien(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__silence__routines=ROUTINES)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"], exercice=True)
    s = crise("silence")
    assert s.routines(r, exercice=True) == []
    assert s.actif(r, exercice=True) is True
    assert s.actif(r) is False
    assert router(r, alerte("N2", False), exercice=True) == "coupe"
    assert router(r, alerte("N2", False)) == "ordinaire"

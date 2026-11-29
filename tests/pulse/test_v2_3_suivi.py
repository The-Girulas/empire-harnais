"""V2-3, V23-12 et V23-13 : le score de Brier par général, les retours mesurés par type.

Spécification : `[source privée]` du dépôt de la campagne. Pulse part de
l'existant (P97) : `decision.suivi.noter_previsions` et `marechale.approbation.taux_approbation`
font foi, et les tests les comparent.
"""

from __future__ import annotations

import importlib
from datetime import UTC, datetime, timedelta

import pytest

from empire_harnais.decision.suivi import noter_previsions
from empire_harnais.marechale.approbation import taux_approbation


def suivi():
    return importlib.import_module("empire_harnais.pulse.suivi")


REGLAGES = {
    "decision": {"scoring": "brier"},
    "long_cours": {"retours_conversion_notification": 0.8},
    "pulse": {"retours": {"minimum": 5, "hausse_semaines": 3}},
}
MAINTENANT = datetime(2026, 11, 21, tzinfo=UTC)

PREVISIONS = [
    {"profil": "juriste", "probabilite": 0.8, "arrivee": True},
    {"profil": "juriste", "probabilite": 0.3, "arrivee": False},
    {"profil": "juriste", "probabilite": 0.6, "arrivee": None},
    {"profil": "verif", "probabilite": 0.5, "arrivee": None},
]


def avec(base: dict, **pulse_retours) -> dict:
    return {
        **base,
        "pulse": {"retours": {**base["pulse"]["retours"], **pulse_retours}},
    }


def retour(type_: str, issue: str, reponse: str, heures: int, allers: int) -> dict:
    fin = datetime.fromisoformat(reponse)
    return {
        "type": type_,
        "issue": issue,
        "demande": (fin - timedelta(hours=heures)).isoformat(),
        "reponse": fin.isoformat(),
        "allers_retours": allers,
    }


# Semaines avant MAINTENANT : k=0 [11-14, 11-21), k=1 [11-07, 11-14), k=2 [10-31, 11-07),
# k=3 [10-24, 10-31). Moyennes des allers-retours : 3, 2, 1, puis 5.
RETOURS = [
    retour("fiche", "approuve", "2026-10-25T10:00:00+00:00", 1, 5),
    retour("fiche", "approuve", "2026-11-01T10:00:00+00:00", 2, 1),
    retour("fiche", "corrige", "2026-11-08T10:00:00+00:00", 3, 2),
    retour("fiche", "approuve", "2026-11-15T10:00:00+00:00", 4, 3),
    retour("fiche", "approuve", "2026-11-16T10:00:00+00:00", 5, 3),
    retour("note", "refuse", "2026-11-16T12:00:00+00:00", 1, 1),
]


# ------------------------------------------------------------------ V23-12


def test_v23_12_brier_par_general() -> None:
    notes = suivi().brier_par_general(PREVISIONS, REGLAGES)
    assert set(notes) == {"juriste", "verif"}
    attendu = noter_previsions(PREVISIONS[:2], REGLAGES)
    j = notes["juriste"]
    assert j["score"] == pytest.approx(attendu["score"])
    assert j["score"] == pytest.approx((0.2**2 + 0.3**2) / 2)
    assert j["verdict"] == attendu["verdict"] == "notées"
    assert (j["notees"], j["en_attente"]) == (2, 1)
    v = notes["verif"]
    assert (v["score"], v["verdict"], v["notees"], v["en_attente"]) == (
        None,
        "en_attente",
        0,
        1,
    )


def test_v23_12_methode_refusee() -> None:
    reglages = {**REGLAGES, "decision": {"scoring": "log"}}
    j = suivi().brier_par_general(PREVISIONS, reglages)["juriste"]
    assert (j["score"], j["verdict"]) == (None, "refusées")


@pytest.mark.parametrize(
    "fautive",
    [
        {"profil": "juriste", "probabilite": 1.5, "arrivee": True},
        {"probabilite": 0.5, "arrivee": True},
    ],
)
def test_v23_12_prevision_mal_formee(fautive: dict) -> None:
    with pytest.raises(ValueError, match=r"\b2\b"):
        suivi().brier_par_general([PREVISIONS[0], fautive], REGLAGES)


# ------------------------------------------------------------------ V23-13


def test_v23_13_mesures_par_type() -> None:
    mesures = suivi().mesurer_retours(RETOURS, REGLAGES, maintenant=MAINTENANT)
    assert set(mesures) == {"fiche", "note"}
    f = mesures["fiche"]
    assert f["nombre"] == 5
    assert f["taux_approbation"] == pytest.approx(0.8)
    assert f["taux_correction"] == pytest.approx(0.2)
    assert f["delai_median_s"] == pytest.approx(3 * 3600)
    assert f["allers_retours_moyen"] == pytest.approx(2.8)
    n = mesures["note"]
    assert (n["nombre"], n["taux_approbation"], n["taux_correction"]) == (1, 0.0, 0.0)


def test_v23_13_taux_de_la_marechale() -> None:
    mesures = suivi().mesurer_retours(RETOURS, REGLAGES, maintenant=MAINTENANT)
    attendu = taux_approbation(
        {"type": r["type"], "approuve": r["issue"] == "approuve"} for r in RETOURS
    )
    for type_, x in attendu.items():
        assert mesures[type_]["taux_approbation"] == pytest.approx(x["taux"])


@pytest.mark.parametrize(("minimum", "attendu"), [(5, True), (6, False)])
def test_v23_13_minimum_deux_valeurs(minimum: int, attendu: bool) -> None:
    mesures = suivi().mesurer_retours(
        RETOURS, avec(REGLAGES, minimum=minimum), maintenant=MAINTENANT
    )
    assert mesures["fiche"]["vers_notification"] is attendu
    assert mesures["note"]["vers_notification"] is False


def test_v23_13_seuil_nul_jamais() -> None:
    reglages = {
        **avec(REGLAGES, minimum=1),
        "long_cours": {"retours_conversion_notification": None},
    }
    mesures = suivi().mesurer_retours(RETOURS, reglages, maintenant=MAINTENANT)
    assert mesures["fiche"]["vers_notification"] is False
    reglages["long_cours"]["retours_conversion_notification"] = 0.9
    mesures = suivi().mesurer_retours(RETOURS, reglages, maintenant=MAINTENANT)
    assert mesures["fiche"]["vers_notification"] is False


@pytest.mark.parametrize(("semaines", "attendu"), [(3, True), (4, False), (2, True)])
def test_v23_13_hausse_semaines(semaines: int, attendu: bool) -> None:
    mesures = suivi().mesurer_retours(
        RETOURS, avec(REGLAGES, hausse_semaines=semaines), maintenant=MAINTENANT
    )
    assert mesures["fiche"]["hausse_durable"] is attendu


def test_v23_13_semaine_vide_pas_de_hausse() -> None:
    sans_k1 = [r for r in RETOURS if not r["reponse"].startswith("2026-11-08")]
    mesures = suivi().mesurer_retours(sans_k1, REGLAGES, maintenant=MAINTENANT)
    assert mesures["fiche"]["hausse_durable"] is False
    assert mesures["note"]["hausse_durable"] is False


@pytest.mark.parametrize(
    "fautif",
    [
        {**RETOURS[0], "issue": "peut-etre"},
        {**RETOURS[0], "allers_retours": 0},
        {**RETOURS[0], "reponse": "2026-11-16T10:00:00"},
    ],
)
def test_v23_13_retour_mal_forme(fautif: dict) -> None:
    with pytest.raises(ValueError, match=r"\b3\b"):
        suivi().mesurer_retours(
            [RETOURS[1], RETOURS[2], fautif], REGLAGES, maintenant=MAINTENANT
        )

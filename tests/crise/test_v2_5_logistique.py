"""V25-5 : la logistique du chef, sommeil, repas, relèves, et la proposition de relève ou de
report au-delà du seuil de fatigue (spec du paquet V2-5,
[source privée])."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    lignes_flux,
    reglages_pour,
    releve,
)

HEURE = 3600


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def reglages(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    return r


def noter(reglages, quoi, a, qui="principal", **k):
    return crise("logistique").noter(
        quoi, qui=qui, reglages=reglages, horloge=Horloge(T0 + a), **k
    )


def bilan(reglages, a, qui="principal", **k):
    return crise("logistique").bilan(qui, reglages, T0 + a, **k)


def h(heures=0, minutes=0):
    return timedelta(hours=heures, minutes=minutes)


def test_v25_5_quoi():
    assert tuple(crise("logistique").QUOI) == (
        "sommeil_debut",
        "sommeil_fin",
        "repas",
        "releve",
    )


def test_v25_5_noter(reglages):
    entree = noter(reglages, "repas", h(2))
    assert entree["ts"] == "2027-03-01T11:00:00Z"
    lignes = (dossier_crise(reglages) / "logistique.jsonl").read_text(encoding="utf-8")
    assert [json.loads(x) for x in lignes.splitlines()] == [entree]
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.logistique" and ev["statut"] == "repas"
    assert ev["profil"] == "principal" and ev["source"] == "crise"


@pytest.mark.parametrize(
    ("quoi", "qui"), [("sieste", "principal"), ("repas", "deux mots")]
)
def test_v25_5_noter_refuse(tmp_path, reglages, quoi, qui):
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse):
        noter(reglages, quoi, h(1), qui=qui)
    assert releve(tmp_path) == avant


def test_v25_5_noter_hors_crise(tmp_path):
    r = reglages_pour(tmp_path)
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse):
        noter(r, "repas", h(1))
    assert releve(tmp_path) == avant


def test_v25_5_hors_crise_rien(tmp_path):
    r = reglages_pour(tmp_path)
    assert bilan(r, h(30)) == {
        "eveil": 0,
        "depuis_repas": 0,
        "endormi": False,
        "propositions": [],
        "a_reporter": [],
    }


def test_v25_5_sous_le_seuil_de_fatigue(reglages):
    b = bilan(reglages, h(16, 59))
    assert b["eveil"] == 16 * HEURE + 59 * 60
    assert b["depuis_repas"] == 16 * HEURE + 59 * 60
    assert b["endormi"] is False
    assert b["propositions"] == ["repas"]
    assert b["a_reporter"] == []


def test_v25_5_au_seuil_de_fatigue(reglages):
    b = bilan(reglages, h(17))
    assert b["propositions"] == ["releve", "report_sans_retour", "repas"]


def test_v25_5_le_repas_remet_a_zero(reglages):
    noter(reglages, "repas", h(16))
    b = bilan(reglages, h(17))
    assert b["depuis_repas"] == HEURE
    assert b["propositions"] == ["releve", "report_sans_retour"]


def test_v25_5_le_sommeil_remet_l_eveil(reglages):
    noter(reglages, "sommeil_debut", h(10))
    noter(reglages, "sommeil_fin", h(12))
    b = bilan(reglages, h(17))
    assert b["eveil"] == 5 * HEURE
    assert b["propositions"] == ["repas"]


def test_v25_5_endormi(reglages):
    noter(reglages, "sommeil_debut", h(10))
    b = bilan(reglages, h(17))
    assert b["endormi"] is True
    assert b["eveil"] == 0
    assert b["propositions"] == []


def test_v25_5_chacun_son_bilan(reglages):
    noter(reglages, "sommeil_fin", h(16), qui="orchestrateur")
    assert "releve" in bilan(reglages, h(17))["propositions"]
    assert "releve" not in bilan(reglages, h(17), qui="orchestrateur")["propositions"]


def _poser(reglages, identifiant, reversibilite):
    crise("attente").poser(
        identifiant, decision="une décision", reversibilite=reversibilite,
        delai_dommage="48h", demi_vie="12h", heure_limite=T0 + h(48),
        auteur="orchestrateur", reglages=reglages, horloge=Horloge(),
    )  # fmt: skip


def test_v25_5_a_reporter_les_decisions_sans_retour(reglages):
    _poser(reglages, "d1", "irreversible")
    _poser(reglages, "d2", "reversible")
    _poser(reglages, "d3", "irreversible")
    assert bilan(reglages, h(16))["a_reporter"] == []
    assert bilan(reglages, h(17))["a_reporter"] == ["d1", "d3"]


def test_v25_5_le_depart_est_la_crise_en_cours(reglages):
    r = crise("registre")
    r.redescendre("veille", auteur="orchestrateur", raison="fin", reglages=reglages,
                  horloge=Horloge(T0 + h(1)),
                  criteres_sortie=dict.fromkeys(CRITERES_SORTIE, True))  # fmt: skip
    assert bilan(reglages, h(20))["propositions"] == []
    declarer(reglages, Horloge(T0 + h(10)), "alerte")
    assert "releve" not in bilan(reglages, h(26, 59))["propositions"]
    assert "releve" in bilan(reglages, h(27))["propositions"]


def test_v25_5_exercice_a_part(reglages):
    declarer(reglages, Horloge(), "alerte", exercice=True)
    noter(reglages, "repas", h(16), exercice=True)
    assert (dossier_crise(reglages) / "logistique-exercice.jsonl").is_file()
    assert bilan(reglages, h(17))["depuis_repas"] == 17 * HEURE
    assert bilan(reglages, h(17), exercice=True)["depuis_repas"] == HEURE

"""V25-4 : les suites et l'horizon, tenus à part par une fonction d'anticipation désignée (spec
du paquet V2-5, [source privée])."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from .montage_k import (
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    lignes_flux,
    reglages_pour,
    releve,
)


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def reglages(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    crise("periodes").ouvrir(tempo="debut", duree="2h", reglages=r, horloge=horloge)
    return r


def refuse(fonction, *a, **k):
    with pytest.raises(crise("modes").ActeRefuse) as e:
        fonction(*a, **k)
    assert e.value.raisons
    return e.value.raisons


def designer(reglages, horloge, qui="eclaireur", auteur="orchestrateur"):
    return crise("horizon").designer(
        qui, auteur=auteur, reglages=reglages, horloge=horloge
    )


def deux_suites():
    return [
        {
            "issue": "la fuite est confirmée",
            "operation": "notifier l'autorité, informer les personnes",
            "declencheur": "preuve_exposition",
            "heure_limite": T0 + timedelta(hours=48),
        },
        {
            "issue": "fausse alerte",
            "operation": "clore et consigner",
            "declencheur": "aucune_donnee_exposee",
            "heure_limite": T0 + timedelta(hours=24),
        },
    ]


def poser(reglages, horloge, numero=1, suites=None, auteur="eclaireur"):
    return crise("horizon").poser_suites(
        numero,
        deux_suites() if suites is None else suites,
        auteur=auteur,
        reglages=reglages,
        horloge=horloge,
    )


# ------------------------------------------------------------------ la désignation


def test_v25_4_designer(reglages, horloge):
    entree = designer(reglages, horloge.avancer(minutes=15))
    assert entree["acte"] == "anticipation" and entree["qui"] == "eclaireur"
    assert entree["ts"] == "2027-03-01T09:15:00Z"
    lignes = (dossier_crise(reglages) / "horizon.jsonl").read_text(encoding="utf-8")
    assert [json.loads(x) for x in lignes.splitlines()] == [entree]
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.horizon" and ev["statut"] == "anticipation"
    assert crise("horizon").lire(reglages)["anticipation"] == "eclaireur"


def test_v25_4_rien_avant_la_designation(reglages):
    assert crise("horizon").lire(reglages) == {"anticipation": None, "suites": {}}


@pytest.mark.parametrize("qui", ["orchestrateur", "deux mots", ""])
def test_v25_4_designation_refusee(tmp_path, reglages, horloge, qui):
    avant = releve(tmp_path)
    refuse(designer, reglages, horloge, qui)
    assert releve(tmp_path) == avant


def test_v25_4_designation_sous_le_seuil(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    avant = releve(tmp_path)
    refuse(designer, r, horloge)
    assert releve(tmp_path) == avant


# ------------------------------------------------------------------ les suites


def test_v25_4_poser_les_suites(reglages, horloge):
    designer(reglages, horloge)
    periodes = (dossier_crise(reglages) / "periodes.jsonl").read_bytes()
    entree = poser(reglages, horloge.avancer(minutes=30))
    assert entree["acte"] == "suites" and entree["numero"] == 1
    assert entree["auteur"] == "eclaireur"
    assert [s["issue"] for s in entree["suites"]] == [
        "la fuite est confirmée",
        "fausse alerte",
    ]
    assert entree["suites"][0]["heure_limite"] == "2027-03-03T09:00:00Z"
    assert entree["suites"][1]["operation"] == "clore et consigner"
    assert entree["suites"][1]["declencheur"] == "aucune_donnee_exposee"
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.horizon" and ev["statut"] == "suites"
    assert ev["etape"] == 1 and ev["profil"] == "eclaireur"
    assert (dossier_crise(reglages) / "periodes.jsonl").read_bytes() == periodes
    vue = crise("horizon").lire(reglages)
    assert list(vue["suites"]) == [1]
    assert vue["suites"][1] == entree["suites"]


def test_v25_4_la_derniere_pose_fait_foi(reglages, horloge):
    designer(reglages, horloge)
    poser(reglages, horloge)
    autres = deux_suites()
    autres[1]["operation"] = "clore, consigner et prévenir le client"
    poser(reglages, horloge.avancer(minutes=10), suites=autres)
    vue = crise("horizon").lire(reglages)
    assert vue["suites"][1][1]["operation"] == "clore, consigner et prévenir le client"


def _sans(cle):
    suites = deux_suites()
    del suites[0][cle]
    return suites


def _vide(cle):
    suites = deux_suites()
    suites[0][cle] = " "
    return suites


def _doublon():
    suites = deux_suites()
    suites[1]["issue"] = suites[0]["issue"]
    return suites


def _sans_fuseau():
    suites = deux_suites()
    suites[0]["heure_limite"] = datetime(2027, 3, 3, 9, 0)
    return suites


REFUS_SUITES = {
    "une seule issue": dict(suites=deux_suites()[:1]),
    "sans operation": dict(suites=_sans("operation")),
    "issue vide": dict(suites=_vide("issue")),
    "declencheur vide": dict(suites=_vide("declencheur")),
    "sans heure limite": dict(suites=_sans("heure_limite")),
    "heure sans fuseau": dict(suites=_sans_fuseau()),
    "deux fois la meme issue": dict(suites=_doublon()),
    "periode inconnue": dict(numero=9),
    "auteur autre que l'anticipation": dict(auteur="orchestrateur"),
}


@pytest.mark.parametrize("cas", sorted(REFUS_SUITES))
def test_v25_4_suites_refusees_sans_rien_ecrire(tmp_path, reglages, horloge, cas):
    designer(reglages, horloge)
    avant = releve(tmp_path)
    refuse(poser, reglages, horloge, **REFUS_SUITES[cas])
    assert releve(tmp_path) == avant


def test_v25_4_suites_sans_anticipation(tmp_path, reglages, horloge):
    avant = releve(tmp_path)
    refuse(poser, reglages, horloge)
    assert releve(tmp_path) == avant


def test_v25_4_exercice_a_part(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"], exercice=True)
    entree = crise("horizon").designer(
        "eclaireur", auteur="orchestrateur", reglages=r, horloge=horloge, exercice=True
    )
    assert entree["exercice"] is True
    assert (dossier_crise(r) / "horizon-exercice.jsonl").is_file()
    assert crise("horizon").lire(r)["anticipation"] is None
    assert crise("horizon").lire(r, exercice=True)["anticipation"] == "eclaireur"

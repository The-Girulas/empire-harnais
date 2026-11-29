"""V25-6 et V25-7 : la sortie bornée à l'appel du principal, les critères de sortie du scénario,
et le suppléant au registre des modes (spec du paquet V2-5,
[source privée])."""

from __future__ import annotations

import json

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    reglages_pour,
    releve,
)

TOUS = dict.fromkeys(CRITERES_SORTIE, True)
FUITE = {
    "declencheurs": {"alerte": ["donnees_exposees"]},
    "horloges": ["rgpd"],
    "sortie": {"criteres": ["autorite_notifiee"]},
}


@pytest.fixture
def horloge():
    return Horloge()


def refuse(fonction, *a, **k):
    with pytest.raises(crise("modes").ActeRefuse) as e:
        fonction(*a, **k)
    assert e.value.raisons
    return e.value.raisons


def sortir(reglages, horloge, **k):
    valeurs = {"auteur": "orchestrateur", "raison": "fin", "criteres_sortie": TOUS} | k
    return crise("registre").redescendre(
        "veille", reglages=reglages, horloge=horloge.avancer(hours=1), **valeurs
    )


# ------------------------------------------------------------------ V25-6, la porte


def test_v25_6_sans_porte_l_entree_porte_accord_vide(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    entree = sortir(r, horloge)
    assert entree["mode"] == "veille"
    assert entree["accord"] is None


def test_v25_6_sans_porte_un_accord_donne_est_ecrit(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    entree = sortir(r, horloge, accord="principal")
    assert entree["accord"] == "principal"
    lignes = (dossier_crise(r) / "registre-modes.jsonl").read_text(encoding="utf-8")
    assert json.loads(lignes.splitlines()[-1])["accord"] == "principal"


@pytest.mark.parametrize("accord", [None, "orchestrateur"])
def test_v25_6_la_porte_refuse_sans_l_accord_du_principal(tmp_path, horloge, accord):
    r = reglages_pour(tmp_path, crise__sortie__accord_de="principal")
    declarer(r, horloge, "alerte")
    avant = releve(tmp_path)
    raisons = refuse(sortir, r, horloge, accord=accord)
    assert "principal" in " ".join(raisons)
    assert releve(tmp_path) == avant


def test_v25_6_la_porte_s_ouvre_a_l_accord(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__sortie__accord_de="principal")
    declarer(r, horloge, "alerte")
    entree = sortir(r, horloge, accord="principal")
    assert entree["mode"] == "veille" and entree["accord"] == "principal"
    assert crise("registre").etat(r)["mode"] == "veille"


def test_v25_6_une_redescente_qui_ne_sort_pas_n_exige_rien(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__sortie__accord_de="principal")
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    entree = crise("registre").redescendre(
        "alerte", auteur="orchestrateur", raison="stable", reglages=r,
        horloge=horloge.avancer(hours=1),
    )  # fmt: skip
    assert entree["mode"] == "alerte" and entree["accord"] is None


# ------------------------------------------------------------------ V25-6, le scénario


def test_v25_6_criteres_du_scenario(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__scenarios={"fuite": FUITE})
    declarer(r, horloge, "alerte", declencheurs=["donnees_exposees"], scenario="fuite")
    avant = releve(tmp_path)
    raisons = refuse(sortir, r, horloge)
    assert "autorite_notifiee" in " ".join(raisons)
    assert releve(tmp_path) == avant
    entree = sortir(r, horloge, criteres_sortie=TOUS | {"autorite_notifiee": True})
    assert entree["mode"] == "veille"


def test_v25_6_scenario_d_une_declaration_plus_ancienne(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__scenarios={"fuite": FUITE})
    reg = crise("registre")
    declarer(r, horloge, "alerte", declencheurs=["donnees_exposees"], scenario="fuite")
    declarer(r, horloge.avancer(hours=1), "crise", declencheurs=["enjeux_depassent"])
    reg.redescendre("alerte", auteur="orchestrateur", raison="stable", reglages=r,
                    horloge=horloge.avancer(hours=1))  # fmt: skip
    raisons = refuse(sortir, r, horloge)
    assert "autorite_notifiee" in " ".join(raisons)


def test_v25_6_une_crise_sans_scenario_apres_la_sortie(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__scenarios={"fuite": FUITE})
    declarer(r, horloge, "alerte", declencheurs=["donnees_exposees"], scenario="fuite")
    premiere = sortir(r, horloge, criteres_sortie=TOUS | {"autorite_notifiee": True})
    assert premiere["accord"] is None
    declarer(r, horloge.avancer(hours=1), "alerte")
    assert sortir(r, horloge)["mode"] == "veille"


# ------------------------------------------------------------------ V25-7, le suppléant


def test_v25_7_sans_suppleant_par_defaut(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    assert crise("registre").etat(r)["suppleant"] is None
    entree = declarer(r, horloge, "alerte")
    assert entree["suppleant"] is None
    assert crise("registre").etat(r)["suppleant"] is None


def test_v25_7_suppleant_donne(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    entree = declarer(r, horloge, "alerte", suppleant="juriste")
    assert entree["suppleant"] == "juriste"
    lignes = (dossier_crise(r) / "registre-modes.jsonl").read_text(encoding="utf-8")
    assert json.loads(lignes.splitlines()[-1])["suppleant"] == "juriste"
    assert crise("registre").etat(r)["suppleant"] == "juriste"


def test_v25_7_suppleant_designe_au_reglage(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__suppleant__designe="tresorier")
    assert declarer(r, horloge, "vigilance")["suppleant"] == "tresorier"
    entree = declarer(r, horloge.avancer(hours=1), "alerte", suppleant="juriste")
    assert entree["suppleant"] == "juriste"


@pytest.mark.parametrize("suppleant", ["deux mots", "orchestrateur", "principal"])
def test_v25_7_suppleant_refuse(tmp_path, horloge, suppleant):
    r = reglages_pour(tmp_path, crise__sortie__accord_de="principal")
    avant = releve(tmp_path)
    raisons = refuse(declarer, r, horloge, "alerte", suppleant=suppleant)
    assert "suppl" in " ".join(raisons)
    assert releve(tmp_path) == avant


def test_v25_7_suppleant_exige_des_le_rang(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__suppleant__des_rang=2)
    avant = releve(tmp_path)
    raisons = refuse(declarer, r, horloge, "alerte")
    assert "suppl" in " ".join(raisons)
    assert releve(tmp_path) == avant
    assert declarer(r, horloge, "vigilance")["suppleant"] is None
    assert (
        declarer(r, horloge.avancer(hours=1), "alerte", suppleant="juriste")[
            "suppleant"
        ]
        == "juriste"
    )


def test_v25_7_designe_tient_le_rang(tmp_path, horloge):
    r = reglages_pour(
        tmp_path, crise__suppleant__des_rang=2, crise__suppleant__designe="tresorier"
    )
    assert declarer(r, horloge, "alerte")["suppleant"] == "tresorier"


def test_v25_7_la_redescente_garde_le_suppleant(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    reg = crise("registre")
    declarer(
        r, horloge, "crise", declencheurs=["enjeux_depassent"], suppleant="juriste"
    )
    reg.redescendre("alerte", auteur="orchestrateur", raison="stable", reglages=r,
                    horloge=horloge.avancer(hours=1))  # fmt: skip
    assert reg.etat(r)["suppleant"] == "juriste"

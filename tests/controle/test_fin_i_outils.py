"""Paquet I, I-8 à I-10 : la limite d'outils permanents réglable par général, la correspondance
du noyau réglable, le compte par ensemble de Hermes (R75, R39 ; décision 9 du Monarque du 18/11).

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Les réglages passent par un
dictionnaire à `generaux_outils.juger`, jamais par le chargeur : le schéma ne connaît pas
encore les clés neuves. Le relevé est la sortie de `hermes prompt-size --json`, bâtie par
`releve_outils` (C7).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais.controle import generaux_outils
from empire_harnais.controle.generaux_commun import ErreurUsage

from .test_c7_montage import (
    CORRESPONDANCE_DU_MODULE,
    NOYAU,
    ecrire_yaml,
    par_profil_plateforme,
    releve_outils,
)

# Sept ensembles, le noyau entier (clarify et kanban).
SEPT = {"clarify": 1, "kanban": 14, "memory": 1, "skills": 3, "file": 4, "web": 2,
        "delegation": 1}  # fmt: skip
SANS_CLARIFY = {"kanban": 14, "memory": 1, "skills": 3}


def reglages(
    plafond: int = 7,
    generaux: dict | None = None,
    correspondance: dict | None = None,
) -> dict:
    org: dict = {"outils_permanents_max": plafond, "outils_noyau": list(NOYAU)}
    if correspondance is not None:
        org["outils_noyau_correspondance"] = correspondance
    return {
        "organisation": org,
        "generaux": generaux or {},
        "profils": {"orchestrateur": "default", "suffixe_essai": "-essai"},
    }


def juger(regl: dict, releve: Path, correspondance: str | None = None) -> dict:
    return generaux_outils.juger(regl, str(releve), correspondance, None)


# ---------------------------------------------------------------- I-8 : le plafond par général


def test_i_8_le_plafond_commun_et_sa_source(tmp_path):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", SEPT)
    rapport = juger(reglages(), releve)
    poste = par_profil_plateforme(rapport)[("poste", "telegram")]
    assert poste["plafond"] == 7
    assert poste["source_plafond"] == "organisation.outils_permanents_max"
    assert poste["tient"] is True


def test_i_8_deux_valeurs_du_plafond_par_general(tmp_path):
    """R39, `generaux.<profil>.outils_permanents_max` : 5 puis 9 sur sept ensembles."""
    releve = tmp_path / "releve"
    releve_outils(releve, "juriste", "telegram", SEPT)
    releve_outils(releve, "poste", "telegram", SEPT)

    cinq = juger(reglages(generaux={"juriste": {"outils_permanents_max": 5}}), releve)
    neuf = juger(
        reglages(plafond=5, generaux={"juriste": {"outils_permanents_max": 9}}), releve
    )

    j5 = par_profil_plateforme(cinq)[("juriste", "telegram")]
    assert j5["plafond"] == 5
    assert j5["source_plafond"] == "generaux.juriste.outils_permanents_max"
    assert j5["tient"] is False
    assert "plafond : 7 ensembles, au-delà de 5" in j5["motifs"]
    # La Poste garde le plafond commun (7) : elle tient.
    assert par_profil_plateforme(cinq)[("poste", "telegram")]["tient"] is True

    j9 = par_profil_plateforme(neuf)[("juriste", "telegram")]
    assert j9["plafond"] == 9 and j9["tient"] is True
    # Le plafond commun vaut 5 : la Poste, sans le sien, ne tient plus.
    p5 = par_profil_plateforme(neuf)[("poste", "telegram")]
    assert p5["plafond"] == 5
    assert p5["source_plafond"] == "organisation.outils_permanents_max"
    assert p5["tient"] is False


def test_i_8_le_plafond_nul_prend_le_commun(tmp_path):
    releve = tmp_path / "releve"
    releve_outils(releve, "juriste", "telegram", SEPT)
    rapport = juger(
        reglages(generaux={"juriste": {"outils_permanents_max": None}}), releve
    )
    juriste = par_profil_plateforme(rapport)[("juriste", "telegram")]
    assert juriste["plafond"] == 7
    assert juriste["source_plafond"] == "organisation.outils_permanents_max"


def test_i_8_le_profil_d_essai_prend_le_plafond_de_son_general(tmp_path):
    releve = tmp_path / "releve"
    releve_outils(releve, "juriste-essai", "telegram", SEPT)
    rapport = juger(
        reglages(generaux={"juriste": {"outils_permanents_max": 5}}), releve
    )
    essai = par_profil_plateforme(rapport)[("juriste-essai", "telegram")]
    assert essai["plafond"] == 5
    assert essai["source_plafond"] == "generaux.juriste.outils_permanents_max"
    assert essai["tient"] is False


@pytest.mark.parametrize("valeur", [0, -1, True, "5", 2.5])
def test_i_8_un_plafond_mal_forme_est_une_erreur_d_usage(tmp_path, valeur):
    releve = tmp_path / "releve"
    releve_outils(releve, "juriste", "telegram", SEPT)
    with pytest.raises(ErreurUsage) as e:
        juger(reglages(generaux={"juriste": {"outils_permanents_max": valeur}}), releve)
    assert "generaux.juriste.outils_permanents_max" in str(e.value)


# ---------------------------------------------------------------- I-9 : la correspondance réglable


def test_i_9_sans_la_cle_la_correspondance_du_module(tmp_path):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", SEPT)
    assert juger(reglages(), releve)["correspondance"] == CORRESPONDANCE_DU_MODULE


def test_i_9_deux_valeurs_de_la_correspondance(tmp_path):
    """R39, `organisation.outils_noyau_correspondance` : `demander` par clarify, puis par kanban,
    sur un relevé sans clarify."""
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", SANS_CLARIFY)
    base = {"bloquer": ["kanban"], "escalader": ["kanban"], "alerter": ["kanban"]}

    par_clarify = juger(
        reglages(correspondance={"demander": ["clarify"], **base}), releve
    )
    par_kanban = juger(
        reglages(correspondance={"demander": ["kanban"], **base}), releve
    )

    a = par_profil_plateforme(par_clarify)[("poste", "telegram")]
    assert a["noyau_absents"] == ["demander"] and a["tient"] is False
    assert par_clarify["correspondance"]["demander"] == ["clarify"]
    b = par_profil_plateforme(par_kanban)[("poste", "telegram")]
    assert b["noyau_absents"] == [] and b["tient"] is True
    assert par_kanban["correspondance"] == {"demander": ["kanban"], **base}


def test_i_9_le_fichier_l_emporte_sur_la_cle(tmp_path):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", SANS_CLARIFY)
    fichier = ecrire_yaml(
        tmp_path / "corr.yaml",
        {"demander": ["clarify"], "bloquer": ["kanban"], "escalader": ["kanban"],
         "alerter": ["kanban"]},
    )  # fmt: skip
    cle = {"demander": ["kanban"], "bloquer": ["kanban"], "escalader": ["kanban"],
           "alerter": ["kanban"]}  # fmt: skip
    rapport = juger(reglages(correspondance=cle), releve, str(fichier))
    assert rapport["correspondance"]["demander"] == ["clarify"]
    assert par_profil_plateforme(rapport)[("poste", "telegram")]["tient"] is False


@pytest.mark.parametrize(
    "valeur",
    [["clarify"], {"demander": "clarify"}, {"demander": [1, 2]}, "demander"],
    ids=["liste", "texte-au-lieu-d-une-liste", "liste-de-nombres", "texte"],
)
def test_i_9_une_correspondance_mal_formee(tmp_path, valeur):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", SEPT)
    with pytest.raises(ErreurUsage) as e:
        juger(reglages(correspondance=valeur), releve)
    assert "organisation.outils_noyau_correspondance" in str(e.value)


# ---------------------------------------------------------------- I-10 : le compte par ensemble


def test_i_10_un_ensemble_de_trente_outils_compte_pour_un(tmp_path):
    releve = tmp_path / "releve"
    ensembles = {"clarify": 1, "kanban": 30, "file": 30}
    releve_outils(releve, "forge", "telegram", ensembles)
    rapport = juger(reglages(plafond=3), releve)
    forge = par_profil_plateforme(rapport)[("forge", "telegram")]
    assert forge["nombre_ensembles"] == 3
    assert forge["nombre_outils"] == 61
    assert forge["tient"] is True


def test_i_10_les_skills_chargees_a_la_demande_ne_comptent_pas(tmp_path):
    releve = tmp_path / "releve"
    chemin = releve_outils(releve, "juriste", "telegram", {"clarify": 1, "kanban": 14})
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    donnees["skills_breakdown"] = [
        {"name": f"skill-{i}", "skill_md_bytes": 100} for i in range(40)
    ]
    chemin.write_text(json.dumps(donnees), encoding="utf-8")
    rapport = juger(reglages(plafond=2), releve)
    juriste = par_profil_plateforme(rapport)[("juriste", "telegram")]
    assert juriste["nombre_ensembles"] == 2
    assert juriste["tient"] is True

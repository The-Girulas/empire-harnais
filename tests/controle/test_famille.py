"""A3-10 · La famille du Contrôleur.

Interface : `famille(modele) -> str` ; `verifier_familles(reglages) -> dict` rend
`{"controleur": <famille ou "non choisi">, "juge_goal": <famille ou "non choisi">}` et lève
`ValueError` qui nomme la clé refusée (`modeles.controleur`, `modeles.juge_goal`).
"""

from __future__ import annotations

import copy

import pytest

from .aides import CONTROLEUR, EXECUTANTS, avec


def _modeles(reglages: dict, **valeurs) -> dict:
    r = reglages
    for cle, valeur in valeurs.items():
        r = avec(r, f"modeles.{cle}", valeur)
    return r


def test_a3_10_la_famille_est_le_prefixe_avant_la_premiere_barre(controle):
    """A3-10 : la famille d'un modèle est le préfixe de son identifiant avant la première
    barre oblique."""
    assert controle.famille("xiaomi/mimo-v2.6-pro") == "xiaomi"
    assert controle.famille("meta/muse-ember") == "meta"
    assert controle.famille("z-ai/glm-5/preview") == "z-ai"


def test_a3_10_controleur_de_la_famille_des_executants_refuse_nomme(controle, reglages):
    """A3-10 (la spécification) : `modeles.controleur` de la même famille que `modeles.executants` :
    refusé, nommé."""
    r = _modeles(reglages, executants=EXECUTANTS, controleur="xiaomi/autre")
    with pytest.raises(ValueError, match="modeles.controleur"):
        controle.verifier_familles(r)


def test_a3_10_controleur_d_une_autre_famille_accepte(controle, reglages):
    """A3-10 : un Contrôleur d'une autre famille est accepté."""
    r = _modeles(reglages, executants=EXECUTANTS, controleur=CONTROLEUR)
    assert controle.verifier_familles(r)["controleur"] == "meta"


def test_a3_10_controleur_nul_rendu_non_choisi(controle, reglages):
    """A3-10 : `modeles.controleur` nul, sa valeur de l'exemple : rendu « non choisi », sans
    refus et sans valeur inventée."""
    assert reglages["modeles"]["controleur"] is None
    assert controle.verifier_familles(reglages)["controleur"] == "non choisi"


def test_a3_10_juge_goal_a_controleur_prend_sa_famille(controle, reglages):
    """A3-10 : `modeles.juge_goal` à `controleur` prend la famille de `modeles.controleur`."""
    r = _modeles(
        reglages, executants=EXECUTANTS, controleur=CONTROLEUR, juge_goal="controleur"
    )
    assert controle.verifier_familles(r)["juge_goal"] == "meta"


def test_a3_10_juge_goal_autre_identifiant_juge_par_sa_famille(controle, reglages):
    """A3-10 : un autre identifiant est jugé par sa propre famille ; de la famille des
    exécutants : refusé."""
    r = _modeles(
        reglages, executants=EXECUTANTS, controleur=CONTROLEUR, juge_goal="z-ai/glm-5"
    )
    assert controle.verifier_familles(r)["juge_goal"] == "z-ai"
    r = _modeles(
        reglages, executants=EXECUTANTS, controleur=CONTROLEUR, juge_goal="xiaomi/x"
    )
    with pytest.raises(ValueError, match="modeles.juge_goal"):
        controle.verifier_familles(r)


def test_a3_10_le_module_ne_choisit_ni_n_ecrit_aucun_modele(controle, reglages):
    """A3-10 : le module ne choisit aucun modèle et n'écrit aucune valeur de `modeles.*`."""
    for r in (reglages, _modeles(reglages, controleur=CONTROLEUR)):
        avant = copy.deepcopy(r)
        controle.verifier_familles(r)
        assert r == avant

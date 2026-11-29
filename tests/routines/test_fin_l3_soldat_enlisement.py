"""Essais du soldat de L3 : cas limites que les tests de l'auteur ne couvrent pas."""

from __future__ import annotations

import importlib

import pytest

from empire_harnais.routines.tableau import lire_board

from .test_fin_l3_enlisement import Doublure, bloquer, rater


@pytest.fixture
def enl():
    return importlib.import_module("empire_harnais.routines.enlisement")


def _passer(enl, scene, d, memoire=None):
    b = lire_board(scene.reglages, "default", depuis=None)
    return enl.agir(scene.reglages, [(b, False)], {}, memoire or {}, d)


def test_soldat_une_reconception_echouee_n_est_tentee_qu_une_fois_par_passage(
    enl, scene
):
    """Deux cartes d'un même lieu ne rejouent pas la même clé au même passage."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="p")
    rater(t, "t_a", 2)
    p1 = _passer(enl, scene, Doublure())
    t.carte("t_neuve1", statut="running", assigne="p")
    rater(t, "t_neuve1", 1)
    d = Doublure(echecs={"create": 1})
    p2 = _passer(enl, scene, d, p1.memoire)
    assert d.verbes() == ["create"]
    assert [a["sorte"] for a in p2.alertes] == ["acte_echoue"]


def test_soldat_la_memoire_conserve_les_cles_etrangeres(enl, scene):
    t = scene.tableau()
    t.carte("t_a")
    bloquer(t, "t_a", 1)
    p = _passer(enl, scene, Doublure(), {"autre": 1})
    assert p.memoire["autre"] == 1

"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par l'évaluateur.

Les réglages passent par un dictionnaire ; seule la valeur de la clé change entre deux passages.
"""

from __future__ import annotations

import pytest

from . import test_fin_e_selection as S
from . import test_fin_e_usage as U


def test_r39_evaluateur__usage(tmp_path):
    # Lecteur : src/empire_harnais/evaluateur/usage.py:28 et :420 (`evaluateur.usage.jours_min`,
    # `evaluateur.usage.type_defaut`).
    fenetre = {"debut": U.d(10), "fin": U.d(17), "maintenant": U.MAINTENANT}
    bas = U.reglages(tmp_path, jours_min=7)
    haut = U.reglages(tmp_path, jours_min=8)
    assert U.us().rapport_usage(bas, **fenetre)["semaine_complete"] is True
    assert U.us().rapport_usage(haut, **fenetre)["semaine_complete"] is False
    appels = [U.appel(11, profil="p1", modele="m/a", tokens_entree=1, tokens_sortie=1)]
    a = U.us().usage_reel(appels, U.reglages(tmp_path, type_defaut="alpha", types=[]))
    b = U.us().usage_reel(appels, U.reglages(tmp_path, type_defaut="beta", types=[]))
    assert list(a["par_type"]) == ["alpha"]
    assert list(b["par_type"]) == ["beta"]


def test_r39_evaluateur__index(tmp_path):
    # Lecteur : src/empire_harnais/evaluateur/selection.py:135 (`evaluateur.index.poids_par`).
    rapport = S.rapport_usage()
    par_jetons = S.se().poids(
        rapport, S.reglages(tmp_path, index={"poids_par": "jetons"})
    )
    par_appels = S.se().poids(
        rapport, S.reglages(tmp_path, index={"poids_par": "appels"})
    )
    assert par_jetons == {
        "veille": pytest.approx(1 / 3),
        "juridique": pytest.approx(2 / 3),
    }
    assert par_appels == {
        "veille": pytest.approx(100 / 110),
        "juridique": pytest.approx(10 / 110),
    }


def test_r39_modeles__selection(tmp_path):
    # Lecteur : src/empire_harnais/evaluateur/selection.py:26 (`modeles.selection.origine`).
    index = S.index_de()
    rapport = S.rapport_usage()
    toute = S.se().notes(
        index, rapport, S.reglages(tmp_path, selection={"origine": "toute"})
    )
    us = S.se().notes(index, rapport, S.reglages(tmp_path, selection={"origine": "us"}))
    assert set(toute["veille"]) == set(S.MODELES)
    assert set(us["veille"]) == {"a/fort"}

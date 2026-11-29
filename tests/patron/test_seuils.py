"""Les seuils d'obligation de la boîte à outils, lus contre le contexte d'une sortie."""

from __future__ import annotations

import pytest

from empire_harnais.patron import seuils


def ctx(**kw) -> dict:
    return seuils.contexte(kw)


@pytest.mark.parametrize(
    "seuil,contexte,attendu",
    [
        ("eclair", {"niveau": "eclair"}, True),
        ("quete", {"niveau": "eclair"}, False),
        ("operation", {"niveau": "campagne"}, True),
        ("operation", {"niveau": "quete"}, False),
        ("au_dela_eclair", {"niveau": "quete"}, True),
        ("au_dela_eclair", {"niveau": "eclair"}, False),
        ("D1", {"palier": "D2"}, True),
        ("D2", {"palier": "D1"}, False),
        ("D1", {}, False),
        ("D1", {"palier": "aucun"}, False),
        ("toute_decision", {"palier": "D0"}, True),
        ("toute_decision", {}, False),
        ("toujours", {}, True),
        ("toute_revue", {}, True),
        ("au_besoin", {"niveau": "campagne"}, False),
        ("par_domaine", {"niveau": "campagne"}, False),
        ("operation_si_tranche", {"niveau": "campagne"}, False),
        ("toute_reprise", {"declencheurs": ["reprise"]}, True),
        ("toute_reprise", {}, False),
        ("declencheur", {"declencheurs": ["ecart"]}, True),
        ("chaque_jalon", {"declencheurs": ["jalon"]}, True),
        ("tout_changement_doctrine", {"declencheurs": ["changement_doctrine"]}, True),
        ("par_panne_connue", {"declencheurs": ["panne_connue"]}, True),
        ("livrables_versionnes", {"declencheurs": ["livrable_versionne"]}, True),
        ("recherche", {"regimes": ["recherche"]}, True),
        ("variante_recherche", {"regimes": ["routine"]}, False),
        ("long_cours", {"regimes": ["long_cours"]}, True),
        ("decision_personnelle", {"regimes": ["vie"]}, True),
        ("decision_personnelle_D2", {"regimes": ["vie"], "palier": "D1"}, False),
        ("decision_personnelle_D2", {"regimes": ["vie"], "palier": "D3"}, True),
        ("mode_2", {"mode_crise": 2}, True),
        ("mode_3", {"mode_crise": 2}, False),
        ("tout_incident", {"mode_crise": 1}, True),
        ("toute_crise", {}, False),
        ("selon_intensite", {"intensite_controle": 0}, False),
        ("selon_intensite", {"intensite_controle": 2}, True),
        (["operation", "D2"], {"niveau": "quete", "palier": "D2"}, True),
        (["operation", "D2"], {"niveau": "quete", "palier": "D1"}, False),
    ],
)
def test_seuil_atteint(seuil, contexte, attendu):
    assert seuils.atteint(seuil, ctx(**contexte)) is attendu


def test_seuil_inconnu_leve():
    with pytest.raises(ValueError, match="seuil inconnu : parfois"):
        seuils.atteint("parfois", ctx())


def test_regime_actif():
    assert seuils.regime_actif(None, ctx())
    assert not seuils.regime_actif("vie", ctx())
    assert seuils.regime_actif("vie", ctx(regimes=["vie"]))
    assert seuils.regime_actif("crise", ctx(mode_crise=1))


def test_seuil_ecrit_lisible():
    assert seuils.ecrire(["operation", "D2"]) == "operation ou D2"
    assert seuils.ecrire("quete") == "quete"

"""A5-1 : la porte P3 d'une décision D2 ou D3 et ses neuf contrôles.

Chaque contrôle se fait manquer seul sur un dossier D2 fictif sinon complet, et le verdict
le nomme ; le dossier complet rend « ouverte » ; un dossier sous D2 rend « non jugée sous D2 ».
Le contrôle 9 ne se juge qu'en D3 : il se fait manquer sur un dossier D3.
Source : [source privée] ; [source privée] ; [source privée].
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from .donnees import (
    CONTROLES_P3,
    Horloge,
    fiche_d1,
    fiche_d2,
    fiche_d3,
    iso,
    lire_iso,
    reglages,
)


def _juger(fiche, surcharges=None):
    from empire_harnais import decision

    return decision.juger_p3(fiche, reglages(surcharges), horloge=Horloge())


def test_a5_1_les_neuf_controles_portent_leur_nom():
    """A5-1 : `decision.CONTROLES_P3` nomme les neuf contrôles, dans l'ordre du critère."""
    from empire_harnais import decision

    assert tuple(decision.CONTROLES_P3) == CONTROLES_P3


def test_a5_1_le_dossier_d2_complet_ouvre_la_porte():
    """A5-1 : le dossier D2 complet rend « ouverte », sans contrôle manquant."""
    verdict = _juger(fiche_d2())
    assert verdict["verdict"] == "ouverte"
    assert verdict["manquants"] == []


def test_a5_1_le_dossier_d3_complet_ouvre_la_porte():
    """A5-1 : le dossier D3 complet (refroidissement écoulé, mémoire lu avant) rend « ouverte »."""
    verdict = _juger(fiche_d3(), {"decision.refroidissement_d3": "24h"})
    assert verdict["verdict"] == "ouverte"
    assert verdict["manquants"] == []


@pytest.mark.parametrize("palier", ["D0", "D1"])
def test_a5_1_un_dossier_sous_d2_n_est_pas_juge(palier):
    """A5-1 : un dossier D0 ou D1, même incomplet, rend « non jugée sous D2 », sans refus."""
    fiche = fiche_d1()
    fiche["palier"] = palier
    del fiche["dissidence"]
    fiche["audit"] = []
    verdict = _juger(fiche)
    assert verdict["verdict"] == "non jugée sous D2"


def _sans(cle):
    def muter(fiche):
        del fiche[cle]

    return muter


def _poser(chemin, valeur):
    def muter(fiche):
        noeud = fiche
        for partie in chemin[:-1]:
            noeud = noeud[partie]
        noeud[chemin[-1]] = valeur

    return muter


def _retirer(chemin):
    def muter(fiche):
        noeud = fiche
        for partie in chemin[:-1]:
            noeud = noeud[partie]
        del noeud[chemin[-1]]

    return muter


def _meme_origine(fiche):
    fiche["passes"][-1]["origine"] = fiche["passes"][-2]["origine"]


# (identifiant, mutation, contrôle seul manquant) : chaque mutation porte sur une copie neuve
# du dossier D2 complet.
MANQUES_D2 = [
    ("couverture-stimuli-vides", _poser(["stimuli"], []), "couverture"),
    ("couverture-archetypes-absents", _sans("archetypes_examines"), "couverture"),
    (
        "couverture-saturation-non-atteinte",
        _poser(["passes", -1, "apport"], 2),
        "couverture",
    ),
    ("couverture-passes-de-meme-origine", _meme_origine, "couverture"),
    (
        "table-critere-sans-evaluateur",
        _poser(["table", "criteres", 0, "evaluateur"], ""),
        "table",
    ),
    ("table-sans-bascule", _poser(["table", "bascule"], []), "table"),
    (
        "vue-ecart-sans-raison",
        _poser(["vue_exterieure", 0, "raison"], ""),
        "vue de l'extérieur",
    ),
    (
        "premortem-cause-sans-sort",
        _retirer(["premortem", "causes", 1, "sort"]),
        "pré-mortem",
    ),
    (
        "premortem-sort-inconnu",
        _poser(["premortem", "causes", 1, "sort"], "ignorée"),
        "pré-mortem",
    ),
    (
        "premortem-surveillee-sans-signal-de-la-fiche",
        _poser(
            ["premortem", "causes", 0, "signal"], "un signal que la fiche ne porte pas"
        ),
        "pré-mortem",
    ),
    (
        "premortem-sur-une-autre-option",
        _poser(["premortem", "option"], "B"),
        "pré-mortem",
    ),
    ("dissidence-absente", _sans("dissidence"), "mémoire de dissidence"),
    (
        "dissidence-du-proposant",
        _poser(["dissidence", "auteur"], "amadeus-essai"),
        "mémoire de dissidence",
    ),
    (
        "dissidence-sans-reponse",
        _poser(["dissidence", "reponse"], "  "),
        "mémoire de dissidence",
    ),
    (
        "inverse-une-seule-raison",
        _poser(["raisons_contraires"], ["une seule raison"]),
        "considérer l'inverse",
    ),
    ("audit-une-reponse-vide", _poser(["audit", 3, "reponse"], ""), "audit"),
    ("criteres-d-arret-vides", _poser(["criteres_arret"], []), "critères d'arrêt"),
]


@pytest.mark.parametrize(
    "mutation,controle",
    [(m, c) for _, m, c in MANQUES_D2],
    ids=[i for i, _, _ in MANQUES_D2],
)
def test_a5_1_chaque_controle_manque_seul_et_se_nomme(mutation, controle):
    """A5-1 : un contrôle qu'on fait manquer seul sur le dossier D2 rend « fermée » et son nom."""
    fiche = fiche_d2()
    mutation(fiche)
    verdict = _juger(fiche)
    assert verdict["verdict"] == "fermée"
    assert verdict["manquants"] == [controle]


def test_a5_1_couverture_le_temps_imparti_ecoule_vaut_la_saturation():
    """A5-1, contrôle 1 : sans saturation, le temps imparti écoulé (`decision.temps`) suffit.
    La saturation se rompt par l'origine des deux dernières passes : un `apport` changé seul
    romprait aussi le lien de la passe à ses options (HQ-7)."""
    fiche = fiche_d2()
    _meme_origine(fiche)
    verdict = _juger(fiche, {"decision.temps.D2.max": "1h"})
    assert verdict["verdict"] == "ouverte"
    assert verdict["manquants"] == []


def test_a5_1_controle_9_decision_avant_le_refroidissement_d3():
    """A5-1, contrôle 9 : en D3, une décision 12 h après la P3 sous un refroidissement de 24 h
    rend « fermée » et « refroidissement D3 »."""
    fiche = fiche_d3()
    fiche["decision_le"] = iso(lire_iso(fiche["p3_le"]) + timedelta(hours=12))
    fiche["dissidence"]["lu_le"] = iso(lire_iso(fiche["p3_le"]) + timedelta(hours=6))
    verdict = _juger(fiche, {"decision.refroidissement_d3": "24h"})
    assert verdict["verdict"] == "fermée"
    assert verdict["manquants"] == ["refroidissement D3"]


def test_a5_1_controle_9_memoire_lu_apres_la_decision():
    """A5-1, contrôle 9 : en D3, un mémoire lu après la décision rend « refroidissement D3 »."""
    fiche = fiche_d3()
    fiche["dissidence"]["lu_le"] = iso(
        lire_iso(fiche["decision_le"]) + timedelta(hours=1)
    )
    verdict = _juger(fiche, {"decision.refroidissement_d3": "24h"})
    assert verdict["verdict"] == "fermée"
    assert verdict["manquants"] == ["refroidissement D3"]


def test_a5_1_controle_9_compte_passe_sous_d3():
    """A5-1, contrôle 9 : en D2, sans aucune date de P3 ni de décision, il compte passé."""
    fiche = fiche_d2()
    assert "p3_le" not in fiche and "decision_le" not in fiche
    verdict = _juger(fiche, {"decision.refroidissement_d3": "72h"})
    assert verdict["verdict"] == "ouverte"
    assert "refroidissement D3" not in verdict["manquants"]

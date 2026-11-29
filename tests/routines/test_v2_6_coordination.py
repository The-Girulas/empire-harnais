"""V2-6 : les coordinations entre généraux, comptées par le suivi (EX-209, P23).

Critère V26-18 de [source privée]. Fait F7 : `tasks`
porte `created_by` et `assignee`. Les généraux sont les clés de `generaux`.
"""

from __future__ import annotations

import json

import pytest

from empire_harnais.config import ReglagesInvalides
from empire_harnais.routines import etat as E

from .test_v2_6_montage import avec, charger, lus_de

GENERAUX = {"generaux": {"veilleur": {}, "scribe": {}, "comptable": {}}}


@pytest.fixture
def coo():
    return charger("empire_harnais.routines.coordination")


def remplir(t):
    """veilleur confie trois cartes au scribe et une au comptable ; le scribe en confie une au
    veilleur ; l'orchestrateur en confie deux au scribe ; le comptable s'en crée une."""
    n = 0

    def carte(de, vers, statut="running"):
        nonlocal n
        n += 1
        t.carte(f"t_{n}", cree_par=de, assigne=vers, statut=statut)

    for _ in range(3):
        carte("veilleur", "scribe")
    carte("veilleur", "comptable", statut="done")
    carte("scribe", "veilleur")
    carte("default", "scribe")
    carte("default", "scribe", statut="archived")
    carte("comptable", "comptable")
    carte("veilleur", None)
    carte("default", "default")


def test_v26_18_les_comptes(coo, scene):
    remplir(scene.tableau())
    reg = avec(scene, GENERAUX)
    c = coo.compter(reg, lus_de(reg))
    assert c.paires == {
        ("veilleur", "scribe"): 3,
        ("veilleur", "comptable"): 1,
        ("scribe", "veilleur"): 1,
    }
    assert c.par_general == {
        "veilleur": {"donnees": 4, "recues": 1, "propres": 0},
        "scribe": {"donnees": 1, "recues": 3, "propres": 2},
        "comptable": {"donnees": 0, "recues": 1, "propres": 1},
    }


def test_v26_18_sans_general_aucun_compte(coo, scene):
    remplir(scene.tableau())
    c = coo.compter(scene.reglages, lus_de(scene.reglages))
    assert c.paires == {} and c.par_general == {}


def test_v26_18_seuls_les_boards_de_production(coo, scene):
    remplir(scene.tableau("chantier"))
    reg = avec(
        scene, {**GENERAUX, "boards": {"production": [], "campagne": "chantier"}}
    )
    c = coo.compter(reg, lus_de(reg, ("chantier",), ("chantier",)))
    assert c.paires == {}
    assert all(sum(v.values()) == 0 for v in c.par_general.values())


def test_v26_18_en_memoire(coo, scene):
    remplir(scene.tableau())
    reg = avec(scene, GENERAUX)
    m = coo.en_memoire(coo.compter(reg, lus_de(reg)))
    json.dumps(m)
    assert m["paires"] == {
        "veilleur>scribe": 3,
        "veilleur>comptable": 1,
        "scribe>veilleur": 1,
    }
    assert m["par_general"]["veilleur"] == {"donnees": 4, "recues": 1, "propres": 0}


def test_v26_18_la_coordination_qui_coute_plus_que_le_travail(coo, scene):
    remplir(scene.tableau())
    reg = avec(scene, {**GENERAUX, "suivi": {"coordination_min": 1}})
    rendus = coo.alertes(reg, coo.compter(reg, lus_de(reg)))
    assert [c for c, _ in rendus] == ["coordination:veilleur"]
    (_, alerte) = rendus[0]
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N4" and alerte["sorte"] == "coordination"
    assert alerte["source"] == "amadeus_suivi" and alerte.get("carte") is None
    assert "veilleur" in alerte["texte"]
    assert "4" in alerte["texte"] and "1" in alerte["texte"]


def test_v26_18_le_seuil_a_deux_valeurs(coo, scene):
    remplir(scene.tableau())
    reg = avec(scene, GENERAUX)
    assert coo.alertes(reg, coo.compter(reg, lus_de(reg))) == []
    bas = avec(scene, {**GENERAUX, "suivi": {"coordination_min": 4}})
    assert [c for c, _ in coo.alertes(bas, coo.compter(bas, lus_de(bas)))] == [
        "coordination:veilleur"
    ]


@pytest.mark.parametrize("valeur", [0, -1, "5", True, 2.5])
def test_v26_18_un_seuil_hors_forme_est_refuse(coo, scene, valeur):
    remplir(scene.tableau())
    reg = avec(scene, {**GENERAUX, "suivi": {"coordination_min": valeur}})
    with pytest.raises(ReglagesInvalides) as refus:
        coo.alertes(reg, coo.compter(reg, lus_de(reg)))
    assert "suivi.coordination_min" in str(refus.value)

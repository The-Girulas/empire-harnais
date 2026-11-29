"""V2-6 : la relance unique d'une carte refusée, puis l'alerte (N30).

Critères V26-13 et V26-14 de [source privée].
Fait F5 : `hermes kanban unblock --reason` depuis `blocked` seulement ; un refus de porte est au
flux, type `porte`, statut `bloque`, champ `porte`.
"""

from __future__ import annotations

import copy
import json

import pytest

from empire_harnais.routines import etat as E

from .test_v2_6_montage import (
    PREFIXE,
    Doublure,
    actes_de,
    alertes_de,
    apres,
    avec,
    charger,
    interdit,
    lus_de,
    poser_statut,
    refus_porte,
)


@pytest.fixture
def rel():
    return charger("empire_harnais.routines.relance")


def passer(rel, reglages, memoire=None, executer=None, lus=None, memoire_suivi=None):
    return rel.agir(
        reglages,
        lus or lus_de(reglages),
        memoire or {},
        memoire_suivi=memoire_suivi,
        executer=executer,
    )


# ---------------------------------------------------------------- les refus lus


def test_v26_13_les_refus_de_porte_dans_l_ordre(rel, scene):
    refus_porte(scene, "t_a", "P6")
    refus_porte(scene, "t_a", "budget")
    refus_porte(scene, "t_a", "P6")
    refus_porte(scene, "t_b", "P7")
    refus_porte(scene, "t_a", "P9", board="autre")
    lus = rel.refus_de_porte(scene.reglages, {"t_a": "default", "t_c": "default"})
    assert lus == {"t_a": ["P6", "budget", "P6"]}


# ---------------------------------------------------------------- la relance


def test_v26_13_une_carte_refusee_et_bloquee_est_relancee_une_fois(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    refus_porte(scene, "t_a", "budget")
    refus_porte(scene, "t_a", "P6")
    d = Doublure()
    p = passer(rel, scene.reglages, executer=d)
    (acte,) = actes_de(p)
    assert acte.sorte == "relance" and acte.fait is True
    assert acte.cle == "relance:default:t_a"
    (argv,) = d.appels
    # V26-13 : préfixe de six éléments (board compris), unblock, --reason, le texte, la carte.
    assert argv[:8] == [*PREFIXE, "default", "unblock", "--reason"]
    assert argv[-1] == "t_a" and len(argv) == 10
    texte = apres(argv, "--reason")
    assert texte.startswith("Relance de l'Empire :") and len(texte) <= 2000
    assert texte.index("P6") < texte.index("budget")
    assert texte.count("P6") == 1
    assert "seule relance" in texte and "commentaire" in texte
    (alerte,) = alertes_de(p)
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N3" and alerte["sorte"] == "relance"
    assert alerte["source"] == "empire_relance" and alerte["carte"] == "t_a"
    assert p.memoire["faites"]["default:t_a"] == {"refus": 3, "alerte": False}


def test_v26_13_jamais_une_seconde_relance(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=Doublure())
    second = passer(rel, scene.reglages, memoire=p.memoire, executer=interdit)
    assert actes_de(second) == [] and alertes_de(second) == []


@pytest.mark.parametrize("statut", ["running", "ready", "todo", "done", "review"])
def test_v26_13_seule_une_carte_bloquee_se_relance(rel, scene, statut):
    t = scene.tableau()
    t.carte("t_a", statut=statut)
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=interdit)
    assert actes_de(p) == [] and alertes_de(p) == []


def test_v26_13_une_carte_bloquee_sans_refus_ne_se_relance_pas(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    p = passer(rel, scene.reglages, executer=interdit)
    assert actes_de(p) == [] and alertes_de(p) == []


def test_v26_13_la_memoire_recue_reste_et_la_rendue_est_du_json(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    recue = {"faites": {}, "autre": 1}
    gardee = copy.deepcopy(recue)
    p = passer(rel, scene.reglages, memoire=recue, executer=Doublure())
    assert recue == gardee
    json.dumps(p.memoire)


def test_v26_13_a_blanc_puis_pour_de_bon(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    blanc = avec(scene, {"enlisement": {"agir": False}})
    p = passer(rel, blanc, executer=interdit)
    (acte,) = actes_de(p)
    assert acte.fait is False and len(acte.commandes) == 1
    assert alertes_de(p)[0]["texte"].startswith("À blanc")
    d = Doublure()
    vrai = passer(rel, scene.reglages, memoire=p.memoire, executer=d)
    assert [a.fait for a in actes_de(vrai)] == [True] and d.verbes() == ["unblock"]


def test_v26_13_un_echec_alerte_une_fois_et_se_refait(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=Doublure(echecs={"unblock": 2}))
    assert actes_de(p)[0].fait is False
    assert [(a["niveau"], a["sorte"]) for a in alertes_de(p)] == [("N2", "acte_echoue")]
    assert "default:t_a" not in p.memoire.get("faites", {})
    p2 = passer(
        rel, scene.reglages, memoire=p.memoire, executer=Doublure(echecs={"unblock": 2})
    )
    assert alertes_de(p2) == []
    d = Doublure()
    p3 = passer(rel, scene.reglages, memoire=p2.memoire, executer=d)
    assert [a.fait for a in actes_de(p3)] == [True]


def test_v26_13_le_prefixe_suit_les_reglages(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    reg = avec(
        scene,
        {
            "commandes": {"hermes": ["/opt/h", "--x"]},
            "profils": {"orchestrateur": "chef"},
        },
    )
    d = Doublure()
    passer(rel, reg, executer=d)
    assert d.appels[0][:7] == [
        "/opt/h",
        "--x",
        "-p",
        "chef",
        "kanban",
        "--board",
        "default",
    ]


# ---------------------------------------------------------------- après la relance


def test_v26_14_refusee_de_nouveau_apres_la_relance_une_alerte_n2(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=Doublure())
    poser_statut(t, "t_a", "running")
    calme = passer(rel, scene.reglages, memoire=p.memoire, executer=interdit)
    assert alertes_de(calme) == []
    refus_porte(scene, "t_a", "P6")
    poser_statut(t, "t_a", "blocked")
    apres_ = passer(rel, scene.reglages, memoire=calme.memoire, executer=interdit)
    assert actes_de(apres_) == []
    (alerte,) = alertes_de(apres_)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "refus_apres_relance"
    assert alerte["source"] == "empire_relance" and alerte["carte"] == "t_a"
    encore = passer(rel, scene.reglages, memoire=apres_.memoire, executer=interdit)
    assert alertes_de(encore) == []


def test_v26_14_bloquee_de_nouveau_sans_refus_neuf_rien(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=Doublure())
    second = passer(rel, scene.reglages, memoire=p.memoire, executer=interdit)
    assert alertes_de(second) == []


def test_v26_14_au_triage_apres_la_relance_aussi(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=Doublure())
    refus_porte(scene, "t_a", "P7")
    poser_statut(t, "t_a", "triage")
    apres_ = passer(rel, scene.reglages, memoire=p.memoire, executer=interdit)
    assert [a["sorte"] for a in alertes_de(apres_)] == ["refus_apres_relance"]


def test_v26_14_au_triage_sans_relance_la_relance_est_impossible(rel, scene):
    t = scene.tableau()
    t.carte("t_a", statut="triage")
    refus_porte(scene, "t_a", "P6")
    p = passer(rel, scene.reglages, executer=interdit)
    assert actes_de(p) == []
    (alerte,) = alertes_de(p)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "relance_impossible"
    assert E.alerte_valide(alerte) == alerte
    second = passer(rel, scene.reglages, memoire=p.memoire, executer=interdit)
    assert alertes_de(second) == []


def test_v26_14_un_board_de_campagne_rien(rel, scene):
    c = scene.tableau("chantier")
    c.carte("t_a", statut="blocked")
    c.carte("t_b", statut="triage")
    refus_porte(scene, "t_a", "P6")
    refus_porte(scene, "t_b", "P6")
    reg = avec(scene, {"boards": {"production": [], "campagne": "chantier"}})
    lus = lus_de(reg, boards=("chantier",), campagne=("chantier",))
    p = passer(rel, reg, executer=interdit, lus=lus)
    assert actes_de(p) == [] and alertes_de(p) == []

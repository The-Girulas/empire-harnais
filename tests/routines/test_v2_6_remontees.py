"""V2-6 : l'alerte N1 ou N2 d'un général, portée une fois par carte à la Vigie (PI-1).

Critère V26-17 de [source privée]. La forme de la
doctrine : `kanban_block` au motif ouvert par `[N1]` ou `[N2]`
([source privée]). Fait F4 : le motif est dans la
charge de l'événement, `{"reason": ...}`.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from contextlib import closing

import pytest

from empire_harnais.routines import etat as E

from .test_v2_6_montage import avec, charger, lus_de

SECRET_DU_MOTIF = "le dossier fiscal de la cliente Dupont"


@pytest.fixture
def rem():
    return charger("empire_harnais.routines.remontees")


def bloquer(t, carte: str, motif, sorte: str = "blocked"):
    t.evenement(carte, sorte, {"reason": motif, "kind": "needs_input"})


def test_v26_17_les_motifs_lus(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    t.carte("t_b", assigne="scribe")
    bloquer(t, "t_a", "[N2] " + SECRET_DU_MOTIF)
    bloquer(t, "t_b", "attente d'un document")
    bloquer(t, "t_b", "   [N1] urgence", sorte="block_loop_detected")
    bloquer(t, "t_a", None)
    t.evenement("t_a", "commented", {"reason": "[N1] pas un blocage"})
    bloquer(t, "t_a", "N2 sans crochets")
    assert rem.motifs(scene.reglages, "default") == [("t_a", "N2"), ("t_b", "N1")]


def test_v26_17_la_premiere_remontee_donne_l_alerte_de_son_niveau(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    bloquer(t, "t_a", "[N2] " + SECRET_DU_MOTIF)
    alertes, memoire = rem.porter(scene.reglages, lus_de(scene.reglages), {})
    (alerte,) = alertes
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "alerte_general"
    assert alerte["source"] == "amadeus_suivi"
    assert alerte["carte"] == "t_a" and alerte["board"] == "default"
    texte = alerte["texte"]
    assert (
        "t_a" in texte and "default" in texte and "veilleur" in texte and "N2" in texte
    )
    assert "Dupont" not in texte and "fiscal" not in texte
    assert memoire == {"default:t_a": "N2"}
    json.dumps(memoire)


def test_v26_17_une_fois_par_carte(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    bloquer(t, "t_a", "[N2] premier")
    alertes, memoire = rem.porter(scene.reglages, lus_de(scene.reglages), {})
    bloquer(t, "t_a", "[N2] second")
    encore, memoire2 = rem.porter(scene.reglages, lus_de(scene.reglages), memoire)
    assert len(alertes) == 1 and encore == []
    assert memoire2 == {"default:t_a": "N2"}


def test_v26_17_n1_apres_n2_une_de_plus_n2_apres_n1_aucune(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    t.carte("t_b", assigne="scribe")
    bloquer(t, "t_a", "[N2] d'abord")
    bloquer(t, "t_b", "[N1] d'abord")
    premiers, memoire = rem.porter(scene.reglages, lus_de(scene.reglages), {})
    assert sorted((a["carte"], a["niveau"]) for a in premiers) == [
        ("t_a", "N2"),
        ("t_b", "N1"),
    ]
    bloquer(t, "t_a", "[N1] ensuite")
    bloquer(t, "t_b", "[N2] ensuite")
    suivants, memoire2 = rem.porter(scene.reglages, lus_de(scene.reglages), memoire)
    assert [(a["carte"], a["niveau"]) for a in suivants] == [("t_a", "N1")]
    assert memoire2 == {"default:t_a": "N1", "default:t_b": "N1"}


def test_v26_17_la_memoire_recue_ne_change_pas(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    bloquer(t, "t_a", "[N1] x")
    recue = {"default:t_z": "N2"}
    gardee = copy.deepcopy(recue)
    _, memoire = rem.porter(scene.reglages, lus_de(scene.reglages), recue)
    assert recue == gardee and memoire["default:t_z"] == "N2"


def test_v26_17_tous_les_boards_lus_campagne_comprise(rem, scene):
    c = scene.tableau("chantier")
    c.carte("t_c", assigne="scribe")
    bloquer(c, "t_c", "[N2] x")
    reg = avec(scene, {"boards": {"production": [], "campagne": "chantier"}})
    alertes, memoire = rem.porter(reg, lus_de(reg, ("chantier",), ("chantier",)), {})
    assert [(a["board"], a["carte"]) for a in alertes] == [("chantier", "t_c")]
    assert memoire == {"chantier:t_c": "N2"}


def test_v26_17_la_lecture_n_ecrit_pas_la_base(rem, scene):
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    bloquer(t, "t_a", "[N2] x")
    avant = t.chemin.read_bytes()
    rem.porter(scene.reglages, lus_de(scene.reglages), {})
    assert t.chemin.read_bytes() == avant
    with closing(sqlite3.connect(t.chemin)) as con:
        assert con.execute("SELECT COUNT(*) FROM task_events").fetchone()[0] == 1

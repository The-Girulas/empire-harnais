"""V2-6, les essais du soldat : les bords que les essais de l'auteur ne jouent pas.

Lecture par copie, texte de relance borné, créneau d'une date passée, dernière mesure de jetons,
règle de la pile. Aucun test de l'auteur n'est changé.
"""

from __future__ import annotations

import calendar
import time

import pytest

from .test_v2_6_montage import (
    Doublure,
    actes_de,
    alertes_de,
    appel,
    avec,
    charger,
    flux,
    interdit,
    lus_de,
    refus_porte,
)


def instant(jour: int, heure: int, minute: int = 0) -> float:
    return float(calendar.timegm((2026, 11, jour, heure, minute, 0)))


def test_soldat_la_lecture_d_une_base_ne_laisse_rien_a_cote_d_elle(scene):
    rem = charger("empire_harnais.routines.remontees")
    t = scene.tableau()
    t.carte("t_a", assigne="veilleur")
    t.evenement("t_a", "blocked", {"reason": "[N2] x", "kind": "needs_input"})
    avant = sorted(p.name for p in t.chemin.parent.iterdir())
    octets = t.chemin.read_bytes()
    assert rem.motifs(scene.reglages, "default") == [("t_a", "N2")]
    assert sorted(p.name for p in t.chemin.parent.iterdir()) == avant
    assert t.chemin.read_bytes() == octets


def test_soldat_une_base_absente_ne_donne_rien(scene):
    rem = charger("empire_harnais.routines.remontees")
    assert rem.motifs(scene.reglages, "inconnu") == []


def test_soldat_le_texte_de_relance_tient_en_2000_caracteres(scene):
    rel = charger("empire_harnais.routines.relance")
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    for i in range(400):
        refus_porte(scene, "t_a", f"porte_numero_{i}")
    d = Doublure()
    p = rel.agir(scene.reglages, lus_de(scene.reglages), {}, executer=d)
    assert actes_de(p)[0].fait is True
    texte = d.appels[0][d.appels[0].index("--reason") + 1]
    assert len(texte) <= 2000 and texte.startswith("Relance de l'Empire :")
    assert p.memoire["faites"]["default:t_a"]["refus"] == 400


def test_soldat_la_relance_ne_compte_que_les_refus_de_porte(scene):
    rel = charger("empire_harnais.routines.relance")
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    flux(scene, {"type": "outil", "statut": "bloque", "source": "x", "carte": "t_a"})
    flux(scene, {"type": "porte", "statut": "ok", "source": "x", "carte": "t_a"})
    p = rel.agir(scene.reglages, lus_de(scene.reglages), {}, executer=interdit)
    assert actes_de(p) == [] and alertes_de(p) == []


@pytest.fixture
def en_utc(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_soldat_une_date_anterieure_au_premier_passage_n_est_pas_creee(scene, en_utc):
    cd = charger("empire_harnais.routines.cartes_datees")
    entree = {
        "nom": "rdv",
        "board": "default",
        "titre": "Rendez-vous",
        "corps": "But : y aller.",
        "assigne": None,
        "date": "2026-11-20T10:00:00+00:00",
    }
    reg = avec(scene, {"suivi": {"cartes_datees": [entree]}})
    premier = cd.creer(reg, {}, instant(21, 8), interdit)
    suite = cd.creer(reg, premier.memoire, instant(22, 8), interdit)
    assert actes_de(suite) == []


def test_soldat_la_derniere_mesure_de_jetons_l_emporte(scene):
    ctx = charger("empire_harnais.routines.contexte")
    t = scene.tableau()
    t.carte("t_a", statut="running")
    appel(scene, "t_a", 900000)
    appel(scene, "t_a", 10)
    assert ctx.mesurer(scene.reglages, {"t_a": "default"})["t_a"].tokens == 10
    p = ctx.agir(scene.reglages, lus_de(scene.reglages), {}, executer=interdit)
    assert alertes_de(p) == []


def test_soldat_la_pile_ne_laisse_la_main_qu_aux_regles_d_apres(scene):
    arr = charger("empire_harnais.routines.arrets")
    m = {"contexte": {"faits": ["contexte-releve:default:t_a"]}}
    assert arr.libre_pour("relance", "default", "t_a", m) is False
    assert arr.libre_pour("contexte_releve", "default", "t_a", m) is True
    assert arr.libre_pour("relance", "default", "t_b", m) is True


def test_soldat_la_pile_est_sans_doublon_et_complete():
    arr = charger("empire_harnais.routines.arrets")
    assert len(set(arr.PILE)) == len(arr.PILE) == 6

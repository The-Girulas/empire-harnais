"""Le disjoncteur de « stale » : une carte qui finit plus de `observateur.stale_max` runs « stale »
de suite est bloquée par la voie native, avec une fiche et une ligne au flux ; jamais en triage.
Les runs sont écrits par un vrai `dispatch_once` (délai d'une seconde, workers sleep), comme
l'essai de liveness d'A7 : « trois » et « triage » finissent 3 « stale » de suite, « deux » 2."""

from __future__ import annotations

import json
import sqlite3

import pytest

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.stale import (
    LIMITE_RECIDIVE,
    TYPES_DE_REPLI,
    bloquerait_en_triage,
    serie_stale,
    type_de_blocage,
)
from empire_harnais.observateur.traitement import traiter_stale

from .conftest import lignes_du_flux, registre_de
from .hermes_reel import RACINE_HERMES, exige_hermes

BOARD = "chantier"


def lire(reglages: dict, sql: str, *params) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{K.chemin_db(reglages, BOARD)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


@pytest.fixture
def cas(tableau):
    reglages, rapport = tableau
    return reglages, rapport["stale"]["ids"]


def run(id_: int, outcome: str | None, fin: int | None = 1) -> K.Run:
    return K.Run(id=id_, carte="t_x", profil="p", outcome=outcome, fin=fin, metadata={})


def test_la_serie_compte_les_stale_de_fin_et_ignore_le_run_en_cours():
    runs = [run(1, "stale"), run(2, "crashed"), run(3, "stale"), run(4, "stale"),
            run(5, None, fin=None)]  # fmt: skip
    assert [r.id for r in serie_stale(runs)] == [3, 4]
    assert serie_stale([run(1, "stale"), run(2, "completed")]) == []
    assert serie_stale([]) == []


def test_la_limite_de_recidive_est_celle_du_code_installe():
    if not RACINE_HERMES.is_dir():
        pytest.skip("Hermes absent")
    source = (RACINE_HERMES / "hermes_cli" / "kanban_db.py").read_text(encoding="utf-8")
    assert f"BLOCK_RECURRENCE_LIMIT = {LIMITE_RECIDIVE}\n" in source


def test_les_types_de_repli_sont_des_types_de_hermes():
    """VALID_BLOCK_KINDS (kanban_db.py:110) : `block --kind` les accepte (kanban_parser.py:319)."""
    if not RACINE_HERMES.is_dir():
        pytest.skip("Hermes absent")
    source = (RACINE_HERMES / "hermes_cli" / "kanban_db.py").read_text(encoding="utf-8")
    (ligne,) = [x for x in source.splitlines() if x.startswith("VALID_BLOCK_KINDS = ")]
    assert all(f'"{kind}"' in ligne for kind in TYPES_DE_REPLI)


def carte(**champs) -> K.Carte:
    base = {"id": "t", "titre": "", "corps": "", "assigne": "p", "statut": "ready"}
    return K.Carte(**{**base, **champs})


def test_triage_si_le_meme_blocage_revient():
    """_route_block, hermes_cli/kanban_db.py:3238-3243 : même type (None = None), récidive."""
    deja = carte(block_kind=None, block_recurrences=1)
    assert bloquerait_en_triage(deja)
    assert bloquerait_en_triage(deja, None)
    assert not bloquerait_en_triage(carte(block_recurrences=0))
    assert not bloquerait_en_triage(
        carte(block_kind="needs_input", block_recurrences=1)
    )
    for (
        kind
    ) in TYPES_DE_REPLI:  # un autre type que celui gardé : la récidive repart à 1
        assert not bloquerait_en_triage(deja, kind)
    assert bloquerait_en_triage(
        carte(block_kind="capability", block_recurrences=1), "capability"
    )


def test_le_type_du_blocage_evite_le_triage():
    """Sans type tant que cela ne part pas en triage ; sinon un type de blocage humain
    (needs_input, capability : kanban_parser.py:319-325) autre que celui de la carte."""
    assert set(TYPES_DE_REPLI) == {"needs_input", "capability"}
    assert type_de_blocage(carte()) is None
    assert type_de_blocage(carte(block_kind="needs_input", block_recurrences=1)) is None
    for garde in (None, *TYPES_DE_REPLI):
        for recidives in (1, 5):
            c = carte(block_kind=garde, block_recurrences=recidives)
            kind = type_de_blocage(c)
            assert not bloquerait_en_triage(c, kind)
            if kind is not None:
                assert kind in TYPES_DE_REPLI and kind != garde


def stale_de_suite(reglages: dict, carte_id: str) -> int:
    """Les runs clos « stale » à la suite en fin d'historique, lus en SQL dans la base."""
    clos = lire(
        reglages,
        "SELECT outcome FROM task_runs WHERE task_id = ? AND ended_at IS NOT NULL "
        "ORDER BY id DESC",
        carte_id,
    )
    n = 0
    for ligne in clos:
        if ligne["outcome"] != "stale":
            break
        n += 1
    return n


@exige_hermes
def test_trois_stale_de_suite_la_carte_est_bloquee(cas):
    reglages, ids = cas
    res = traiter_stale(reglages, BOARD, ids["trois"])
    assert res.action == "bloquee"
    (carte,) = lire(
        reglages, "SELECT status, block_kind FROM tasks WHERE id = ?", ids["trois"]
    )
    assert carte["status"] == "blocked" and carte["block_kind"] is None
    (evenement,) = lire(
        reglages,
        "SELECT payload FROM task_events WHERE task_id = ? AND kind = 'blocked'",
        ids["trois"],
    )
    assert "observateur" in json.loads(evenement["payload"])["reason"]
    assert f"## {res.fiche} · " in registre_de(reglages)
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["carte"]) == (
        "stale",
        "bloquee",
        ids["trois"],
    )
    assert ligne["source"] == "observateur"


@exige_hermes
def test_un_stale_puis_un_run_normal_rien(cas):
    reglages, ids = cas
    assert traiter_stale(reglages, BOARD, ids["une"]).action == "sous_le_seuil"
    (carte,) = lire(reglages, "SELECT status FROM tasks WHERE id = ?", ids["une"])
    assert carte["status"] == "done"
    assert lignes_du_flux(reglages) == []


@exige_hermes
def test_le_seuil_est_un_reglage(cas):
    reglages, ids = cas
    reglages["observateur"]["stale_max"] = 50
    assert traiter_stale(reglages, BOARD, ids["trois"]).action == "sous_le_seuil"


@exige_hermes
def test_le_seuil_exact(cas):
    """stale_max (2) « stale » de suite : rien ; stale_max + 1 (3) : bloquée."""
    reglages, ids = cas
    assert stale_de_suite(reglages, ids["deux"]) == 2
    assert stale_de_suite(reglages, ids["trois"]) == 3
    assert traiter_stale(reglages, BOARD, ids["deux"]).action == "sous_le_seuil"
    (deux,) = lire(reglages, "SELECT status FROM tasks WHERE id = ?", ids["deux"])
    assert deux["status"] != "blocked"
    assert lignes_du_flux(reglages) == [] and "P-OBS" not in registre_de(reglages)
    assert traiter_stale(reglages, BOARD, ids["trois"]).action == "bloquee"
    (trois,) = lire(reglages, "SELECT status FROM tasks WHERE id = ?", ids["trois"])
    assert trois["status"] == "blocked"


@exige_hermes
def test_la_carte_qui_partirait_en_triage_est_bloquee_avec_un_type(cas):
    """Un même blocage sans type après un déblocage partirait en triage (kanban_db.py:
    3238-3243), au décomposeur automatique en production : l'observateur bloque avec un autre
    type (--kind), la récidive repart à 1, la carte va en `blocked`."""
    reglages, ids = cas
    res = traiter_stale(reglages, BOARD, ids["triage"])
    assert res.action == "bloquee"
    (c,) = lire(
        reglages,
        "SELECT status, block_kind, block_recurrences FROM tasks WHERE id = ?",
        ids["triage"],
    )
    assert (c["status"], c["block_recurrences"]) == ("blocked", 1)
    assert c["block_kind"] in TYPES_DE_REPLI
    sortes = [
        e["kind"]
        for e in lire(
            reglages, "SELECT kind FROM task_events WHERE task_id = ?", ids["triage"]
        )
    ]
    assert "block_loop_detected" not in sortes and sortes.count("blocked") == 2
    fiche = registre_de(reglages)
    assert f"## {res.fiche} · " in fiche and c["block_kind"] in fiche
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["carte"]) == (
        "stale",
        "bloquee",
        ids["triage"],
    )


@exige_hermes
def test_une_seconde_lecture_ne_double_rien(cas):
    """Bloquée, la carte clôt son run en « blocked » : la série est rompue, rien à refaire."""
    reglages, ids = cas
    for nom in ("trois", "triage"):
        assert traiter_stale(reglages, BOARD, ids[nom]).action == "bloquee"
    avant = (registre_de(reglages), lignes_du_flux(reglages))
    for nom in ("trois", "triage"):
        assert traiter_stale(reglages, BOARD, ids[nom]).action == "sous_le_seuil"
    assert (registre_de(reglages), lignes_du_flux(reglages)) == avant

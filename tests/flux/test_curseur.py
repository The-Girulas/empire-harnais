"""Le curseur du Kanban : relecture sans doublon, et un board remplacé est signalé."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from empire_harnais.flux.kanban import synchroniser

from .conftest import lignes_du_flux, octets_du_flux
from .kanban_synthetique import T0, base_synthetique


def test_un_curseur_au_dela_de_la_table_est_signale(reglages, board_synthetique):
    synchroniser(reglages)
    board_synthetique.unlink()
    base_synthetique(board_synthetique)
    con = sqlite3.connect(board_synthetique)
    con.execute("DELETE FROM task_events WHERE id > 3")
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages)
    assert rapport.ecrits == 0 and rapport.anomalie


def _recreer(chemin: Path, *, temoin_absent: bool = False) -> None:
    """Un autre board au même chemin : autres cartes, un jour plus tard, et assez
    d'événements pour que max(id) dépasse le curseur (10)."""
    chemin.unlink()
    base_synthetique(chemin)
    con = sqlite3.connect(chemin)
    con.execute(
        "UPDATE task_events SET task_id = 'tz_' || task_id, created_at = created_at + 86400"
    )
    con.executemany(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES (?, ?, ?)",
        [("tz_c3", "created", T0 + 86500), ("tz_c3", "promoted", T0 + 86501)],
    )
    if temoin_absent:
        con.execute("DELETE FROM task_events WHERE id = 10")
    con.commit()
    con.close()


def _curseur(reglages) -> dict:
    dossier = Path(reglages["flux"]["kanban"]["curseurs"])
    return json.loads((dossier / "kanban-default.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("temoin_absent", [False, True])
def test_un_board_recree_au_meme_chemin_est_signale(
    reglages, board_synthetique, temoin_absent
):
    """Un board recréé ou réimporté au même chemin, avec max(id) au moins égal au curseur :
    sans témoin, ses dix premiers événements seraient sautés sans le dire."""
    synchroniser(reglages)
    avant = octets_du_flux(reglages)
    _recreer(board_synthetique, temoin_absent=temoin_absent)
    (rapport,) = synchroniser(reglages)
    assert rapport.anomalie and "recréé" in rapport.anomalie
    assert rapport.ecrits == 0 and rapport.curseur == 10
    assert octets_du_flux(reglages) == avant
    assert _curseur(reglages)["dernier_id"] == 10


def test_le_curseur_garde_un_temoin_du_dernier_evenement_lu(
    reglages, board_synthetique
):
    synchroniser(reglages)
    assert _curseur(reglages)["temoin"] == {
        "id": 10,
        "carte": "t_b2",
        "sorte": "sorte_future",
        "ts": T0 + 95,
    }


def test_une_carte_supprimee_par_hermes_n_est_pas_une_anomalie(
    reglages, board_synthetique
):
    """delete_task efface tous les événements d'une carte (kanban_db.py:3839-3843,
    3857-3862), gc_events les anciens (4016-4028) : le témoin peut disparaître sans recréation."""
    synchroniser(reglages)
    con = sqlite3.connect(board_synthetique)
    con.execute("DELETE FROM task_events WHERE task_id = 't_b2'")
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES ('t_c3', 'created', ?)",
        (T0 + 200,),
    )
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages)
    assert rapport.anomalie is None and rapport.ecrits == 1
    assert lignes_du_flux(reglages)[-1]["carte"] == "t_c3"


def test_un_curseur_sans_temoin_reste_lu(reglages, board_synthetique):
    dossier = Path(reglages["flux"]["kanban"]["curseurs"])
    dossier.mkdir(parents=True)
    (dossier / "kanban-default.json").write_text(
        json.dumps({"board": "default", "db": str(board_synthetique), "dernier_id": 5}),
        encoding="utf-8",
    )
    (rapport,) = synchroniser(reglages)
    assert rapport.anomalie is None and rapport.ecrits == 4
    assert _curseur(reglages)["temoin"]["id"] == 10

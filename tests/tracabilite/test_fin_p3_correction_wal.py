"""Correction de P3, critère P3-17 : un board en WAL se lit sans rien écrire sous chemins.hermes.

Le bloquant du Contrôleur : sur une base en WAL sans fichiers `-wal` ni `-shm`, la lecture en
`mode=ro` faisait naître `kanban.db-shm` et `kanban.db-wal` à côté de la base. Une base vivante,
avec son `-wal` et son `-shm`, ne doit pas changer d'un octet non plus, et ses cartes encore au
journal doivent se lire.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing

from .conftest import T0, Instance, module, releve
from .test_fin_p3_ecarts import monter as monter_ecarts


def passer_en_wal(instance: Instance, board: str) -> None:
    chemin = instance.hermes / "kanban" / "boards" / board / "kanban.db"
    with closing(sqlite3.connect(chemin)) as con:
        con.execute("PRAGMA journal_mode=WAL")
    with open(chemin, "rb") as f:
        entete = f.read(20)
    assert entete[18:20] == b"\x02\x02"


def test_fin_p3_correction_wal_sans_fichiers_voisins(instance: Instance) -> None:
    monter_ecarts(instance)
    instance.ligne("2026-11-10", ts="2026-11-10T10:00:00+01:00", type="carte",
                   board="campagne", carte="c1", statut="prise")  # fmt: skip
    instance.regler("tracabilite.rejeu.tenu", str(instance.empire / "etat" / "t.json"))
    for board in ("campagne", "autre"):
        passer_en_wal(instance, board)
    dossier = instance.hermes / "kanban" / "boards" / "campagne"
    assert sorted(os.listdir(dossier)) == ["kanban.db"]
    avant = releve(instance.hermes)
    t = module()
    rapport = t.ecarts(instance.reglages)
    assert releve(instance.hermes) == avant
    etat = t.calculer_etat(instance.reglages)
    assert releve(instance.hermes) == avant
    t.tenir(instance.reglages)
    t.rejouer(instance.reglages)
    assert releve(instance.hermes) == avant
    assert sorted(os.listdir(dossier)) == ["kanban.db"]
    assert {"board": "campagne", "carte": "c3"} in rapport["cartes_sans_exigence"]
    assert etat["cartes"]["campagne"]["c4"]["statut"] == "archived"


def test_fin_p3_correction_wal_base_vivante_intacte(instance: Instance) -> None:
    monter_ecarts(instance)
    passer_en_wal(instance, "campagne")
    chemin = instance.hermes / "kanban" / "boards" / "campagne" / "kanban.db"
    vivante = sqlite3.connect(chemin)
    try:
        vivante.execute("PRAGMA wal_autocheckpoint=0")
        vivante.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_by, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("c9", "Au journal seul, rien de cité", None, "default", "todo",
             "default", T0),
        )  # fmt: skip
        vivante.commit()
        voisins = {chemin.name + "-wal", chemin.name + "-shm"}
        assert voisins <= set(os.listdir(chemin.parent))
        avant = releve(instance.hermes)
        t = module()
        rapport = t.ecarts(instance.reglages)
        etat = t.calculer_etat(instance.reglages)
        assert releve(instance.hermes) == avant
        assert {"board": "campagne", "carte": "c9"} in rapport["cartes_sans_exigence"]
        assert etat["cartes"]["campagne"]["c9"]["statut"] == "todo"
    finally:
        vivante.close()

"""Intégration de la vague 1 de la fin : le cas semblable du bloquant de P3.

La routine d'échantillonnage (`controle/routine.py`) ouvrait la `kanban.db` du Tableau là où
elle est, en `mode=ro`. En WAL, SQLite fait alors naître les fichiers `-wal` et `-shm` à côté
de la base, sous `chemins.hermes`. Elle la lit désormais par une copie, dans un dossier
temporaire hors de `chemins.hermes`, comme `controle/generaux_echanges.py`.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from empire_harnais.controle import routine
from empire_harnais.controle._commun import RefusControle

from .aides import ecrire_kanban


def _base_wal(dossier: Path, cartes: list[dict]) -> Path:
    """Une `kanban.db` synthétique en WAL, fermée proprement : ni `-wal` ni `-shm`."""
    dossier.mkdir(parents=True)
    chemin = dossier / "kanban.db"
    ecrire_kanban(chemin, cartes)
    con = sqlite3.connect(chemin)
    try:
        assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    finally:
        con.close()
    return chemin


def _etat(dossier: Path) -> dict[str, tuple[int, int]]:
    return {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in dossier.iterdir()}


def _carte(ident: str) -> dict:
    return {"id": ident, "body": f"corps {ident}", "assignee": "general_a"}


def test_integ_fin_la_lecture_ne_cree_rien_a_cote_de_la_base(tmp_path):
    base = _base_wal(tmp_path / "hermes", [_carte("t_1"), _carte("t_2")])
    avant = _etat(base.parent)
    cartes = routine.lire_cartes(base, dict(routine.CURSEUR_VIDE), 200)
    assert [c["id"] for c in cartes] == ["t_1", "t_2"]
    assert _etat(base.parent) == avant


def test_integ_fin_une_ecriture_encore_dans_le_wal_est_lue(tmp_path):
    base = _base_wal(tmp_path / "hermes", [_carte("t_1")])
    ecrivain = sqlite3.connect(base)
    try:
        ecrivain.execute("PRAGMA wal_autocheckpoint=0")
        ecrivain.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_by, created_at, "
            "completed_at, workspace_path, result) "
            "VALUES ('t_2', 'x', 'corps', 'general_a', 'done', 'x', 1, 1900000000, '', '')"
        )
        ecrivain.commit()
        noms = sorted(p.name for p in base.parent.iterdir())
        assert noms == ["kanban.db", "kanban.db-shm", "kanban.db-wal"]
        octets = base.read_bytes()
        cartes = routine.lire_cartes(base, dict(routine.CURSEUR_VIDE), 200)
        assert [c["id"] for c in cartes] == ["t_1", "t_2"]
        assert sorted(p.name for p in base.parent.iterdir()) == noms
        assert base.read_bytes() == octets
    finally:
        ecrivain.close()


def test_integ_fin_une_base_absente_reste_refusee_et_nommee(tmp_path):
    with pytest.raises(RefusControle, match="base introuvable"):
        routine.lire_cartes(tmp_path / "absente.db", dict(routine.CURSEUR_VIDE), 200)


def test_integ_fin_un_dossier_temporaire_sous_hermes_est_refuse(tmp_path, monkeypatch):
    base = _base_wal(tmp_path / "hermes", [_carte("t_1")])
    monkeypatch.setattr(routine.tempfile, "tempdir", str(tmp_path / "hermes"))
    with pytest.raises(RefusControle, match="chemins.hermes"):
        routine.lire_cartes(
            base, dict(routine.CURSEUR_VIDE), 200, hermes=tmp_path / "hermes"
        )

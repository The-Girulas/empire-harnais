"""J3, C4-1 à C4-3 : les heures, la raison de fin et la routine d'une session de cron (R50).

Spécification : `[source privée]` du dépôt de la campagne. `sessions_cron` garde
sa signature et ses clés d'A4-9 ; chaque session porte en plus `debut`, `fin`, `duree_s`,
`raison_fin` et `routine`. La routine se tire par les deux voies de Hermes v0.22.5 :
l'identifiant ancien `cron_<routine>_<AAAAMMJJ>_<HHMMSS>` (hermes_state_keys.py:17, :55-58) et
la ligne de `session_admissions` du principal `cron-owner`, `request_id = cron:<routine>:<exécution>`
(hermes_state_keys.py:15-22, :36-52 ; hermes_state_common.py:591-614).

Les bases sont synthétiques, sous `tmp_path`, au schéma de Hermes réduit. Un autorisateur
SQLite posé sur chaque connexion refuse toute colonne hors des dix de `sessions` et des trois
de `session_admissions` (C4-3). Aucun test ne lit une base de production.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from empire_harnais.evaluateur.cron import sessions_cron

SCHEMA_SESSIONS = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    model TEXT,
    system_prompt TEXT,
    started_at REAL NOT NULL,
    ended_at REAL,
    end_reason TEXT,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    cache_write_tokens INTEGER DEFAULT 0,
    estimated_cost_usd REAL,
    title TEXT
);
CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT);
"""
SCHEMA_ADMISSIONS = """
CREATE TABLE session_admissions (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_id TEXT NOT NULL UNIQUE,
    request_id TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    target_session_id TEXT NOT NULL,
    lineage_json TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
"""
CONTENU = "CONTENU-CRON-h4w8 ni prompt, ni titre, ni charge"
LUES = {
    "sessions": {
        "id", "source", "model", "input_tokens", "output_tokens", "cache_read_tokens",
        "cache_write_tokens", "started_at", "ended_at", "end_reason",
    },
    "session_admissions": {"principal_id", "request_id", "target_session_id"},
}  # fmt: skip
SYSTEME = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_temp_schema"}

T0 = 1795248000.0  # 2026-11-21T08:00:00Z


def local(graine: str) -> str:
    return "local-" + hashlib.sha256(graine.encode()).hexdigest()


ANCIENNE = "cron_a1b2c3d4e5f6_20261121_080000"
DIGEST = "cron_daily_digest_20261121_090000"
EN_COURS = "cron_a1b2c3d4e5f6_20261121_100000"
A_REBOURS = "cron_a1b2c3d4e5f6_20261121_110000"
LIBRE = "cron_a1b2c3d4e5f6_20261121_120000"
UNIFIEE = local("unifiee")
AMBIGUE = local("ambigue")
AUTRE = local("autre")
ORPHELINE = local("orpheline")

# id, début, fin, raison de fin
SESSIONS = (
    (ANCIENNE, T0, T0 + 42.5, "cron_complete"),
    (DIGEST, T0 + 3600, T0 + 3601.25, "cron_incomplete_no_output"),
    (EN_COURS, T0 + 7200, None, None),
    (A_REBOURS, T0 + 10800, T0 + 10790, "cron_complete"),
    (LIBRE, T0 + 14400, T0 + 14410, CONTENU),
    (UNIFIEE, T0 + 18000, T0 + 18030, "cron_complete"),
    (AMBIGUE, T0 + 18100, T0 + 18110, "cron_complete"),
    (AUTRE, T0 + 18200, T0 + 18210, "cron_complete"),
    (ORPHELINE, T0 + 18300, T0 + 18310, "cron_complete"),
)
ADMISSIONS = (
    ("cron:5ee5ee5ee5ee:exec1", "cron-owner", UNIFIEE),
    ("cron:a:b:c", "cron-owner", AMBIGUE),
    ("cron:5ee5ee5ee5ee:exec2", "un-autre", AUTRE),
)


def base(chemin: Path, *, avec_admissions: bool = True) -> Path:
    con = sqlite3.connect(chemin)
    try:
        con.executescript(
            SCHEMA_SESSIONS + (SCHEMA_ADMISSIONS if avec_admissions else "")
        )
        for sid, debut, fin, raison in SESSIONS:
            con.execute(
                "INSERT INTO sessions (id, source, model, system_prompt, started_at, ended_at, "
                "end_reason, input_tokens, output_tokens, cache_read_tokens, "
                "cache_write_tokens, estimated_cost_usd, title) "
                "VALUES (?, 'cron', 'z-ai/glm-5.3-flash', ?, ?, ?, ?, 100, 10, 0, 0, 9.0, ?)",
                (sid, CONTENU, debut, fin, raison, CONTENU),
            )
            con.execute(
                "INSERT INTO messages (session_id, content) VALUES (?, ?)",
                (sid, CONTENU),
            )
        if avec_admissions:
            for numero, (requete, principal, cible) in enumerate(ADMISSIONS, start=1):
                con.execute(
                    "INSERT INTO session_admissions (admission_id, request_id, principal_id, "
                    "target_session_id, lineage_json, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                    (f"adm-{numero}", requete, principal, cible, CONTENU, CONTENU),
                )
        con.commit()
    finally:
        con.close()
    return chemin


class Lectures:
    """Note chaque colonne lue ; refuse toute colonne hors de C4-3."""

    def __init__(self) -> None:
        self.vues: set[tuple[str, str]] = set()
        self.refus: list[tuple[str, str]] = []

    def __call__(self, action, arg1, arg2, nom_base, declencheur):  # noqa: ARG002
        if action != sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK
        table, colonne = arg1 or "", arg2 or ""
        if table in SYSTEME:
            return sqlite3.SQLITE_OK
        permises = LUES.get(table)
        if permises is not None and (colonne in permises or colonne == ""):
            self.vues.add((table, colonne))
            return sqlite3.SQLITE_OK
        self.refus.append((table, colonne))
        return sqlite3.SQLITE_DENY


def surveiller(monkeypatch) -> Lectures:
    """Pose l'autorisateur sur toute connexion ouverte ensuite par `sqlite3.connect` : à appeler
    une fois la base bâtie."""
    surveillance = Lectures()
    vrai = sqlite3.connect

    def connect(*args, **kwargs):
        con = vrai(*args, **kwargs)
        con.set_authorizer(surveillance)
        return con

    monkeypatch.setattr(sqlite3, "connect", connect)
    return surveillance


def par_id(lignes: list[dict]) -> dict[str, dict]:
    return {ligne["id"]: ligne for ligne in lignes}


def test_c4_1_debut_fin_et_duree_d_une_session_finie(tmp_path):
    """C4-1 : `debut` et `fin` en ISO 8601 UTC à la seconde, `duree_s` au millième."""
    s = par_id(sessions_cron(base(tmp_path / "state.db")))
    ancienne = s[ANCIENNE]
    assert ancienne["debut"] == "2026-11-21T08:00:00+00:00"
    assert ancienne["fin"] == "2026-11-21T08:00:42+00:00"
    assert ancienne["duree_s"] == 42.5
    assert s[DIGEST]["duree_s"] == 1.25
    # les clés d'A4-9 restent
    for cle in ("id", "modele", "input_tokens", "output_tokens", "cache_read_tokens",
                "cache_write_tokens"):  # fmt: skip
        assert cle in ancienne


def test_c4_1_sans_fin_ou_fin_anterieure_ni_fin_ni_duree(tmp_path):
    """C4-1 : `ended_at` nul, ou antérieur à `started_at` : ni `fin` ni `duree_s`, `debut` reste."""
    s = par_id(sessions_cron(base(tmp_path / "state.db")))
    for sid in (EN_COURS, A_REBOURS):
        assert s[sid]["debut"]
        assert "fin" not in s[sid] and "duree_s" not in s[sid], sid


def test_c4_1_raison_de_fin_recopiee_seulement_a_la_forme_d_un_identifiant(tmp_path):
    """C4-1 : `raison_fin` recopiée si elle a la forme `[a-z0-9_]{1,64}` ; absente sinon."""
    s = par_id(sessions_cron(base(tmp_path / "state.db")))
    assert s[ANCIENNE]["raison_fin"] == "cron_complete"
    assert s[DIGEST]["raison_fin"] == "cron_incomplete_no_output"
    assert "raison_fin" not in s[EN_COURS]
    assert "raison_fin" not in s[LIBRE]


def test_c4_2_routine_par_l_identifiant_ancien(tmp_path):
    """C4-2 : `cron_<routine>_<AAAAMMJJ>_<HHMMSS>`, au motif de Hermes `^cron_(.+)_\\d{8}_\\d{6}$`."""
    s = par_id(sessions_cron(base(tmp_path / "state.db")))
    assert s[ANCIENNE]["routine"] == "a1b2c3d4e5f6"
    assert s[DIGEST]["routine"] == "daily_digest"


def test_c4_2_routine_par_la_voie_unifiee_et_ses_refus(tmp_path):
    """C4-2 : la ligne `cron-owner` de `session_admissions` donne la routine ; un `request_id`
    à plusieurs `:`, un autre principal ou aucune ligne la laissent absente."""
    s = par_id(sessions_cron(base(tmp_path / "state.db")))
    assert s[UNIFIEE]["routine"] == "5ee5ee5ee5ee"
    for sid in (AMBIGUE, AUTRE, ORPHELINE):
        assert "routine" not in s[sid], sid


def test_c4_2_base_sans_table_des_admissions(tmp_path):
    """C4-2 : sans `session_admissions`, la seule voie ancienne, sans erreur."""
    s = par_id(sessions_cron(base(tmp_path / "state.db", avec_admissions=False)))
    assert len(s) == len(SESSIONS)
    assert s[ANCIENNE]["routine"] == "a1b2c3d4e5f6"
    assert "routine" not in s[UNIFIEE]


def test_c4_3_seules_les_colonnes_permises_sont_lues(tmp_path, monkeypatch):
    """C4-3 : dix colonnes de `sessions`, trois de `session_admissions`, rien d'autre ; les
    heures, la raison et la ligne d'admission sont bien lues."""
    db = base(tmp_path / "state.db")
    lectures = surveiller(monkeypatch)
    lignes = sessions_cron(db)
    assert lectures.refus == []
    for vue in (
        ("sessions", "started_at"),
        ("sessions", "ended_at"),
        ("sessions", "end_reason"),
        ("session_admissions", "request_id"),
        ("session_admissions", "target_session_id"),
    ):
        assert vue in lectures.vues, vue
    assert par_id(lignes)[UNIFIEE]["routine"] == "5ee5ee5ee5ee"


def test_c4_3_aucun_contenu_ne_sort_et_la_base_n_est_pas_ecrite(tmp_path):
    """C4-3 : ni prompt, ni titre, ni messages, ni `payload_json` ; l'empreinte ne bouge pas."""
    db = base(tmp_path / "state.db")
    avant = hashlib.sha256(db.read_bytes()).hexdigest()
    lignes = sessions_cron(db)
    assert CONTENU not in json.dumps(lignes, default=str)
    assert hashlib.sha256(db.read_bytes()).hexdigest() == avant


def test_c4_3_une_base_absente_n_est_pas_creee(tmp_path):
    """C4-3 : une base absente lève FileNotFoundError et n'est pas créée (A4-9, gardé)."""
    absente = tmp_path / "absente" / "state.db"
    with pytest.raises(FileNotFoundError):
        sessions_cron(absente)
    assert not absente.exists()

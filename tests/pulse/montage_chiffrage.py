"""Montage des tests de C4 (J3, R50) : des state.db synthétiques, un catalogue réduit, un
autorisateur SQLite.

Spécification : `[source privée]` du dépôt de la campagne.

Le schéma suit Hermes v0.22.5 installé, réduit : `sessions` (hermes_state_common.py:461-529),
`messages` (:531) et `session_admissions` (:591-614). Les colonnes de contenu portent la marque
CONTENU, qui ne doit jamais sortir. L'autorisateur, posé sur chaque connexion ouverte par
`sqlite3.connect`, refuse toute colonne hors de la liste de C4-3 : une requête qui en lirait une
autre échoue, quelle que soit la façon dont le code ouvre la base.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

SCHEMA = """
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
    reasoning_tokens INTEGER DEFAULT 0,
    estimated_cost_usd REAL,
    actual_cost_usd REAL,
    title TEXT
);
CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT);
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
CONTENU = "CONTENU-SESSION-q7x3 le prompt, le titre et la charge ne sortent jamais"

# C4-3 : les seules colonnes lues.
LUES = {
    "sessions": {
        "id", "source", "model", "input_tokens", "output_tokens", "cache_read_tokens",
        "cache_write_tokens", "started_at", "ended_at", "end_reason",
    },
    "session_admissions": {"principal_id", "request_id", "target_session_id"},
}  # fmt: skip
SYSTEME = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_temp_schema"}

PRINCIPAL_CRON = "cron-owner"  # hermes_state_keys.py:15
GLM = "z-ai/glm-5.3-flash"
INCONNU = "inconnu/modele"
PRIX = {GLM: {"entree": 0.10, "cache_lu": 0.01, "sortie": 0.50}}

# Le samedi 21/11/2026, 00:00:00 UTC ; la fenêtre d'une journée.
T0 = 1795219200.0
DEPUIS = datetime(2026, 11, 21, tzinfo=timezone.utc)
JUSQU_A = DEPUIS + timedelta(days=1)


def local(graine: str) -> str:
    """Un identifiant de session de la voie unifiée (hermes_state_keys.py:71-74)."""
    return "local-" + hashlib.sha256(graine.encode()).hexdigest()


# ---------------------------------------------------------------- les routines du scénario

VEILLE = "a1b2c3d4e5f6"  # default, interval 360 min, actif : quatre tirs normaux
DOUBLE = "0f0f0f0f0f0f"  # default, cron, actif : deux tirs à 7 s d'écart
CHEV = "c0ffee000001"  # default, cron, actif : deux tirs qui se chevauchent
PAUSE = "e1e1e1e1e1e1"  # default, interval 60, en pause : aucun tir, aucun signal
RARE = "9d9d9d9d9d9d"  # default, interval d'une semaine : fenêtre trop courte
SCRIPT = "5c5c5c5c5c5c"  # default, sans agent : non chiffré
RELEVE = "5ee5ee5ee5ee"  # poste, à garde, interval 30 : un tir sans sortie
MUETTE = "7a7a7a7a7a7a"  # poste, interval 60, actif : aucun tir
JURISTE = "1d1d1d1d1d1d"  # juriste, interval 60, actif : base absente


def ident(profil: str, routine: str) -> str:
    return f"cron_hermes:{profil}:{routine}"


S_V0 = f"cron_{VEILLE}_20261120_230000"  # la veille au soir : hors de la fenêtre
S_V1 = f"cron_{VEILLE}_20261121_020000"
S_V2 = f"cron_{VEILLE}_20261121_080000"
S_V3 = local("v3")
S_V4 = local("v4")
S_D1 = local("d1")
S_D2 = local("d2")
S_C1 = f"cron_{CHEV}_20261121_100000"
S_C2 = f"cron_{CHEV}_20261121_100200"
S_ORPHELINE = "cron_abcabcabcabc_20261121_120000"  # routine absente du catalogue
S_AMBIGUE = local("ambigue")  # request_id à deux « : » après « cron: »
S_AUTRE = local("autre")  # admission d'un autre principal
S_CLI = "20261121_010000_ab12cd"  # source cli : jamais un tir
S_R1 = f"cron_{RELEVE}_20261121_060000"
S_R2 = f"cron_{RELEVE}_20261121_063000"

# id, source, modèle, début, fin, raison de fin, entrée, sortie, cache lu, cache écrit
SESSIONS_DEFAULT = (
    (S_V0, "cron", GLM, T0 - 3600, T0 - 3570, "cron_complete", 1200, 340, 800, 0),
    (S_V1, "cron", GLM, T0 + 7200, T0 + 7230, "cron_complete", 1200, 340, 800, 0),
    (S_V2, "cron", GLM, T0 + 28800, T0 + 28840, "cron_complete", 1200, 340, 800, 0),
    (S_V3, "cron", GLM, T0 + 50400, T0 + 50450, "cron_complete", 1200, 340, 800, 0),
    (S_V4, "cron", GLM, T0 + 72000, T0 + 72060, "cron_complete", 1200, 340, 800, 0),
    (S_D1, "cron", GLM, T0 + 32400, T0 + 32405, "cron_complete", 1000, 100, 0, 0),
    (S_D2, "cron", INCONNU, T0 + 32407, T0 + 32427, "cron_complete", 1000, 100, 0, 0),
    (S_C1, "cron", GLM, T0 + 36000, T0 + 36300, "cron_complete", 100, 10, 0, 0),
    (S_C2, "cron", GLM, T0 + 36120, T0 + 36360, "cron_complete", 100, 10, 0, 0),
    (S_ORPHELINE, "cron", GLM, T0 + 43200, T0 + 43205, "cron_complete", 10, 10, 0, 0),
    (S_AMBIGUE, "cron", GLM, T0 + 44000, T0 + 44005, "cron_complete", 10, 10, 0, 0),
    (S_AUTRE, "cron", GLM, T0 + 45000, T0 + 45005, "cron_complete", 10, 10, 0, 0),
    (S_CLI, "cli", GLM, T0 + 3600, T0 + 3700, None, 5000, 900, 0, 0),
)
# request_id, principal_id, target_session_id
ADMISSIONS_DEFAULT = (
    (f"cron:{VEILLE}:e3", PRINCIPAL_CRON, S_V3),
    (f"cron:{VEILLE}:e4", PRINCIPAL_CRON, S_V4),
    (f"cron:{DOUBLE}:x1", PRINCIPAL_CRON, S_D1),
    (f"cron:{DOUBLE}:x2", PRINCIPAL_CRON, S_D2),
    ("cron:a:b:c", PRINCIPAL_CRON, S_AMBIGUE),
    (f"cron:{VEILLE}:z9", "un-autre", S_AUTRE),
)
SESSIONS_POSTE = (
    (
        S_R1,
        "cron",
        GLM,
        T0 + 21600,
        T0 + 21612,
        "cron_incomplete_no_output",
        500,
        0,
        0,
        0,
    ),
    (S_R2, "cron", GLM, T0 + 23400, T0 + 23415, "cron_complete", 500, 50, 0, 0),
)

# Les coûts à la main, par la formule d'A4-8 et PRIX.
COUT_VEILLE_UN = 0.000298  # 1200 × 0,10 + 340 × 0,50 + 800 × 0,01, par million
COUT_D1 = 0.00015
COUT_C = 0.000015
COUT_PETIT = 0.000006
COUT_R1 = 0.00005
COUT_R2 = 0.000075


def base_state(
    chemin: Path,
    sessions: tuple = (),
    admissions: tuple = (),
    *,
    avec_admissions: bool = True,
) -> Path:
    """Une state.db synthétique ; `avec_admissions=False` : une base sans `session_admissions`."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    schema = SCHEMA
    if not avec_admissions:
        schema = schema.split("CREATE TABLE session_admissions")[0]
    con = sqlite3.connect(chemin)
    try:
        con.executescript(schema)
        for (
            sid,
            source,
            modele,
            debut,
            fin,
            raison,
            entree,
            sortie,
            lu,
            ecrit,
        ) in sessions:
            con.execute(
                "INSERT INTO sessions (id, source, model, system_prompt, started_at, ended_at, "
                "end_reason, input_tokens, output_tokens, cache_read_tokens, "
                "cache_write_tokens, reasoning_tokens, estimated_cost_usd, actual_cost_usd, "
                "title) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 77, 99.0, 98.0, ?)",
                (sid, source, modele, CONTENU, debut, fin, raison, entree, sortie, lu, ecrit,
                 CONTENU),
            )  # fmt: skip
            con.execute(
                "INSERT INTO messages (session_id, content) VALUES (?, ?)",
                (sid, CONTENU),
            )
        for numero, (requete, principal, cible) in enumerate(admissions, start=1):
            con.execute(
                "INSERT INTO session_admissions (admission_id, request_id, principal_id, "
                "target_session_id, lineage_json, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                (f"adm-{numero}", requete, principal, cible, CONTENU, CONTENU),
            )
        con.commit()
    finally:
        con.close()
    return chemin


def table_prix(dossier: Path) -> Path:
    fichier = dossier / "prix.yaml"
    fichier.write_text(yaml.safe_dump({"prix": PRIX}), encoding="utf-8")
    return fichier


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


# ---------------------------------------------------------------- le catalogue réduit


def routine(
    profil: str,
    rid: str,
    *,
    etat: str = "actif",
    appel: str = "oui",
    planification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Une entrée `cron_hermes` à la forme du catalogue (pulse/src_cron.py), avec C4-4."""
    return {
        "id": ident(profil, rid),
        "categorie": "cron_hermes",
        "profil": profil,
        "nom": rid,
        "cadence": "?",
        "lance": "agent",
        "appel_modele": appel,
        "modele": None,
        "garde": None,
        "etat": etat,
        "sans_agent": appel == "non",
        "livraison": "local",
        "scripts": [],
        "preuve": f"cron/jobs.json, routine {rid}",
        "au_releve": True,
        "planification": planification,
    }


def autre(categorie: str, nom: str) -> dict[str, Any]:
    return {
        "id": f"{categorie}:{nom}",
        "categorie": categorie,
        "profil": None,
        "nom": nom,
        "cadence": "*/5 * * * *",
        "lance": nom,
        "appel_modele": "non",
        "modele": None,
        "garde": None,
        "etat": "actif",
        "scripts": [],
        "preuve": "relevé",
        "au_releve": True,
    }


def interval(minutes: int) -> dict[str, Any]:
    return {"genre": "interval", "minutes": minutes}


def cron(expr: str) -> dict[str, Any]:
    return {"genre": "cron", "expr": expr}


def catalogue_scenario() -> dict[str, Any]:
    return {
        "version": 1,
        "declencheurs": [
            routine("default", VEILLE, planification=interval(360)),
            routine("default", DOUBLE, planification=cron("0 9 * * *")),
            routine("default", CHEV, planification=cron("0 10 * * *")),
            routine("default", PAUSE, etat="en_pause", planification=interval(60)),
            routine("default", RARE, planification=interval(10080)),
            routine("default", SCRIPT, appel="non", planification=interval(15)),
            routine("poste", RELEVE, appel="si_garde", planification=interval(30)),
            routine("poste", MUETTE, planification=interval(60)),
            routine("juriste", JURISTE, planification=interval(60)),
            autre("crontab", "mail_watch.py"),
            autre("launchagents", "ai.hermes.gateway"),
        ],
    }


def bases_scenario(dossier: Path) -> dict[str, Path]:
    """default et poste ont leur base ; celle de juriste est absente."""
    return {
        "default": base_state(
            dossier / "default" / "state.db", SESSIONS_DEFAULT, ADMISSIONS_DEFAULT
        ),
        "poste": base_state(dossier / "poste" / "state.db", SESSIONS_POSTE),
        "juriste": dossier / "juriste" / "state.db",
    }


# ---------------------------------------------------------------- l'autorisateur


class Lectures:
    """L'autorisateur SQLite de C4-3 : il note chaque colonne lue et refuse les autres."""

    def __init__(self) -> None:
        self.vues: set[tuple[str, str]] = set()
        self.refus: list[tuple[str, str]] = []

    def __call__(self, action, arg1, arg2, base, declencheur):  # noqa: ARG002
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
    """Pose l'autorisateur sur toute connexion ouverte par `sqlite3.connect` pendant le test."""
    lectures = Lectures()
    vrai = sqlite3.connect

    def connect(*args, **kwargs):
        con = vrai(*args, **kwargs)
        con.set_authorizer(lectures)
        return con

    monkeypatch.setattr(sqlite3, "connect", connect)
    return lectures

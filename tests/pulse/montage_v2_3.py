"""Montage des tests de V2-3 : Pulse, le coût par général.

Spécification : `[source privée]` du dépôt de la campagne. Un arbre Hermes
synthétique sous `tmp_path`, aux tables du code installé :
- `session_model_usage` : hermes_state_schema.py:78-98 ;
- `executions` : cron/executions.py:60-90 ;
- `usage_audit.jsonl` : cron/scheduler.py:2537-2556.
Les noms de l'instance sont neutres : `chef` pour l'orchestrateur, `verif` pour le Contrôleur.
Aucune base de production n'est lue ; rien ne lance hermes ni n'ouvre le réseau.

Le jeu de référence, fenêtre du jour [DEPUIS, JUSQU_A) :
- juriste : base 0,30 + 0,05 (auxiliaire en session, statut nul) + 0,40 + 0,00 (inclus) ;
  s-j3 au coût inconnu ; flux hors session 0,02 ; total 0,77, un sans coût ;
- verif (le Contrôleur) : base 0,20 ;
- default : aucune base, une ligne hors session sans coût.
Sur la semaine [JUSQU_A - 7 j, JUSQU_A), juriste ajoute s-j5 (0,10) et une ligne hors session
de la veille (1,00) : 1,87.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

DEPUIS = datetime(2026, 11, 20, tzinfo=UTC)
JUSQU_A = datetime(2026, 11, 21, tzinfo=UTC)
SEMAINE = JUSQU_A - timedelta(days=7)

ORCHESTRATEUR = "chef"
CONTROLEUR = "verif"

DDL_SESSIONS = (
    "CREATE TABLE sessions (id TEXT PRIMARY KEY, title TEXT, system_prompt TEXT, "
    "started_at REAL)"
)
# hermes_state_schema.py:78-98, sans la référence à sessions.
DDL_USAGE = """CREATE TABLE session_model_usage (
    session_id TEXT NOT NULL,
    model TEXT NOT NULL,
    billing_provider TEXT NOT NULL DEFAULT '',
    billing_base_url TEXT NOT NULL DEFAULT '',
    billing_mode TEXT NOT NULL DEFAULT '',
    task TEXT NOT NULL DEFAULT '',
    api_call_count INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    reasoning_tokens INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL NOT NULL DEFAULT 0,
    actual_cost_usd REAL NOT NULL DEFAULT 0,
    cost_status TEXT,
    cost_source TEXT,
    first_seen REAL,
    last_seen REAL,
    PRIMARY KEY (session_id, model, billing_provider, billing_base_url, billing_mode, task)
)"""
# cron/executions.py:60-90, colonnes ajoutées comprises.
DDL_EXECUTIONS = """CREATE TABLE executions (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    source TEXT NOT NULL,
    process_id TEXT NOT NULL,
    pid INTEGER NOT NULL,
    process_started_at INTEGER,
    status TEXT NOT NULL CHECK(status IN
      ('claimed','running','completed','failed','unknown')),
    handoff_pending INTEGER NOT NULL DEFAULT 0,
    handoff_started_at REAL,
    claimed_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    error TEXT,
    delivery_outcome TEXT,
    scheduled_instant TEXT,
    progress_at TEXT
)"""

CANARI_TITRE = "CANARI-TITRE-SESSION"
CANARI_INVITE = "CANARI-INVITE-SYSTEME"
CANARI_ERREUR_EXEC = "CANARI-ERREUR-EXEC"
CANARI_ERREUR_AUDIT = "CANARI-ERREUR-AUDIT"
CANARI_CIBLE = "discord:CANARI-CIBLE"


def epoch(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


# (session, modèle, fournisseur, tâche, appels, entrée, sortie, cache lu, cache écrit,
#  raisonnement, estimé, réel, statut, premier, dernier)
U_J1 = ("s-j1", "meta/muse-ember", "openrouter", "", 3, 1000, 200, 0, 0, 0,
        0.30, 0.0, "estimated", "2026-11-20T10:00:00+00:00", "2026-11-20T10:05:00+00:00")  # fmt: skip
U_J1A = ("s-j1", "meta/muse-ember", "openrouter", "compression", 1, 500, 50, 0, 0, 0,
         0.05, 0.0, None, "2026-11-20T10:01:00+00:00", "2026-11-20T10:02:00+00:00")  # fmt: skip
U_J2 = ("s-j2", "x/modele-b", "fournisseur-b", "", 2, 300, 100, 0, 0, 0,
        0.0, 0.40, "actual", "2026-11-20T11:00:00+00:00", "2026-11-20T11:10:00+00:00")  # fmt: skip
U_J3 = ("s-j3", "x/modele-c", "fournisseur-c", "", 1, 10, 10, 0, 0, 0,
        0.0, 0.0, "unknown", "2026-11-20T12:00:00+00:00", "2026-11-20T12:01:00+00:00")  # fmt: skip
U_J4 = ("s-j4", "x/modele-d", "fournisseur-d", "", 1, 20, 5, 0, 0, 0,
        0.0, 0.0, "included", "2026-11-20T13:00:00+00:00", "2026-11-20T13:01:00+00:00")  # fmt: skip
U_J5 = ("s-j5", "meta/muse-ember", "openrouter", "", 1, 100, 10, 0, 0, 0,
        0.10, 0.0, "estimated", "2026-11-19T10:00:00+00:00", "2026-11-19T10:01:00+00:00")  # fmt: skip
U_V1 = ("s-v1", "x/modele-b", "fournisseur-b", "", 2, 100, 20, 0, 0, 0,
        0.0, 0.20, "actual", "2026-11-20T15:00:00+00:00", "2026-11-20T15:05:00+00:00")  # fmt: skip
USAGES_JURISTE = (U_J1, U_J1A, U_J2, U_J3, U_J4, U_J5)
USAGES_VERIF = (U_V1,)

# (id, routine, statut, réclamée, commencée, finie, livraison, erreur)
E1 = ("e-1", "r1", "completed", "2026-11-20T09:00:00+01:00", "2026-11-20T09:00:01+01:00",
      "2026-11-20T09:01:00+01:00", "delivered", None)  # fmt: skip
E2 = ("e-2", "r1", "failed", "2026-11-20T10:00:00+01:00", None, "2026-11-20T10:00:30+01:00",
      "envoi raté: discord 12", CANARI_ERREUR_EXEC)  # fmt: skip
E3 = ("e-3", "r1", "completed", "2026-11-19T09:00:00+01:00", "2026-11-19T09:00:01+01:00",
      "2026-11-19T09:01:00+01:00", "delivered", None)  # fmt: skip
EXECUTIONS_JURISTE = (E1, E2, E3)

A1 = {"ts": "2026-11-20T08:00:05.123Z", "job_id": "r1", "fire_id": "f1", "prompt_tokens": 100,
      "completion_tokens": 20, "total_tokens": 120, "response_silent": False,
      "deliver_target": CANARI_CIBLE, "model": "meta/muse-ember", "duration_ms": 1500,
      "error": None}  # fmt: skip
A2 = {"ts": "2026-11-20T09:00:05.000Z", "job_id": "r1", "fire_id": "f2", "prompt_tokens": 50,
      "completion_tokens": 5, "total_tokens": 55, "response_silent": True,
      "deliver_target": "local", "model": "meta/muse-ember", "duration_ms": 900,
      "error": CANARI_ERREUR_AUDIT}  # fmt: skip
A5 = {"ts": "2026-11-19T08:00:05.000Z", "job_id": "r1", "fire_id": "f0", "prompt_tokens": 7,
      "completion_tokens": 1, "total_tokens": 8, "response_silent": False,
      "deliver_target": "local", "model": "meta/muse-ember", "duration_ms": 100,
      "error": None}  # fmt: skip
# Ligne 3 : JSON faux ; ligne 4 : ts sans fuseau ; ligne 5 : hors de la fenêtre du jour.
AUDIT_JURISTE = (
    A1,
    A2,
    "{pas du json",
    {**A1, "fire_id": "f9", "ts": "2026-11-20T09:30:00"},
    A5,
)


def _remplir_state(con: sqlite3.Connection, usages: tuple) -> None:
    for u in usages:
        con.execute(
            "INSERT OR IGNORE INTO sessions VALUES (?, ?, ?, ?)",
            (u[0], CANARI_TITRE, CANARI_INVITE, epoch(u[13])),
        )
        con.execute(
            "INSERT INTO session_model_usage (session_id, model, billing_provider, task, "
            "api_call_count, input_tokens, output_tokens, cache_read_tokens, "
            "cache_write_tokens, reasoning_tokens, estimated_cost_usd, actual_cost_usd, "
            "cost_status, first_seen, last_seen) VALUES "
            "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*u[:13], epoch(u[13]), epoch(u[14])),
        )


def base_state(
    chemin: Path, usages: tuple, *, wal: bool = False, sans_table: bool = False
) -> Path:
    """Une state.db : `sessions` (au titre et à l'invite canaris) et `session_model_usage`.
    `wal=True` : la base est en WAL, ses lignes de `session_model_usage` dans le `-wal` seul,
    sans `-shm` à côté (l'état d'une copie `cp -a` d'une base vivante)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    if not wal:
        con = sqlite3.connect(chemin)
        con.execute(DDL_SESSIONS)
        if not sans_table:
            con.execute(DDL_USAGE)
            _remplir_state(con, usages)
        con.commit()
        con.close()
        return chemin
    with tempfile.TemporaryDirectory(prefix="v23-wal-") as dossier:
        atelier = Path(dossier) / chemin.name
        con = sqlite3.connect(atelier)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA wal_autocheckpoint=0")
        con.execute(DDL_SESSIONS)
        con.execute(DDL_USAGE)
        con.commit()
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        _remplir_state(con, usages)
        con.commit()
        shutil.copyfile(atelier, chemin)
        shutil.copyfile(
            atelier.with_name(atelier.name + "-wal"),
            chemin.with_name(chemin.name + "-wal"),
        )
        con.close()
    return chemin


def base_executions(chemin: Path, executions: tuple) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    con.execute(DDL_EXECUTIONS)
    for ident, routine, statut, reclamee, debut, fin, livraison, erreur in executions:
        con.execute(
            "INSERT INTO executions (id, job_id, source, process_id, pid, status, "
            "claimed_at, started_at, finished_at, error, delivery_outcome) VALUES "
            "(?, ?, 'ticker', 'p', 1, ?, ?, ?, ?, ?, ?)",
            (ident, routine, statut, reclamee, debut, fin, erreur, livraison),
        )
    con.commit()
    con.close()
    return chemin


def audit(chemin: Path, lignes: tuple) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = "".join(
        (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)) + "\n"
        for x in lignes
    )
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def dossier_profil(hermes: Path, nom: str) -> Path:
    return hermes if nom == "default" else hermes / "profiles" / nom


def arbre(tmp_path: Path, *, wal: bool = False) -> Path:
    """default (aucune base), juriste (base, exécutions, audit), verif (base)."""
    hermes = tmp_path / "hermes"
    for nom in ("default", "juriste", CONTROLEUR):
        dossier = dossier_profil(hermes, nom)
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "config.yaml").write_text("model:\n  default: x\n", encoding="utf-8")
    juriste = dossier_profil(hermes, "juriste")
    base_state(juriste / "state.db", USAGES_JURISTE, wal=wal)
    base_executions(juriste / "cron" / "executions.db", EXECUTIONS_JURISTE)
    audit(juriste / "cron" / "usage_audit.jsonl", AUDIT_JURISTE)
    base_state(dossier_profil(hermes, CONTROLEUR) / "state.db", USAGES_VERIF)
    return hermes


def fichiers(dossier: Path) -> dict[str, str]:
    """Chaque fichier sous `dossier`, chemin relatif vers SHA-256."""
    return {
        str(p.relative_to(dossier)): sha256(p)
        for p in sorted(dossier.rglob("*"))
        if p.is_file()
    }


def reglages(tmp_path: Path, hermes: Path, **pulse: Any) -> dict[str, Any]:
    """Des réglages partiels, jamais validés par le schéma (les clés neuves n'y sont pas)."""
    (tmp_path / "Empire").mkdir(exist_ok=True)
    return {
        "chemins": {
            "hermes": str(hermes),
            "empire": str(tmp_path / "Empire"),
            "flux": str(tmp_path / "Empire" / "Flux"),
            "personnel": str(tmp_path / "Prive"),
        },
        "profils": {"orchestrateur": ORCHESTRATEUR, "controleur": CONTROLEUR},
        "commandes": {"hermes": ["hermes"]},
        "decision": {"scoring": "brier"},
        "long_cours": {"retours_conversion_notification": None},
        "pulse": {"profils": ["default", "juriste", CONTROLEUR], **pulse},
    }


def evenement(ts: str, type_: str, source: str, **champs: Any) -> dict[str, Any]:
    return {"ts": ts, "type": type_, "source": source, **champs}


EVENEMENTS: list[dict[str, Any]] = [
    # F1 : appel de la boucle principale, déjà dans la base : jamais au total.
    evenement(
        "2026-11-20T10:00:00+00:00",
        "appel_modele",
        "post_api_request",
        profil="juriste",
        carte="t_1",
        statut="ok",
        modele="meta/muse-ember",
        tokens_entree=1000,
        tokens_sortie=200,
        cout_usd=5.0,
    ),  # fmt: skip
    # F2 : le Contrôleur sur la carte t_1.
    evenement(
        "2026-11-20T15:00:00+00:00",
        "appel_modele",
        "post_api_request",
        profil=CONTROLEUR,
        carte="t_1",
        statut="ok",
        modele="x/modele-b",
        tokens_entree=100,
        tokens_sortie=20,
        cout_usd=0.07,
    ),  # fmt: skip
    # F3 : auxiliaire en session, déjà dans la base (fait 2) : jamais au total.
    evenement(
        "2026-11-20T10:01:00+00:00",
        "appel_auxiliaire",
        "post_auxiliary_call",
        profil="juriste",
        statut="session",
        outil="compression",
        modele="meta/muse-ember",
        tokens_entree=500,
        tokens_sortie=50,
        cout_usd=9.0,
    ),  # fmt: skip
    # F4 : auxiliaire hors session : au total.
    evenement(
        "2026-11-20T16:00:00+00:00",
        "appel_auxiliaire",
        "post_auxiliary_call",
        profil="juriste",
        statut="hors_session",
        outil="titre",
        modele="x/aux-1",
        tokens_entree=40,
        tokens_sortie=4,
        cout_usd=0.02,
    ),  # fmt: skip
    # F5 : auxiliaire hors session sans coût, profil default.
    evenement(
        "2026-11-20T17:00:00+00:00",
        "appel_auxiliaire",
        "post_auxiliary_call",
        profil="default",
        statut="hors_session",
        outil="curateur",
        modele="x/aux-1",
        tokens_entree=10,
        tokens_sortie=2,
    ),  # fmt: skip
    # F6, F7 : deux admissions du jour ; F8 : la veille.
    evenement(
        "2026-11-20T08:30:00+00:00",
        "admission",
        "post_gateway_admission",
        profil="juriste",
        statut="admis",
        outil="discord",
    ),  # fmt: skip
    evenement(
        "2026-11-20T09:30:00+00:00",
        "admission",
        "post_gateway_admission",
        profil="juriste",
        statut="admis",
        outil="discord",
    ),  # fmt: skip
    evenement(
        "2026-11-19T09:30:00+00:00",
        "admission",
        "post_gateway_admission",
        profil="juriste",
        statut="admis",
        outil="discord",
    ),  # fmt: skip
    # F9 : auxiliaire hors session de la veille : dans la semaine, hors du jour.
    evenement(
        "2026-11-19T16:00:00+00:00",
        "appel_auxiliaire",
        "post_auxiliary_call",
        profil="juriste",
        statut="hors_session",
        outil="titre",
        modele="x/aux-1",
        tokens_entree=40,
        tokens_sortie=4,
        cout_usd=1.0,
    ),  # fmt: skip
    # F10 : un appel sans coût sur la carte t_2.
    evenement(
        "2026-11-20T11:00:00+00:00",
        "appel_modele",
        "post_api_request",
        profil="juriste",
        carte="t_2",
        statut="ok",
        modele="x/inconnu",
        tokens_entree=1,
        tokens_sortie=1,
    ),  # fmt: skip
    # F11 : auxiliaire en session du Contrôleur sur t_1.
    evenement(
        "2026-11-20T15:01:00+00:00",
        "appel_auxiliaire",
        "post_auxiliary_call",
        profil=CONTROLEUR,
        carte="t_1",
        statut="session",
        outil="compression",
        modele="x/modele-b",
        tokens_entree=10,
        tokens_sortie=1,
        cout_usd=0.03,
    ),  # fmt: skip
]


def ecrire_flux(reglages_: dict[str, Any], evenements: list[dict[str, Any]]) -> None:
    from empire_harnais.flux.ecrire import ecrire

    for ev in evenements:
        ecrire(ev, reglages_)

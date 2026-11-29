"""Aides des tests de `empire cartes` (M3, vague A bis de J2) : réglages, bases, fichiers `show`.

Tout est synthétique, sous `tmp_path`. Les réglages sont l'exemple `empire.yaml` du harnais,
relu sans être écrit, dont chaque chemin vise le dossier du test, écrit dans un fichier que la
commande reçoit par `--config`. La base a les colonnes de Hermes v0.22.5
(`hermes_cli/kanban_db.py:776-933`, Hermes installé). Un fichier `show` a la forme de
`hermes kanban show <id> --json` (`hermes_cli/kanban.py:494-500` ;
`hermes_cli/kanban_output.py:16-26`) : `task`, `latest_summary`, `parents`, `children`,
`comments` (`author`, `body`, `created_at`), `events` et `runs` (dont `metadata`, une table).

Ce fichier n'importe pas `empire_harnais.cartes` : `lancer` l'importe à l'appel, pour que
chaque test soit rouge à part tant que le module manque. Un faux secret et une phrase témoin
se construisent à l'exécution.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import secrets
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE / "empire.yaml"
MODULE = RACINE / "src" / "empire_harnais" / "cartes"
DOC = RACINE / "docs" / "cartes.md"
INTERFACES = RACINE / "docs" / "INTERFACES.md"

# Les cinq actions de M3-1 et la sixième de l'arbitrage AB4.
ACTIONS = (
    "verdicts-banc",
    "aveugle-corps",
    "aveugle-departage",
    "plaidoyer-corps",
    "continuation",
    "historique-revues",
)
# Les comptes de la sortie standard de `verdicts-banc` (M3-2).
COMPTES = (
    "lues",
    "verdicts",
    "sans_verdict",
    "illisibles",
    "autres_versions",
    "ouvertes",
)

# Une valeur d'essai, pour que le code lise `profils.controleur` au lieu de la supposer.
CONTROLEUR = "controleur-essai"
GENERAL = "default-essai"
UTC = timezone.utc
T0 = 1_800_000_000


# ---------------------------------------------------------------- réglages


def avec(donnees: dict, cle: str, valeur: Any) -> dict:
    """Une copie des réglages où la clé pointée vaut `valeur`."""
    copie = copy.deepcopy(donnees)
    noeud = copie
    *tete, fin = cle.split(".")
    for partie in tete:
        noeud = noeud.setdefault(partie, {})
    noeud[fin] = valeur
    return copie


def hermes_de(racine: Path) -> Path:
    """Le `chemins.hermes` des réglages d'un test : un dossier sous `racine`."""
    return racine / "maison" / "hermes"


def reglages_exemple(racine: Path, surcharges: dict[str, Any] | None = None) -> dict:
    """L'exemple `empire.yaml`, chaque chemin sous `racine`, les motifs de secrets du socle."""
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    donnees.setdefault("secrets", {})
    donnees["secrets"]["motifs"] = list(config.SOCLE["secrets"]["motifs"])
    for cle in ("empire", "personnel", "banc_cache"):
        donnees = avec(donnees, f"chemins.{cle}", str(racine / "maison" / cle))
    donnees = avec(donnees, "chemins.hermes", str(hermes_de(racine)))
    donnees = avec(donnees, "profils.controleur", CONTROLEUR)
    for cle, valeur in (surcharges or {}).items():
        donnees = avec(donnees, cle, valeur)
    return donnees


def ecrire_config(
    racine: Path, surcharges: dict[str, Any] | None = None, nom: str = "empire.yaml"
) -> Path:
    """Le fichier de réglages d'un test, que la commande reçoit par `--config`."""
    chemin = racine / nom
    chemin.write_text(
        yaml.safe_dump(reglages_exemple(racine, surcharges), allow_unicode=True),
        encoding="utf-8",
    )
    return chemin


# ---------------------------------------------------------------- la commande


@dataclass(frozen=True)
class Sortie:
    code: int
    out: str
    err: str

    @property
    def texte(self) -> str:
        return self.out + self.err

    def json(self) -> Any:
        return json.loads(self.out)


def lancer(capsys, *argv: Any) -> Sortie:
    """Mène `empire cartes <argv>` par un analyseur neuf où `cartes.cli.register` pose `cartes`
    (M3-1). Le code est celui que rend `func`, ou celui d'une sortie d'argparse."""
    from empire_harnais.cartes import cli as cartes_cli

    analyseur = argparse.ArgumentParser(prog="empire")
    sous = analyseur.add_subparsers(dest="commande", required=True)
    cartes_cli.register(sous)
    capsys.readouterr()
    try:
        args = analyseur.parse_args(["cartes", *(str(a) for a in argv)])
        code = int(args.func(args) or 0)
    except SystemExit as fin:
        if fin.code is None:
            code = 0
        elif isinstance(fin.code, int):
            code = fin.code
        else:
            code = 2
    out, err = capsys.readouterr()
    return Sortie(code, out, err)


# ---------------------------------------------------------------- témoins


def faux_secret() -> str:
    """Un faux secret construit à l'exécution, à la forme du premier motif du socle."""
    return "-".join(["sk", "temoin", secrets.token_hex(12)])


def phrase_temoin() -> str:
    """Une phrase témoin construite à l'exécution, qu'aucun code ne connaît d'avance."""
    return " ".join(["phrase", "témoin", uuid.uuid4().hex])


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def textes(objet: Any) -> list[str]:
    """Toutes les chaînes d'un objet JSON, valeurs et clés, à toute profondeur."""
    if isinstance(objet, str):
        return [objet]
    if isinstance(objet, dict):
        return [t for k, v in objet.items() for t in (*textes(k), *textes(v))]
    if isinstance(objet, (list, tuple)):
        return [t for v in objet for t in textes(v)]
    return []


def cles(objet: Any) -> set[str]:
    """Toutes les clés des tables d'un objet JSON, à toute profondeur."""
    if isinstance(objet, dict):
        return set(objet) | {c for v in objet.values() for c in cles(v)}
    if isinstance(objet, (list, tuple)):
        return {c for v in objet for c in cles(v)}
    return set()


def formes_du_chemin(chemin: Path) -> set[str]:
    """Le chemin tel qu'écrit et tel que résolu : une sortie peut donner l'un ou l'autre."""
    return {str(chemin), os.path.realpath(chemin)}


def iso_z(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch_de(texte: str) -> int:
    return int(datetime.fromisoformat(texte.replace("Z", "+00:00")).timestamp())


# ---------------------------------------------------------------- verdicts du Contrôleur


def constat(severite: str = "P1", texte: str = "un écart précis") -> dict:
    return {
        "severite": severite,
        "constat": texte,
        "preuve": "la ligne citée du paquet",
        "cause": "ce travail",
    }


def verdict(
    statut: str = "passe", constats: list[dict] | None = None, **champs: Any
) -> dict:
    """Un verdict à la forme de la grille du Contrôleur (`controle/verdict.py`)."""
    return {**champs, "statut": statut, "constats": list(constats or [])}


# ---------------------------------------------------------------- la base kanban

SCHEMA_KANBAN = """
CREATE TABLE tasks (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT, status TEXT NOT NULL,
    priority INTEGER DEFAULT 0, created_by TEXT, created_at INTEGER NOT NULL,
    started_at INTEGER, completed_at INTEGER,
    workspace_kind TEXT NOT NULL DEFAULT 'scratch', workspace_path TEXT, branch_name TEXT,
    project_id TEXT, claim_lock TEXT, claim_expires INTEGER, tenant TEXT, result TEXT,
    idempotency_key TEXT, consecutive_failures INTEGER NOT NULL DEFAULT 0, worker_pid INTEGER,
    worker_started_at INTEGER, last_failure_error TEXT, max_runtime_seconds INTEGER,
    last_heartbeat_at INTEGER, current_run_id INTEGER, workflow_template_id TEXT,
    current_step_key TEXT, skills TEXT, model_override TEXT, provider_override TEXT,
    reasoning_effort TEXT, max_retries INTEGER, goal_mode INTEGER NOT NULL DEFAULT 0,
    goal_max_turns INTEGER, session_id TEXT, block_kind TEXT,
    block_recurrences INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE task_links (
    parent_id TEXT NOT NULL, child_id TEXT NOT NULL, PRIMARY KEY (parent_id, child_id)
);
CREATE TABLE task_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, author TEXT NOT NULL,
    body TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE task_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, run_id INTEGER,
    kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL
);
CREATE TABLE task_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, profile TEXT, step_key TEXT,
    status TEXT NOT NULL, claim_lock TEXT, claim_expires INTEGER, worker_pid INTEGER,
    worker_started_at INTEGER, max_runtime_seconds INTEGER, last_heartbeat_at INTEGER,
    started_at INTEGER NOT NULL, ended_at INTEGER, outcome TEXT, summary TEXT,
    metadata TEXT, error TEXT
);
"""


def execution(
    *,
    metadata: dict | None = None,
    summary: str | None = None,
    outcome: str | None = "completed",
    statut: str = "done",
    debut: int = T0,
    fin: int | None = T0 + 100,
    profil: str = CONTROLEUR,
) -> dict:
    """Une exécution (`task_runs`) ; close par `complete_task`, elle a `outcome = 'completed'`
    et `status = 'done'` (`hermes_cli/kanban_db.py:2714-2717`)."""
    return {
        "metadata": metadata,
        "summary": summary,
        "outcome": outcome,
        "status": statut,
        "started_at": debut,
        "ended_at": fin,
        "profile": profil,
    }


def creer_base(chemin: Path) -> Path:
    """Une `kanban.db` vide aux tables de Hermes."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    try:
        con.executescript(SCHEMA_KANBAN)
        con.commit()
    finally:
        con.close()
    return chemin


def ajouter_carte(
    base: Path,
    ident: str,
    *,
    statut: str = "done",
    assignee: str = CONTROLEUR,
    cle: str | None = None,
    titre: str | None = None,
    corps: str = "",
    resultat: str | None = None,
    executions: list[dict] | tuple = (),
    commentaires: list[dict] | tuple = (),
    completed_at: int | None = T0 + 100,
) -> None:
    """Une carte, ses exécutions et ses commentaires, aux colonnes de Hermes."""
    con = sqlite3.connect(base)
    try:
        con.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_by, created_at, "
            "started_at, completed_at, result, idempotency_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ident,
                titre or f"Carte {ident}",
                corps,
                assignee,
                statut,
                GENERAL,
                T0 - 1000,
                T0,
                completed_at if statut == "done" else None,
                resultat,
                cle,
            ),
        )
        for e in executions:
            meta = e["metadata"]
            con.execute(
                "INSERT INTO task_runs (task_id, profile, status, started_at, ended_at, "
                "outcome, summary, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ident,
                    e["profile"],
                    e["status"],
                    e["started_at"],
                    e["ended_at"],
                    e["outcome"],
                    e["summary"],
                    json.dumps(meta, ensure_ascii=False) if meta else None,
                ),
            )
        for c in commentaires:
            con.execute(
                "INSERT INTO task_comments (task_id, author, body, created_at) "
                "VALUES (?, ?, ?, ?)",
                (ident, c["author"], c["body"], c["created_at"]),
            )
        con.commit()
    finally:
        con.close()


# ---------------------------------------------------------------- le fichier `show`


def commentaire(auteur: str, corps: str, created_at: int) -> dict:
    return {"author": auteur, "body": corps, "created_at": created_at}


def ecrire_show(
    chemin: Path,
    *,
    ident: str = "t_carte",
    statut: str = "done",
    resultat: str | None = None,
    executions: list[dict] | tuple = (),
    commentaires: list[dict] | tuple = (),
    latest_summary: str | None = None,
) -> Path:
    """Un fichier à la forme de `hermes kanban show <id> --json`. Sans `latest_summary` donné,
    il vaut le dernier `summary` non vide des exécutions (`kanban_db.py:4155-4163`)."""
    runs = []
    for i, e in enumerate(executions, start=1):
        runs.append(
            {
                "id": i,
                "profile": e["profile"],
                "step_key": None,
                "status": e["status"],
                "outcome": e["outcome"],
                "summary": e["summary"],
                "error": None,
                "metadata": e["metadata"],
                "worker_pid": None,
                "started_at": e["started_at"],
                "ended_at": e["ended_at"],
            }
        )
    if latest_summary is None:
        resumes = [r["summary"] for r in runs if r["summary"]]
        latest_summary = resumes[-1] if resumes else None
    tache = {
        "id": ident,
        "title": f"Carte {ident}",
        "body": "le corps de la carte",
        "assignee": CONTROLEUR,
        "status": statut,
        "priority": 0,
        "tenant": None,
        "workspace_kind": "scratch",
        "workspace_path": None,
        "branch_name": None,
        "project_id": None,
        "created_by": GENERAL,
        "created_at": T0 - 1000,
        "started_at": T0,
        "completed_at": T0 + 100 if statut == "done" else None,
        "result": resultat,
        "skills": None,
        "max_runtime_seconds": 900,
        "max_retries": 1,
        "model_override": None,
        "provider_override": None,
        "session_id": None,
        "workflow_template_id": None,
        "current_step_key": None,
        "completion_contract": None,
        "last_failure_error": None,
    }
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        json.dumps(
            {
                "task": tache,
                "latest_summary": latest_summary,
                "parents": [],
                "children": [],
                "comments": list(commentaires),
                "events": [],
                "runs": runs,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return chemin


def instantane(dossier: Path) -> dict[str, tuple]:
    """Chaque entrée sous `dossier` : son type, et l'empreinte d'un fichier."""
    etat: dict[str, tuple] = {}
    for chemin in sorted(dossier.rglob("*")):
        cle = str(chemin.relative_to(dossier))
        if chemin.is_dir():
            etat[cle] = ("dossier",)
        else:
            etat[cle] = ("fichier", sha256(chemin))
    return etat


# ---------------------------------------------------------------- les cartes de revue (AB4)

CORPS_ORIGINE = """---
controle:
  categorie: livrable
  zone_dangereuse: false
  criteres:
    impact: une erreur se voit et se corrige
    reversibilite: réversible par git
    volume: une page
    nouveaute: déjà faite trois fois
    historique_general: aucun écart au dernier lot
---
# Le travail

Le texte de la carte jugée.
"""


def corps_de_revue(origine: str, reglages: dict) -> str:
    """Le corps d'une carte de revue tel qu'A3-4 le pose (`--body-file <paquet consigné>`) :
    le paquet de revue d'A3-6, sérialisé par la même fonction que la routine
    (`controle/routine.py`, `_entree`, `paquet_revue`, `serialiser`)."""
    from empire_harnais.controle.paquet import paquet_revue, serialiser

    entree = {
        "revue": {"id": f"revue-{origine}", "intensite": 1, "couches": [1]},
        "carte": {"id": origine, "titre": f"Carte {origine}", "corps": CORPS_ORIGINE},
        "artefact": [],
        "preuves": [],
        "grille": {
            "skills": ["grille-controleur"],
            "statuts": ["passe", "ecarts", "humain_requis"],
            "severites": ["P0", "P1", "P2", "P3"],
        },
    }
    octets, _, _ = serialiser(paquet_revue(entree), reglages)
    return octets.decode("utf-8")


def base_de_revue(base: Path, reglages: dict, statut: str = "passe") -> Path:
    """Une copie de `chantier` après une revue : la carte jugée de `GENERAL`, close ; sa carte
    de revue, close par le Contrôleur, son verdict dans `metadata` ; une carte de revue du
    Contrôleur encore ouverte ; une carte de revue close d'un autre profil."""
    creer_base(base)
    ajouter_carte(
        base,
        "t_origine",
        assignee=GENERAL,
        corps=CORPS_ORIGINE,
        executions=[execution(profil=GENERAL, summary="travail fait")],
    )
    constats = [] if statut == "passe" else [constat("P1")]
    ajouter_carte(
        base,
        "t_revue",
        titre="Revue de t_origine",
        cle="revue-t_origine",
        corps=corps_de_revue("t_origine", reglages),
        executions=[
            execution(
                metadata=verdict(
                    statut,
                    constats,
                    revue="revue-t_origine",
                    carte="t_origine",
                    general=GENERAL,
                )
            )
        ],
    )
    ajouter_carte(
        base,
        "t_revue_ouverte",
        statut="running",
        titre="Revue de t_autre",
        cle="revue-t_autre",
        corps=corps_de_revue("t_autre", reglages),
        executions=[execution(outcome=None, statut="running", fin=None)],
    )
    ajouter_carte(
        base,
        "t_revue_d_un_autre",
        assignee="chasseur",
        titre="Revue de t_x",
        cle="revue-t_x",
        corps=corps_de_revue("t_x", reglages),
        executions=[
            execution(
                profil="chasseur",
                metadata=verdict(
                    "ecarts",
                    [constat("P0")],
                    revue="revue-t_x",
                    carte="t_x",
                    general="chasseur",
                ),
            )
        ],
    )
    return base

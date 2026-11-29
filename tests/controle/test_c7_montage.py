"""Les montages des tests d'acceptation du paquet C7 de J3 (R17, R75, R76, la recherche de R19).

Écrits par l'auteur neuf des tests, avant le code. Le soldat ne les récrit pas : la
spécification est `[source privée]`, critères C7-1 à C7-21.

Ce fichier ne porte aucun test : il bâtit les arbres, les relevés, le flux, les bases et les
registres sous `tmp_path`. Rien n'est lu sur la machine. La commande se lance par
`register(subparsers)` de `empire_harnais.controle.generaux_cli`, comme `empire generaux ...`
le fera après l'intégration (`src/empire_harnais/cli.py`). L'import du module se fait à
l'appel : avant le code, chaque test est rouge pour sa vraie cause, le module absent.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import socket
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais import config

MODULE_CLI = "empire_harnais.controle.generaux_cli"
ACTIONS = ("soul", "outils", "echanges", "scripts")
NOYAU = ["demander", "bloquer", "escalader", "alerter"]
CORRESPONDANCE_DU_MODULE = {
    "demander": ["clarify"],
    "bloquer": ["kanban"],
    "escalader": ["kanban"],
    "alerter": ["kanban"],
}
T0 = datetime(2026, 11, 20, 9, 0, 0, tzinfo=timezone.utc)
_CONNECT = sqlite3.connect  # le vrai, gardé avant toute surveillance


# ---------------------------------------------------------------- la commande


def module_cli() -> Any:
    return importlib.import_module(MODULE_CLI)


def analyseur() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    module_cli().register(sub)
    return parser


def actions_posees() -> set[str]:
    """Les actions que `register` pose sous `generaux`."""
    parser = analyseur()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            generaux = action.choices["generaux"]
            for sous in generaux._actions:
                if isinstance(sous, argparse._SubParsersAction):
                    return set(sous.choices)
    return set()


def lancer(*argv: str) -> int:
    """`empire generaux <argv>` : le code de sortie."""
    args = analyseur().parse_args(["generaux", *argv])
    return int(args.func(args) or 0)


def lancer_json(capsys: Any, *argv: str) -> tuple[int, Any]:
    """La commande avec `--json` : le code et le seul document JSON de la sortie standard."""
    capsys.readouterr()
    code = lancer(*argv, "--json")
    return code, json.loads(capsys.readouterr().out)


def lancer_texte(capsys: Any, *argv: str) -> tuple[int, str, str]:
    """La commande sans `--json` : le code, la sortie et l'erreur."""
    capsys.readouterr()
    code = lancer(*argv)
    sortie = capsys.readouterr()
    return code, sortie.out, sortie.err


# ---------------------------------------------------------------- l'écriture


def faux_secret() -> str:
    """Un faux secret, bâti à l'exécution : le harnais refuse toute liste blanche de gitleaks.
    Il répond au premier motif du socle `secrets.motifs` (`sk-` suivi de douze signes)."""
    return "sk-" + "".join(("Q1w2", "E3r4", "T5y6", "U7i8", "O9p0"))


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def ecrire_yaml(chemin: Path, donnees: Any) -> Path:
    return ecrire(chemin, yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False))


def ecrire_config(
    tmp_path: Path,
    hermes: Path | None = None,
    nom: str = "empire.yaml",
    sans: tuple[str, ...] = (),
    **organisation: Any,
) -> Path:
    """Un empire.yaml d'essai, vérifié par le vrai chargeur. `sans` retire des clés
    d'`organisation` ; les autres valent celles de l'exemple, sauf celles passées."""
    org: dict[str, Any] = {
        "contexte_soul_pages": 1,
        "outils_permanents_max": 7,
        "outils_noyau": list(NOYAU),
    }
    org.update(organisation)
    for cle in sans:
        org.pop(cle, None)
    donnees = {
        "chemins": {"hermes": str(hermes or (tmp_path / "hermes"))},
        "organisation": org,
    }
    chemin = ecrire_yaml(tmp_path / nom, donnees)
    config.charger(chemin)
    return chemin


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def instantane(racine: Path) -> dict[str, str]:
    """Chaque entrée sous `racine` : `dossier`, ou l'empreinte du fichier."""
    etat: dict[str, str] = {}
    for chemin in sorted(racine.rglob("*")):
        cle = str(chemin.relative_to(racine))
        etat[cle] = "dossier" if chemin.is_dir() else empreinte(chemin)
    return etat


# ---------------------------------------------------------------- les profils et leurs SOUL


def dossier_profil(hermes: Path, nom: str) -> Path:
    return hermes if nom == "default" else hermes / "profiles" / nom


def skill(dossier: Path, relatif: str, nom: str | None = None, corps: str = "") -> Path:
    """`<dossier>/skills/<relatif>/SKILL.md` ; sans `nom`, l'en-tête n'a pas de `name`."""
    entete: dict[str, Any] = {"description": "Une skill d'essai."}
    if nom is not None:
        entete = {"name": nom, **entete}
    texte = "---\n" + yaml.safe_dump(entete, allow_unicode=True, sort_keys=False)
    texte += "---\n\n# " + relatif + "\n\n" + (corps or "Corps de la skill.") + "\n"
    return ecrire(dossier / "skills" / relatif / "SKILL.md", texte)


def profil(
    hermes: Path,
    nom: str,
    soul: str | None,
    skills: tuple[tuple[str, str | None], ...] = (),
    config_yaml: bool = True,
) -> Path:
    """Un profil de Hermes : son `config.yaml`, sa SOUL (si donnée), ses skills."""
    dossier = dossier_profil(hermes, nom)
    dossier.mkdir(parents=True, exist_ok=True)
    if config_yaml:
        ecrire_yaml(dossier / "config.yaml", {"model": {"default": "modele-essai"}})
    if soul is not None:
        ecrire(dossier / "SOUL.md", soul)
    for relatif, nom_skill in skills:
        skill(dossier, relatif, nom_skill)
    return dossier


def soul_de(mots: int, index: list[str] | None = None) -> str:
    """Une SOUL d'exactement `mots` mots au compte de `str.split()`, avec ou sans index."""
    tete = ["# Le Général", "", "## Ma mission", ""]
    queue: list[str] = []
    if index is not None:
        queue = ["", "## L'index de mes skills", ""]
        queue += [f"- `{nom}` : une arme." for nom in index]
    fixes = len("\n".join(tete + queue).split())
    assert fixes <= mots, f"{fixes} mots fixes pour {mots} demandés"
    corps = " ".join(["mot"] * (mots - fixes))
    texte = "\n".join([*tete, corps, *queue]) + "\n"
    assert len(texte.split()) == mots
    return texte


def par_profil(rapport: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["profil"]: e for e in rapport["profils"]}


# ---------------------------------------------------------------- le relevé des outils (R75)


ENSEMBLES_POSTE = {"clarify": 1, "kanban": 14, "memory": 1, "skills": 3, "file": 4}


def releve_outils(
    dossier: Path,
    profil_: str,
    plateforme: str,
    ensembles: dict[str, int],
    fichier: str | None = None,
) -> Path:
    """La sortie de `hermes -p <profil> prompt-size --platform <plateforme> --json`, à la forme
    de `hermes_cli/prompt_size.py:185-196` (v0.22.5)."""
    outils = sum(ensembles.values())
    donnees = {
        "platform": plateforme,
        "model": "modele-essai",
        "system_prompt": {"chars": 9000, "bytes": 9100},
        "skills_index": {"chars": 1200, "bytes": 1200},
        "memory": {"chars": 800, "bytes": 800},
        "user_profile": {"chars": 400, "bytes": 400},
        "tools": {"count": outils, "json_bytes": 300 * outils},
        "sections": [
            ["stable (identity/guidance/skills)", 6000, 6000],
            ["context (AGENTS.md/cwd files)", 0, 0],
            ["volatile (memory/profile/timestamp)", 3000, 3100],
        ],
        "skills_breakdown": [],
        "toolsets_breakdown": [
            {"toolset": nom, "tool_count": n, "json_bytes": 300 * n}
            for nom, n in ensembles.items()
        ],
    }
    cible = dossier / profil_ / f"{fichier or plateforme}.json"
    return ecrire(cible, json.dumps(donnees, ensure_ascii=False, indent=2))


def par_profil_plateforme(rapport: dict[str, Any]) -> dict[tuple, dict[str, Any]]:
    return {(e["profil"], e["plateforme"]): e for e in rapport["profils"]}


# ---------------------------------------------------------------- le flux, le Tableau, le registre (R76)


def iso(secondes: int) -> str:
    return (T0 + timedelta(seconds=secondes)).isoformat()


def epoch(secondes: int) -> int:
    return int((T0 + timedelta(seconds=secondes)).timestamp())


def ligne_flux(
    secondes: int | None,
    profil_: str | None,
    outil: str = "message_agent",
    statut: str = "ok",
    carte: str | None = None,
    type_: str = "outil",
    source: str = "post_tool_call",
) -> dict[str, Any]:
    """Une ligne du flux, aux champs de `docs/INTERFACES.md:121`."""
    ligne: dict[str, Any] = {}
    if secondes is not None:
        ligne["ts"] = iso(secondes)
    if profil_ is not None:
        ligne["profil"] = profil_
    if carte is not None:
        ligne["board"] = "chantier"
        ligne["carte"] = carte
    ligne.update({"type": type_, "statut": statut, "outil": outil, "source": source})
    return ligne


def ecrire_flux(chemin: Path, lignes: list[dict[str, Any] | str]) -> Path:
    texte = "".join(
        (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)) + "\n"
        for x in lignes
    )
    return ecrire(chemin, texte)


SCHEMA_KANBAN = """
CREATE TABLE tasks (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT,
    status TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE task_comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    TEXT NOT NULL,
    author     TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX idx_comments_task ON task_comments(task_id, created_at);
"""


def base_kanban(
    chemin: Path, commentaires: list[tuple[str, str, str, int]]
) -> dict[str, int]:
    """Une kanban.db réduite (`hermes_cli/kanban_db.py:885-891`) ; chaque commentaire est
    (carte, auteur, texte, secondes après T0). Rend l'identifiant de chaque texte."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = _CONNECT(chemin)
    try:
        con.executescript(SCHEMA_KANBAN)
        ids: dict[str, int] = {}
        for carte, auteur, texte, secondes in commentaires:
            con.execute(
                "INSERT OR IGNORE INTO tasks (id, title, body, assignee, status, created_at)"
                " VALUES (?, ?, ?, ?, 'running', ?)",
                (carte, "Carte " + carte, "corps de la carte", auteur, epoch(0)),
            )
            curseur = con.execute(
                "INSERT INTO task_comments (task_id, author, body, created_at)"
                " VALUES (?, ?, ?, ?)",
                (carte, auteur, texte, epoch(secondes)),
            )
            ids[texte] = int(curseur.lastrowid)
        con.commit()
    finally:
        con.close()
    return ids


def ecrire_registre(chemin: Path, entrees: list[dict[str, Any]]) -> Path:
    """Un registre Markdown : l'en-tête de `docs/INTERFACES.md`, § 5, puis une entrée par
    table, au format de `src/empire_harnais/registres/entrees.py:1-17`."""
    texte = (
        "---\nregistre: echanges\nredacteur: default\nrelecture: hebdomadaire\n"
        "lecteurs: [tous]\n---\n\n# Les échanges\n\n"
    )
    for e in entrees:
        texte += f"## {e['id']} · un échange\n\n```yaml\n"
        texte += yaml.safe_dump(e, allow_unicode=True, sort_keys=False)
        texte += "```\n\nTexte libre.\n\n"
    return ecrire(chemin, texte)


SYSTEME = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_temp_schema"}
LUES = {"task_comments": {"id", "task_id", "author", "created_at"}}


class Lectures:
    """L'autorisateur SQLite de C7-21 : il note chaque colonne lue et refuse les autres."""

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


def surveiller(monkeypatch: Any) -> Lectures:
    """Pose l'autorisateur sur toute connexion ouverte par `sqlite3.connect` pendant le test."""
    lectures = Lectures()

    def connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        con = _CONNECT(*args, **kwargs)
        con.set_authorizer(lectures)
        return con

    monkeypatch.setattr(sqlite3, "connect", connect)
    return lectures


# ---------------------------------------------------------------- ni processus ni réseau


@pytest.fixture
def sans_processus(monkeypatch: Any) -> None:
    """Tout sous-processus et toute connexion font échouer le test (C7-21)."""

    def refus_processus(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"sous-processus lancé : {args[:1]}")

    def refus_connexion(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("connexion ouverte")

    for nom in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nom, refus_processus)
    monkeypatch.setattr(os, "system", refus_processus)
    monkeypatch.setattr(socket.socket, "connect", refus_connexion)
    monkeypatch.setattr(socket, "create_connection", refus_connexion)


# ---------------------------------------------------------------- l'arbre de la recherche (R19)


def script(chemin: Path, texte: str) -> Path:
    return ecrire(chemin, texte)


PY_MAIL_WATCH = '''"""Sentinelle IMAP : réveille la Poste."""
import subprocess

def reveiller(chemin):
    subprocess.run(["uv", "run", "hermes", "-p", "poste", "chat", "-Q", "--query-file", chemin])

def abandon(salon, message):
    subprocess.run(["hermes", "send", "-t", f"discord:{salon}", message])
'''

PY_EMPIRE_DIGEST = """import os

def notifier():
    os.system("hermes -p chasseur chat -c 'Bot Chat' -Q --query-file /tmp/digest.txt")
"""

PY_REF = """import subprocess

subprocess.run(["uv", "run", "hermes", "-p", "poste", "chat", "-Q", "--query-file", "q.txt"])
"""

PY_DOC = '''"""Ce script ne fait que lire. Jadis, il réveillait la Poste par hermes -p poste chat -Q."""

print("rien")
'''

PY_CARTE = """import subprocess

def creer(titre, cle):
    subprocess.run(["hermes", "kanban", "create", titre, "--idempotency-key", cle, "--json"])
"""

PY_PROPRE = 'print("aucun bot")\n'

PY_RELAIS = """from tools.bot_mode_dm import deliver

deliver("juriste", "rapport")
"""

PY_ROUTEUR = """import requests

def poster(texte):
    requests.post("https://discord.com/api/v10/channels/1/messages", json={"content": texte})
"""

SH_TELEGRAM = """#!/bin/sh
curl -s "https://api.telegram.org/bot$JETON/sendMessage" -d "chat_id=$CHAT" -d "text=$1"
"""

SH_WATCHDOG_CURL = """#!/bin/sh
if ! pgrep -f "hermes gateway" >/dev/null; then
  curl -s -X POST "https://discord.com/api/v10/channels/$SALON/messages" -H "Authorization: Bot $JETON" -d "x"
fi
"""

SH_WATCHDOG_SEND = """#!/bin/sh
if ! pgrep -f "hermes gateway" >/dev/null; then
  hermes send --to "discord:$SALON" "La passerelle est morte."
fi
"""

SH_SEND_LIST = """#!/bin/sh
hermes send --list telegram
"""

SH_GATE = """#!/bin/sh
python3 gate.py --scan
"""

MD_IMAP = """Quand un mail concerne un dossier, écris au juriste :

`hermes -p juriste chat -c "Bot Chat" --create-if-missing -Q --query-file /tmp/q.txt`
"""

MD_DOC_HERMES = """La ligne de commande de Hermes.

- `hermes chat -q "Bonjour"` ouvre une session et répond.
"""


def arbre_recherche(base: Path, watchdog: str = SH_WATCHDOG_CURL) -> dict[str, Any]:
    """L'arbre de la recherche de R19 : Hermes (racine, poste, chasseur), un dossier externe
    (le dépôt des scripts de la crontab), un dossier à ajouter par `--racine`, et le relevé de
    la crontab. Rend les chemins utiles et la liste des fichiers que la recherche doit lire."""
    hermes = base / "hermes"
    externe = base / "externe"
    tetris = base / "tetris"
    lus: list[Path] = []

    ecrire_yaml(hermes / "config.yaml", {"model": {"default": "modele-essai"}})
    lus.append(script(hermes / "scripts" / "mail_digest_ref.py", PY_REF))
    lus.append(script(hermes / "scripts" / "doc.py", PY_DOC))
    lus.append(script(hermes / "scripts" / "orion-watcher.py", PY_CARTE))
    lus.append(script(hermes / "scripts" / "propre.py", PY_PROPRE))
    lus.append(script(hermes / "scripts" / "relais" / "deliver-repair.py", PY_RELAIS))
    lus.append(script(hermes / "scripts" / "liste.sh", SH_SEND_LIST))
    script(hermes / "scripts" / ".brouillon.sh", SH_WATCHDOG_SEND)
    script(hermes / "scripts" / "__pycache__" / "vieux.py", PY_REF)
    lus.append(
        skill(
            hermes, "autonomous-ai-agents/hermes-agent", "hermes-agent", MD_DOC_HERMES
        )
    )

    poste = hermes / "profiles" / "poste"
    ecrire_yaml(poste / "config.yaml", {"model": {"default": "modele-essai"}})
    lus.append(skill(poste, "email/courriel-imap", "courriel-imap", MD_IMAP))
    skill(poste, ".archive/vieille", "vieille", MD_IMAP)
    skill(poste, ".hub/quarantaine", "suspecte", MD_IMAP)

    chasseur = hermes / "profiles" / "chasseur"
    ecrire_yaml(chasseur / "config.yaml", {"model": {"default": "modele-essai"}})
    lus.append(script(chasseur / "scripts" / "veille_gate.sh", SH_GATE))
    lus.append(script(chasseur / "scripts" / "alerte.sh", SH_TELEGRAM))
    ecrire(
        chasseur / "cron" / "jobs.json",
        json.dumps(
            {
                "jobs": [
                    {"id": "5585eb74d3fa", "name": "veille-2h", "monitor_script": "veille_gate.sh",
                     "enabled": True, "state": "scheduled"},
                    {"id": "b2c3d4e5f6a7", "name": "disparue", "script": "absent.sh",
                     "enabled": True, "state": "scheduled"},
                ]
            },
            indent=2,
        ),
    )  # fmt: skip
    # Un dossier sous profiles/ sans config.yaml n'est pas un profil : rien n'y est lu.
    script(hermes / "profiles" / "logs" / "scripts" / "trace.sh", SH_WATCHDOG_SEND)

    mail_watch = script(
        externe / "Officine" / "messager" / "mail_watch.py", PY_MAIL_WATCH
    )
    digest = script(
        externe / "Officine" / "messager" / "empire_digest.py", PY_EMPIRE_DIGEST
    )
    gardien = script(externe / "watchdog.sh", watchdog)
    lus += [mail_watch, digest, gardien]

    lus.append(script(tetris / "ingestion" / "router.py", PY_ROUTEUR))
    script(tetris / ".venv" / "lib" / "client.py", PY_ROUTEUR)
    script(tetris / "venv-nlp" / "lib" / "client.py", PY_ROUTEUR)
    script(tetris / "node_modules" / "x" / "index.js", PY_ROUTEUR)

    crontab = ecrire(
        base / "releves" / "crontab.txt",
        'MAILTO=""\n'
        f"*/5 * * * * {gardien}\n"
        f"*/5 * * * * JETON={faux_secret()} {mail_watch}\n"
        f"30 8,17 * * * /usr/bin/python3 {digest}\n"
        f"# 0 3 * * * {externe / 'disparu.py'}\n",
    )
    return {
        "hermes": hermes,
        "externe": externe,
        "tetris": tetris,
        "crontab": crontab,
        "mail_watch": mail_watch,
        "digest": digest,
        "gardien": gardien,
        "disparu": externe / "disparu.py",
        "absent": chasseur / "scripts" / "absent.sh",
        "lus": lus,
    }


def par_chemin(rapport: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {f["chemin"]: f for f in rapport["fichiers"]}


def voies(entrees: list[dict[str, Any]]) -> set[str]:
    return {e["voie"] for e in entrees}

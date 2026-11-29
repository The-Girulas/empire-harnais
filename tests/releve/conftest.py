"""Une installation Hermes sur disque, à la forme de la v0.22.5, et ses réglages.

Aucun simulacre de notre code : de vrais dossiers, un vrai git, le vrai garde (A4) et le vrai
chargeur (A1). Seul Hermes est tenu par une doublure (`doublure_hermes.py`), qui écrit les
fichiers comme le code installé les écrit (cité ligne à ligne) ; l'essai réel est dans
`test_essai_hermes_isole.py`, sur un Hermes isolé (règle 11).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import stat
import sys
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

ICI = Path(__file__).resolve().parent
SECRET = "SECRET_DE_TEST_JAMAIS_LU"


@pytest.fixture(autouse=True)
def sans_environnement_reel(monkeypatch, tmp_path):
    """Isole chaque test de la machine : ni empire.yaml réel, ni variable de Hermes héritée."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    for nom in [n for n in os.environ if n.startswith("HERMES_")]:
        monkeypatch.delenv(nom)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def job(ident: str, nom: str, expr: str, **champs) -> dict:
    """Une routine sous la forme exacte de create_job (cron/jobs.py:1868-1905)."""
    j = {
        "id": ident, "name": nom, "prompt": f"Routine {nom}", "skills": [], "skill": None,
        "model": None, "provider": None, "base_url": None, "script": None, "no_agent": False,
        "monitor_script": None, "monitor_url": None, "monitor_state": None,
        "context_from": None,
        "schedule": {"kind": "cron", "expr": expr, "display": expr},
        "schedule_display": expr,
        "repeat": {"times": None, "completed": 0},
        "enabled": True, "state": "scheduled", "paused_at": None, "paused_reason": None,
        "created_at": "2026-10-20T10:00:00+02:00",
        "next_run_at": "2026-10-29T09:00:00+01:00",
        "last_run_at": None, "last_status": None, "last_error": None,
        "last_delivery_error": None, "last_delivery_unverified": None, "last_failure": None,
        "failure_streak": 0, "deliver": "local", "origin": None, "enabled_toolsets": None,
        "workdir": None,
    }  # fmt: skip
    j.update(champs)
    return j


def octets_jobs(
    jobs: list[dict], updated_at: str = "2026-10-28T18:00:00+01:00"
) -> bytes:
    """Le fichier jobs.json comme Hermes le sérialise (cron/jobs.py:1536-1538)."""
    texte = json.dumps(
        {"jobs": jobs, "updated_at": updated_at}, indent=2, ensure_ascii=False
    )
    return texte.encode("utf-8")


JOBS_POSTE = [
    job("aaaaaaaaaa01", "garde", "every 6h"),
    job("aaaaaaaaaa02", "modif", "0 9 * * *"),
    job("aaaaaaaaaa03", "pause", "every 1h"),
]


def _profil(dossier: Path, avec_routines: bool) -> None:
    (dossier / "memories").mkdir(parents=True)
    (dossier / "skills" / "email" / "courriel-imap").mkdir(parents=True)
    (dossier / "logs").mkdir()
    (dossier / "cron").mkdir()
    (dossier / "config.yaml").write_text("model:\n  provider: openrouter\n")
    (dossier / "SOUL.md").write_text("# Le Messager\nAncien SOUL.\n")
    (dossier / "profile.yaml").write_text("description: Lecteur de mails.\n")
    (dossier / "memories" / "MEMORY.md").write_text("Entrée factice.\n§\nAutre.\n")
    (dossier / "memories" / "USER.md").write_text("Préférence factice.\n")
    (dossier / "skills" / "email" / "courriel-imap" / "SKILL.md").write_text(
        "---\nname: courriel-imap\n---\n"
    )
    (dossier / "skills" / ".usage.json").write_text("{}\n")
    (dossier / "logs" / "agent.log").write_text("journal\n")
    if avec_routines:
        (dossier / "cron" / "jobs.json").write_bytes(octets_jobs(JOBS_POSTE))
        os.chmod(
            dossier / "cron" / "jobs.json", 0o600
        )  # _secure_file, cron/jobs.py:582-586
    env = dossier / ".env"
    env.write_text(f"JETON={SECRET}\n")
    env.chmod(0)  # illisible : la relève ne doit jamais l'ouvrir


@pytest.fixture
def hermes(tmp_path: Path):
    """Racine Hermes : `default` à la racine, `poste` et `poste-essai` sous profiles/."""
    racine = tmp_path / "hermes"
    (racine / "profiles").mkdir(parents=True)
    (racine / "config.yaml").write_text("kanban:\n  auto_decompose: false\n")
    (racine / "SOUL.md").write_text("default\n")
    _profil(racine / "profiles" / "poste", avec_routines=True)
    _profil(racine / "profiles" / "poste-essai", avec_routines=False)  # profiles.md:102
    yield racine
    for env in racine.rglob(".env"):
        env.chmod(stat.S_IRUSR | stat.S_IWUSR)  # pour que tmp_path se nettoie


@pytest.fixture
def poste(hermes: Path) -> Path:
    return hermes / "profiles" / "poste"


@pytest.fixture
def doublure(tmp_path: Path) -> Path:
    """Le binaire `hermes` des tests : un lanceur de la doublure, et son journal."""
    lanceur = tmp_path / "bin" / "hermes"
    lanceur.parent.mkdir()
    journal = tmp_path / "doublure.jsonl"
    lanceur.write_text(
        f'#!/bin/sh\nDOUBLURE_JOURNAL="{journal}" exec "{sys.executable}" '
        f'"{ICI / "doublure_hermes.py"}" "$@"\n'
    )
    lanceur.chmod(0o755)
    return lanceur


@pytest.fixture
def ecrire_config(tmp_path: Path, hermes: Path, doublure: Path):
    """Écrit un empire.yaml d'essai et le charge par le vrai chargeur (A1)."""

    def _ecrire(**sections) -> dict:
        donnees = {
            "chemins": {"hermes": str(hermes)},
            "garde": {
                "dossier_autorisations": str(tmp_path / "autorisations"),
                "journal": str(tmp_path / "garde" / "journal.jsonl"),
                "dossier_alias": str(tmp_path / "bin-alias"),
            },
            "commandes": {"hermes": [str(doublure)]},
            "releve": {"dossier": str(tmp_path / "releves")},
        }
        for cle, valeur in sections.items():
            donnees[cle] = config.fusionner(donnees.get(cle, {}), valeur)
        chemin = tmp_path / "empire.yaml"
        chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        return config.charger(chemin)

    return _ecrire


@pytest.fixture
def reglages(ecrire_config) -> dict:
    return ecrire_config()


@pytest.fixture
def autoriser(tmp_path: Path):
    """Dépose une autorisation du garde (A4) : fiche, cibles, échéance."""

    def _autoriser(
        cibles: list[str], heures: float = 2, fiche: str = "C3-essai-poste"
    ) -> Path:
        dossier = tmp_path / "autorisations"
        dossier.mkdir(exist_ok=True)
        echeance = dt.datetime.now().astimezone() + dt.timedelta(hours=heures)
        chemin = dossier / f"{fiche}.yaml"
        chemin.write_text(
            yaml.safe_dump(
                {"fiche": fiche, "cibles": cibles, "echeance": echeance.isoformat()},
                allow_unicode=True,
            )
        )
        return chemin

    return _autoriser


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """La mise à jour préparée sous profils/poste/ (la spécification J1 § 2, « Le profil d'essai »)."""
    d = tmp_path / "profils" / "poste"
    (d / "preuves").mkdir(parents=True)
    (d / "skills" / "empire" / "fiche-arme-poste").mkdir(parents=True)
    (d / "preuves" / "examen.md").write_text("examen passé\n")
    (d / "preuves" / "demo.md").write_text("démonstration passée\n")
    (d / "SOUL.md").write_text("# Le Messager\nNouveau SOUL.\n")
    (d / "skills" / "empire" / "fiche-arme-poste" / "SKILL.md").write_text(
        "---\nname: fiche-arme-poste\n---\nFiche d'arme.\n"
    )
    manifeste = {
        "profil": "poste",
        "conditions": {"examen_entree": "preuves/examen.md", "demonstration": "preuves/demo.md"},
        "fichiers": ["SOUL.md", "skills/empire/fiche-arme-poste/"],
        "reglages": {"agent.max_turns": 60, "plugins.enabled": ["empire"]},
        "description": "Le Messager, relevé.",
        "routines": [
            {"id": "aaaaaaaaaa01", "decision": "garder"},
            {"id": "aaaaaaaaaa02", "decision": "modifier", "changements": {"schedule": "0 10 * * *"}},
            {"id": "aaaaaaaaaa03", "decision": "pause"},
            {"decision": "ajouter", "nom": "ajout", "schedule": "every 2h",
             "prompt": "Routine ajoutée", "deliver": "local", "reprendre": True},
        ],
        "memoire": {"retraits": []},
        "rebranchements": ["Officine/messager/mail_watch.py vise -p poste"],
    }  # fmt: skip
    (d / "releve.yaml").write_text(
        yaml.safe_dump(manifeste, allow_unicode=True), encoding="utf-8"
    )
    return d


def lire_journal_doublure(tmp_path: Path) -> list[list[str]]:
    chemin = tmp_path / "doublure.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(x)["argv"] for x in chemin.read_text().splitlines() if x.strip()]

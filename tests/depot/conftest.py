"""Arbres Hermes synthétiques (vrais fichiers, vrais git et gitleaks), réglages du module depot.

Aucun secret n'est écrit dans ce fichier : les faux secrets se fabriquent à l'exécution, pour
qu'un scan du harnais lui-même ne trouve rien.
"""

from __future__ import annotations

import os
import random
import shutil
import string
import subprocess
from pathlib import Path

import pytest

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE / "empire.yaml"
HERMES_REEL = Path(os.path.expanduser("~/.hermes"))
CODE_HERMES = HERMES_REEL / "hermes-agent"

besoin_git = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")
besoin_gitleaks = pytest.mark.skipif(
    shutil.which("gitleaks") is None, reason="gitleaks absent"
)
besoin_code_hermes = pytest.mark.skipif(
    not CODE_HERMES.is_dir(), reason="code de Hermes non installé"
)

# Variables qui déplaceraient git vers un autre dépôt que celui du test.
_VARIABLES_GIT = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_CEILING_DIRECTORIES",
)


def secret_factice(graine: int = 7) -> str:
    """Un jeton GitHub de forme valide (ghp_ + 36 signes), tiré au hasard à l'exécution."""
    r = random.Random(graine)
    corps = "".join(r.choice(string.ascii_letters + string.digits) for _ in range(36))
    return "gh" + "p_" + corps


def ecrire(racine: Path, relatif: str, texte: str = "x\n") -> Path:
    chemin = racine / relatif
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


# La forme d'une installation v0.22.5 ([source privée]) : default à la racine, les
# autres profils sous profiles/. Chaque entrée : chemin relatif, sensible ou non.
FORME = {
    # à garder
    "SOUL.md": None,
    "config.yaml": None,
    "profile.yaml": None,
    "cron/jobs.json": None,
    "skills/demo/SKILL.md": None,
    "skills/demo/references/oauth-setup.md": None,
    "skills/demo/scripts/git-credential-token.py": None,
    "plugins/empire/plugin.yaml": None,
    "plugins/empire/__init__.py": None,
    "scripts/routine.py": None,
    "hooks/alerte/HOOK.yaml": None,
    "profiles/poste/SOUL.md": None,
    "profiles/poste/config.yaml": None,
    "profiles/poste/profile.yaml": None,
    "profiles/poste/cron/jobs.json": None,
    "profiles/poste/skills/mail/SKILL.md": None,
    # à ignorer
    ".env": "secret",
    "auth.json": "secret",
    ".room-link-grant-secret": "secret",
    "client_secret_123-abc.apps.googleusercontent.com.json": "secret",
    "officine-dotenv.premerge.bak": "secret",
    "config.yaml.bak.pre-deepseek-2026-08-21": "secret",
    "state-snapshots/20260929/.env": "secret",
    "skills/demo/.env": "secret",
    "skills/demo/.config/gh/hosts.yml": "secret",
    "profiles/poste/.env": "secret",
    "profiles/poste/.env.bak-20261016T170203Z": "secret",
    "profiles/poste/auth.json": "secret",
    "profiles/poste/platforms/pairing/x.json": "secret",
    "profiles/poste/home/.gitconfig": "secret",
    "profiles/chasseur/.playwright_sessions/s.json": "secret",
    "state.db": "base",
    "state.db-wal": "base",
    "kanban.db": "base",
    "cron/executions.db": "base",
    "plugins/empire/donnees.sqlite": "base",
    "profiles/poste/state.db": "base",
    "logs/agent.log": "journal",
    "cost-log.jsonl": "journal",
    "scripts/veille.log": "journal",
    "skills/.curator_ledger.jsonl": "journal",
    "sessions/s1.json": "session",
    "profiles/poste/sessions/request_dump_1.json": "session",
    "profiles/poste/session-exports/a-bot-chat.md": "session",
    "memories/MEMORY.md": "memoire",
    "profiles/poste/memories/USER.md": "memoire",
    "mnemosyne/data/m.db": "base",
    # ni gardé ni sensible : ignoré par la liste permise
    "tmp-essai.py": "",
    "cron/.tick.lock": "",
    "skills/.hub/index.json": "",
    "scripts/.orion-cursor": "",
    "plugins/empire/__pycache__/x.pyc": "",
    "profiles/.deleted/poste-essai": "",
    "profiles/poste/gateway.pid": "",
}


@pytest.fixture
def hermes(tmp_path: Path) -> Path:
    """Une installation synthétique : les profils default, poste et chasseur."""
    racine = tmp_path / "hermes"
    for relatif in FORME:
        texte = "{}\n" if relatif.endswith("config.yaml") else "x\n"
        ecrire(racine, relatif, texte)
    (racine / "profiles" / "chasseur" / "config.yaml").write_text("{}\n")
    return racine


@pytest.fixture
def env_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """Une identité git pour les commits, aucune variable héritée qui viserait un autre dépôt."""
    for nom in _VARIABLES_GIT:
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Essai B2")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "essai-b2@localhost")


@pytest.fixture
def reglages(tmp_path: Path, hermes: Path, env_git: None) -> dict:
    """Les vrais réglages (chargeur du harnais, exemple du dépôt), pointés sur l'arbre synthétique."""
    return config.fusionner(
        config.charger(EXEMPLE),
        {
            "chemins": {"hermes": str(hermes)},
            "depot": {"git_dir": str(tmp_path / "depots" / "hermes.git")},
        },
    )


def git(
    git_dir: Path, work_tree: Path, *args: str, **kw
) -> subprocess.CompletedProcess:
    """git brut, hors du harnais, pour vérifier ce que le harnais a fait."""
    return subprocess.run(
        ["git", f"--git-dir={git_dir}", f"--work-tree={work_tree}", *args],
        capture_output=True,
        text=True,
        check=kw.pop("check", True),
        **kw,
    )


def suivis(git_dir: Path, work_tree: Path) -> set[str]:
    """Les chemins du dernier commit."""
    sortie = git(git_dir, work_tree, "ls-tree", "-r", "--name-only", "HEAD").stdout
    return set(sortie.splitlines())


def instantane(racine: Path) -> dict[str, tuple[int, int]]:
    """(taille, mtime en ns) de chaque entrée, liens non suivis : pour prouver que rien n'a bougé."""
    vu = {}
    for dossier, sous, fichiers in os.walk(racine):
        for nom in sous + fichiers:
            p = Path(dossier) / nom
            s = p.lstat()
            vu[str(p.relative_to(racine))] = (s.st_size, s.st_mtime_ns)
    return vu

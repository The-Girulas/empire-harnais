"""Une installation Hermes sur disque, la doublure de `hermes`, et la commande du paquet C8.

Aucun simulacre de notre code : de vrais dossiers, le vrai chargeur de réglages, le vrai garde.
Seul Hermes est tenu par `doublure_hermes.py`. Les secrets des profils sources sont posés en
droits 000 : un module qui les ouvrirait échouerait. Les faux secrets se construisent à
l'exécution (le harnais refuse toute liste blanche de gitleaks).
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.cli import main

ICI = Path(__file__).resolve().parent
MARQUE_SECRET = "SECRET_DE_TEST_JAMAIS_LU"
MARQUE_CONFIG_SOURCE = "MARQUE_DE_LA_CONFIG_SOURCE"


def faux_jeton() -> str:
    """Un jeton de bot à la forme du motif du socle (`\\d{8,10}:[A-Za-z0-9_-]{30,}`)."""
    return "1234567890" + ":" + "AAH" + "x" * 32


def fausse_cle() -> str:
    """Une clé d'API à la forme du motif du socle (`sk-[A-Za-z0-9_-]{12,}`)."""
    return "sk" + "-" + "or" + "v1" + "0" * 24


@pytest.fixture(autouse=True)
def sans_environnement_reel(monkeypatch, tmp_path):
    """Ni empire.yaml réel, ni variable de Hermes héritée, ni dossier personnel réel."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    for nom in [n for n in os.environ if n.startswith(("HERMES_", "DOUBLURE_"))]:
        monkeypatch.delenv(nom)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def secret(chemin: Path, texte: str) -> Path:
    """Un fichier de secret, illisible (000)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte)
    chemin.chmod(0)
    return chemin


def _poste(dossier: Path) -> None:
    """Un bot en service, à la forme de `poste` ([source privée])."""
    (dossier / "memories").mkdir(parents=True)
    (dossier / "config.yaml").write_text(
        "model:\n  default: z-ai/glm-5.3-flash\n  provider: openrouter\n"
        f"platforms:\n  telegram:\n    extra:\n      allow_admin_from: '{MARQUE_CONFIG_SOURCE}'\n"
    )
    (dossier / "SOUL.md").write_text("# Le Messager\nSOUL de la source.\n")
    (dossier / "profile.yaml").write_text("description: Lecteur de mails.\n")
    (dossier / "memories" / "MEMORY.md").write_text("Mémoire de la source.\n")
    (dossier / "memories" / "USER.md").write_text("Préférences de la source.\n")
    for rel in ("email/courriel-imap", ".archive/ancien", "productivity/notes"):
        (dossier / "skills" / rel).mkdir(parents=True)
        (dossier / "skills" / rel / "SKILL.md").write_text(f"---\nname: {rel}\n---\n")
    (dossier / "skills" / "productivity" / "notes" / "__pycache__").mkdir()
    (dossier / "skills" / "productivity" / "notes" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")  # fmt: skip
    (dossier / "cron").mkdir()
    (dossier / "cron" / "jobs.json").write_text(
        json.dumps(
            {
                "jobs": [
                    {
                        "id": "aaaaaaaaaa01",
                        "name": "garde",
                        "enabled": True,
                        "state": "scheduled",
                    }
                ]
            }
        )  # fmt: skip
    )
    (dossier / "plugins" / "freelance").mkdir(parents=True)
    (dossier / "plugins" / "freelance" / "plugin.yaml").write_text("name: freelance\n")
    (dossier / "home").mkdir()
    (dossier / "home" / ".gitconfig").write_text("[user]\n")
    secret(
        dossier / ".env", f"TELEGRAM_BOT_TOKEN={faux_jeton()}\nAUTRE={MARQUE_SECRET}\n"
    )
    secret(dossier / ".env.bak-20261016T170203Z", f"AUTRE={MARQUE_SECRET}\n")
    secret(dossier / "auth.json", json.dumps({"cle": MARQUE_SECRET}))
    secret(dossier / "mcp-tokens" / "serveur.json", MARQUE_SECRET)


@pytest.fixture
def hermes(tmp_path: Path):
    """La racine de Hermes : `default` à la racine, `chasseur` et `poste` sous profiles/."""
    racine = tmp_path / "hermes"
    (racine / "profiles").mkdir(parents=True)
    (racine / "config.yaml").write_text(
        "model:\n  default: xiaomi/mimo-v2.6-pro\n  provider: openrouter\n"
        "plugins:\n  disabled: [freelance]\n"
    )
    (racine / "SOUL.md").write_text("default\n")
    secret(racine / ".env", f"AUTRE={MARQUE_SECRET}\n")
    chasseur = racine / "profiles" / "chasseur"
    (chasseur / "plugins" / "freelance").mkdir(parents=True)
    (chasseur / "config.yaml").write_text("model:\n  provider: openrouter\n")
    secret(chasseur / ".env", f"AUTRE={MARQUE_SECRET}\n")
    _poste(racine / "profiles" / "poste")
    yield racine
    for dossier, _, fichiers in os.walk(racine):
        for nom in fichiers:
            chemin = Path(dossier) / nom
            if not chemin.is_symlink():
                chemin.chmod(
                    stat.S_IRUSR | stat.S_IWUSR
                )  # pour que tmp_path se nettoie


@pytest.fixture
def poste(hermes: Path) -> Path:
    return hermes / "profiles" / "poste"


@pytest.fixture
def doublure(tmp_path: Path) -> Path:
    """Le programme `hermes` des tests : un lanceur de la doublure."""
    lanceur = tmp_path / "bin" / "hermes"
    lanceur.parent.mkdir()
    lanceur.write_text(
        f'#!/bin/sh\nDOUBLURE_JOURNAL="{tmp_path / "doublure.jsonl"}" '
        f'DOUBLURE_ALIAS="{tmp_path / "alias"}" '
        f'exec "{sys.executable}" "{ICI / "doublure_hermes.py"}" "$@"\n'
    )
    lanceur.chmod(0o755)
    return lanceur


@pytest.fixture
def ecrire_config(tmp_path: Path, hermes: Path, doublure: Path):
    """Écrit un empire.yaml d'essai, le vérifie par le vrai chargeur, rend son chemin."""

    def _ecrire(**sections) -> Path:
        donnees = {
            "chemins": {"hermes": str(hermes)},
            "garde": {
                "dossier_autorisations": str(tmp_path / "autorisations"),
                "journal": str(tmp_path / "garde" / "journal.jsonl"),
                "dossier_alias": str(tmp_path / "alias"),
            },
            "commandes": {"hermes": [str(doublure)]},
        }
        for cle, valeur in sections.items():
            donnees[cle] = config.fusionner(donnees.get(cle, {}), valeur)
        chemin = tmp_path / "empire.yaml"
        chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        config.charger(chemin)
        return chemin

    return _ecrire


@pytest.fixture
def cfg(ecrire_config) -> Path:
    return ecrire_config()


@pytest.fixture
def source_forge(tmp_path: Path) -> Path:
    """Les pièces d'une recrue, préparées dans le dépôt (profils/forge/)."""
    d = tmp_path / "profils" / "forge"
    (d / "skills" / "empire" / "fiche-arme-forge" / "references").mkdir(parents=True)
    (d / "SOUL.md").write_text("# La Forge\nSOUL neuf.\n")
    (d / "skills" / "empire" / "fiche-arme-forge" / "SKILL.md").write_text(
        "---\nname: fiche-arme-forge\n---\nFiche d'arme.\n"
    )
    (
        d / "skills" / "empire" / "fiche-arme-forge" / "references" / "notes.md"
    ).write_text("Notes.\n")
    return d


def fiche_forge(source: Path, **changements) -> dict:
    """La fiche d'une recrue : la Forge, deux pièces, trois réglages, une routine."""
    f = {
        "profil": "forge",
        "description": "La Forge : le code et ses revues.",
        "source": str(source),
        "fichiers": ["SOUL.md", "skills/empire/fiche-arme-forge/"],
        "reglages": {
            "agent.max_turns": 30,
            "model.default": "meta/muse-ember",
            "agent.disabled_toolsets": ["terminal", "browser"],
        },
        "routines": [
            {"nom": "brief", "horaire": "0 8 * * 1", "prompt": "Le brief du lundi.",
             "skills": ["veille"], "livraison": "local"},
        ],
    }  # fmt: skip
    f.update(changements)
    return {k: v for k, v in f.items() if v is not None}


def fiche_clone(**changements) -> dict:
    f = {"clone_de": "poste", "reglages": {"agent.max_turns": 20}}
    f.update(changements)
    return {k: v for k, v in f.items() if v is not None}


@pytest.fixture
def ecrire_fiche(tmp_path: Path):
    def _ecrire(donnees, nom: str = "fiche.yaml") -> Path:
        chemin = tmp_path / "fiches" / nom
        chemin.parent.mkdir(exist_ok=True)
        if isinstance(donnees, str):
            chemin.write_text(donnees, encoding="utf-8")
        else:
            # sort_keys=False : l'ordre de la fiche est celui du test (C8-8).
            chemin.write_text(
                yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
        return chemin

    return _ecrire


def lancer(capsys, fiche: Path, cfg: Path, *options: str) -> tuple[int, str]:
    """`empire creation creer <fiche> --config <cfg> [options]` : (code, sortie brute)."""
    argv = ["creation", "creer", str(fiche), "--config", str(cfg), *options]
    try:
        code = main(argv)
    except SystemExit as e:
        sortie = capsys.readouterr()
        pytest.fail(
            f"argparse a refusé `empire {' '.join(argv[:2])}` (code {e.code}) : la commande "
            f"du paquet C8 n'existe pas, ou rend son code par argparse (C8-1). "
            f"Erreur : {sortie.err.strip()[-300:]}"
        )
    return code, capsys.readouterr().out


def creer(capsys, fiche: Path, cfg: Path, *options: str) -> tuple[int, dict]:
    """La même avec `--json` : (code, objet JSON), le code relu dans l'objet (C8-1)."""
    code, sortie = lancer(capsys, fiche, cfg, "--json", *options)
    donnees = json.loads(sortie)
    assert donnees["code"] == code, "le code de l'objet JSON diffère du code rendu"
    return code, donnees


def journal(tmp_path: Path) -> list[dict]:
    """Les appels reçus par la doublure : argv et variables HERMES_*."""
    chemin = tmp_path / "doublure.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(x) for x in chemin.read_text().splitlines() if x.strip()]


def gestes_hermes(donnees: dict) -> list[list[str]]:
    return [g["argv"] for g in donnees["donnees"]["gestes"] if g["genre"] == "hermes"]


def etat(racine: Path) -> dict[str, tuple]:
    """L'état d'un arbre par `lstat`, sans rien ouvrir : type, mode, taille, date."""
    vu: dict[str, tuple] = {}
    for dossier, sous, fichiers in os.walk(racine):
        for nom in (*sous, *fichiers):
            chemin = os.path.join(dossier, nom)
            st = os.lstat(chemin)
            vu[os.path.relpath(chemin, racine)] = (
                stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), st.st_size, st.st_mtime_ns,
            )  # fmt: skip
    return vu


def valeur_option(argv: list[str], option: str) -> list[str]:
    """Les valeurs d'une option longue, `--opt v` ou `--opt=v`."""
    trouvees = []
    for i, a in enumerate(argv):
        if a == option and i + 1 < len(argv):
            trouvees.append(argv[i + 1])
        elif a.startswith(option + "="):
            trouvees.append(a.split("=", 1)[1])
    return trouvees

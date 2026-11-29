"""Montages communs des tests du module dependances (B6), portés de [source privée].

Arbres Hermes factices écrits sur disque (aucun simulacre), accès en lecture seule à
l'installation réelle pour les tests d'intégration, et lancement des commandes par le seul
`register` du module (les autres modules du harnais ne sont pas chargés).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.dependances import cli as dcli

HERMES_REEL = Path.home() / ".hermes"
DEFAUTS = Path(dcli.__file__).with_name("defauts.yaml")


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(textwrap.dedent(texte).lstrip("\n"), encoding="utf-8")
    return chemin


def poser_distribution(site: Path, nom: str, version: str, modules: list[str]) -> None:
    """Une distribution installée : un dist-info minimal et ses modules de premier niveau."""
    info = site / f"{nom.replace('-', '_')}-{version}.dist-info"
    ecrire(
        info / "METADATA", f"Metadata-Version: 2.1\nName: {nom}\nVersion: {version}\n"
    )
    ecrire(info / "top_level.txt", "\n".join(modules) + "\n")
    for module in modules:
        ecrire(site / module / "__init__.py", "")


class Foyer:
    """Un ~/.hermes factice : installation, environnement sélectionné, verrou, foyers, plugins."""

    def __init__(self, racine: Path):
        self.racine = racine
        generation = racine / "installs" / "cle" / "environments" / "gen"
        self.env = generation / "venv"
        self.site = self.env / "lib" / "python3.14" / "site-packages"
        self.verrou = generation / "workspace" / "uv.lock"
        self.site.mkdir(parents=True)
        facts = {
            "packages": {
                "venv": {
                    "environment": str(self.env),
                    "resolved_lock": str(self.verrou),
                }
            }
        }
        ecrire(racine / "installs" / "cle" / "facts.json", json.dumps(facts))
        ecrire(racine / "hermes-agent" / "agent" / "__init__.py", "")
        ecrire(racine / "hermes-agent" / "hermes_constants.py", "")
        self.verrouiller([])
        self.configurer(racine)

    def verrouiller(self, noms: list[str]) -> None:
        paquets = "".join(
            f'[[package]]\nname = "{n}"\nversion = "1.0"\n\n' for n in noms
        )
        ecrire(self.verrou, "version = 1\n\n" + paquets)

    def installer(
        self, nom: str, version: str = "1.0", modules: list[str] | None = None
    ) -> None:
        poser_distribution(self.site, nom, version, modules or [nom.replace("-", "_")])

    def configurer(
        self, foyer: Path, actives=(), desactives=(), fournisseur=None
    ) -> None:
        donnees = {"plugins": {"enabled": list(actives), "disabled": list(desactives)}}
        if fournisseur is not None:
            donnees["memory"] = {"provider": fournisseur}
        ecrire(foyer / "config.yaml", yaml.safe_dump(donnees))

    def profil(self, nom: str, **selection) -> Path:
        foyer = self.racine / "profiles" / nom
        self.configurer(foyer, **selection)
        return foyer

    def plugin(self, foyer: Path, nom: str, fichiers: dict[str, str]) -> Path:
        dossier = foyer / "plugins" / nom
        for relatif, texte in fichiers.items():
            ecrire(dossier / relatif, texte)
        return dossier


@pytest.fixture
def foyer(tmp_path: Path) -> Foyer:
    return Foyer(tmp_path / "hermes")


@pytest.fixture
def hermes_factice(tmp_path: Path) -> Path:
    """Un ~/.hermes réduit à ce que l'essai vérifie d'abord (hermes-agent/pm/workspace.py) : les
    tests de l'outil en ligne de commande le visent par --hermes, jamais le vrai ~/.hermes."""
    racine = tmp_path / "hermes-factice"
    ecrire(racine / "hermes-agent" / "pm" / "workspace.py", "")
    return racine


@pytest.fixture(autouse=True)
def sans_config_environnement(monkeypatch, tmp_path):
    """Aucun empire.yaml de la machine ni du dépôt ne s'invite dans un test."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)


# --- Réglages et lancement des commandes -------------------------------------------------------


def charger_reglages(dossier: Path, texte: str = "") -> dict:
    """Le vrai chargeur, le vrai schéma, et les seuls défauts de ce module (les autres modules,
    en cours d'écriture par d'autres paquets, ne peuvent pas faire échouer ces tests)."""
    modules = dossier / "modules-b6"
    (modules / "dependances").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEFAUTS, modules / "dependances" / "defauts.yaml")
    utilisateur = ecrire(dossier / "empire-b6.yaml", texte)
    resultat = config.charger_detail(utilisateur, dossier_modules=modules)
    assert [e.ligne() for e in resultat.erreurs] == []
    return resultat.reglages


@pytest.fixture
def reglages(tmp_path: Path) -> dict:
    return charger_reglages(tmp_path / "reglages")


def lancer_cli(reglages: dict | None, *argv: str) -> int:
    """`empire dependances <argv>` par le seul register du module ; réglages injectés ou lus."""
    parser = argparse.ArgumentParser(prog="empire")
    dcli.register(parser.add_subparsers(dest="commande", required=True))
    args = parser.parse_args(["dependances", *argv])
    if reglages is not None:
        args.reglages = reglages
    return args.func(args)


# --- Installation réelle, lecture seule ---------------------------------------------------------


def _python_passerelle() -> Path | None:
    for facts in sorted((HERMES_REEL / "installs").glob("*/facts.json")):
        venv = (
            json.loads(facts.read_text(encoding="utf-8"))
            .get("packages", {})
            .get("venv", {})
        )
        if venv.get("environment"):
            return Path(venv["environment"]) / "bin" / "python"
    return None


@pytest.fixture(scope="session")
def python_passerelle() -> Path:
    python = (
        _python_passerelle() if (HERMES_REEL / "hermes-agent" / "pm").is_dir() else None
    )
    if python is None or not python.is_file():
        pytest.skip("pas d'installation Hermes lisible sur cette machine")
    return python


@pytest.fixture(scope="session")
def hermes_code(python_passerelle: Path):
    """Exécute un extrait avec le code de Hermes installé dans l'interpréteur de la passerelle,
    sans .pyc (-B) ; l'extrait imprime du JSON sur stdout. `home` isole HERMES_HOME."""

    def executer(extrait: str, home: Path | None = None):
        prologue = f"import sys, json\nsys.path.insert(0, {str(HERMES_REEL / 'hermes-agent')!r})\n"
        env = None
        if home is not None:
            env = {
                "HOME": str(Path.home()),
                "PATH": "/usr/bin:/bin",
                "HERMES_HOME": str(home),
            }
        sortie = subprocess.run(
            [
                str(python_passerelle),
                "-I",
                "-B",
                "-c",
                prologue + textwrap.dedent(extrait),
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=True,
            env=env,
        )
        return json.loads(sortie.stdout.strip().splitlines()[-1])

    return executer


@pytest.fixture(scope="session")
def cache_uv(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("cache-uv")

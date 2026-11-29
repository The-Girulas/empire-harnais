"""`empire depot <action>` : 0 accepté, 1 refusé, 2 erreur d'usage (docs/INTERFACES.md, § 3)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from .conftest import RACINE, besoin_git, besoin_gitleaks, ecrire, secret_factice

pytestmark = [besoin_git, besoin_gitleaks]


@pytest.fixture
def fichier(tmp_path: Path, hermes: Path, env_git) -> Path:
    """Un empire.yaml réel pour la ligne de commande, pointé sur l'arbre synthétique."""
    f = tmp_path / "empire.yaml"
    f.write_text(
        yaml.safe_dump(
            {
                "chemins": {"hermes": str(hermes)},
                "depot": {"git_dir": str(tmp_path / "depots" / "hermes.git")},
            }
        ),
        encoding="utf-8",
    )
    return f


def empire(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "EMPIRE_CONFIG"}
    return subprocess.run(
        [sys.executable, "-B", "-m", "empire_harnais.cli", "depot", *args],
        capture_output=True, text=True, cwd=RACINE, env=env, check=False, timeout=300,
    )  # fmt: skip


def test_regles_affiche_les_regles(fichier):
    fini = empire("--config", str(fichier), "regles")
    assert fini.returncode == 0, fini.stderr
    assert fini.stdout.splitlines()[0].startswith("#")
    assert "/*" in fini.stdout.splitlines()


def test_releve_rend_un_quand_un_secret_est_en_clair(fichier, hermes):
    ecrire(hermes, "profiles/poste/config.yaml", "model:\n  api_key: changeme1234\n")
    fini = empire("--config", str(fichier), "releve")
    assert fini.returncode == 1
    assert "poste" in fini.stdout and "model.api_key" in fini.stdout
    assert "${MODEL_API_KEY}" in fini.stdout and "changeme1234" not in fini.stdout
    fini = empire("--config", str(fichier), "releve", "--json")
    assert json.loads(fini.stdout)[0]["cle"] == "model.api_key"


def test_releve_rend_zero_sans_secret(fichier):
    fini = empire("--config", str(fichier), "releve")
    assert (fini.returncode, fini.stdout.strip()) == (0, "aucun secret en clair")


def test_le_parcours_complet(fichier, hermes):
    assert empire("--config", str(fichier), "preparer").returncode == 0
    fini = empire("--config", str(fichier), "controler", "--json")
    assert fini.returncode == 0 and json.loads(fini.stdout)["accepte"] is True
    ecrire(hermes, "SOUL.md", f"{secret_factice()}\n")
    fini = empire("--config", str(fichier), "commit", "-m", "premier")
    assert fini.returncode == 1 and "fuite" in fini.stdout
    ecrire(hermes, "SOUL.md", "Amadeus\n")
    fini = empire("--config", str(fichier), "commit", "-m", "premier")
    assert fini.returncode == 0, fini.stdout + fini.stderr


def test_preparer_sous_hermes_rend_un(tmp_path, fichier, hermes):
    mauvais = tmp_path / "mauvais.yaml"
    mauvais.write_text(
        yaml.safe_dump(
            {
                "chemins": {"hermes": str(hermes)},
                "depot": {"git_dir": str(hermes / ".git")},
            }
        ),
        encoding="utf-8",
    )
    fini = empire("--config", str(mauvais), "preparer")
    assert fini.returncode == 1 and "sous" in fini.stdout
    assert not (hermes / ".git").exists()


def test_un_fichier_de_reglages_absent_rend_deux(tmp_path):
    fini = empire("--config", str(tmp_path / "absent.yaml"), "regles")
    assert fini.returncode == 2

"""Le schéma embarqué (I1) : une ressource du paquet, lue par importlib.resources, que la roue
emporte. Une installation depuis la roue le trouve comme une installation éditable."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from importlib import resources
from pathlib import Path

import pytest

from empire_harnais import config

from .conftest import EXEMPLE, RACINE

# L'environnement de la machine, pris à l'import : la fixture autouse de conftest remplace
# HOME, et uv chercherait alors hatchling et PyYAML dans un cache vide.
ENV_UV = {
    k: v for k, v in os.environ.items() if k not in ("EMPIRE_CONFIG", "VIRTUAL_ENV")
}
UV = shutil.which("uv")


def test_le_schema_est_une_ressource_du_paquet():
    ressource = resources.files("empire_harnais").joinpath(
        "schema", "empire.schema.json"
    )
    assert ressource.is_file()
    assert config.SCHEMA == ressource
    assert config.lire_schema()["title"] == "empire.yaml"


def test_plus_aucun_schema_hors_du_paquet():
    """Une seule source : l'ancien `schema/` à la racine du dépôt n'existe plus."""
    assert not (RACINE / "schema").exists()


def _uv(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [UV, *args], capture_output=True, text=True, check=False, timeout=300,
        cwd=cwd, env=ENV_UV,
    )  # fmt: skip


@pytest.mark.skipif(UV is None, reason="uv absent du PATH")
def test_une_installation_depuis_la_roue_verifie_l_exemple(tmp_path):
    """La preuve du point 3 : `uv build --wheel --offline`, la roue installée dans un venv
    jetable, puis `empire config verifier` lancé hors du dépôt, sans réseau."""
    roues = tmp_path / "roues"
    fini = _uv(
        "build",
        "--wheel",
        "--offline",
        "--out-dir",
        str(roues),
        str(RACINE),
        cwd=tmp_path,
    )
    if fini.returncode and "not found in the cache" in fini.stderr:
        pytest.skip(
            "hatchling absent du cache de uv : construction hors ligne impossible ici"
        )
    assert fini.returncode == 0, fini.stdout + fini.stderr
    (roue,) = roues.glob("empire_harnais-*.whl")
    with zipfile.ZipFile(roue) as z:
        noms = set(z.namelist())
    assert "empire_harnais/schema/empire.schema.json" in noms
    defauts = {
        f"empire_harnais/{p.parent.name}/defauts.yaml"
        for p in config.PAQUET.glob("*/defauts.yaml")
    }
    assert defauts and defauts <= noms
    # Toute ressource lue par importlib.resources ou à côté du code (gabarits, contrats,
    # depot/exclusions.gitignore, releve/liste.yaml) part dans la roue.
    ressources = {
        "empire_harnais/" + p.relative_to(config.PAQUET).as_posix()
        for p in config.PAQUET.rglob("*")
        if p.is_file() and p.suffix != ".pyc" and "__pycache__" not in p.parts
    }
    assert "empire_harnais/depot/exclusions.gitignore" in ressources
    assert sorted(ressources - noms) == []
    assert not [n for n in noms if "__pycache__" in n or n.endswith(".pyc")]

    venv = tmp_path / "venv"
    fini = _uv("venv", "--offline", "-q", "-p", sys.executable, str(venv), cwd=tmp_path)
    assert fini.returncode == 0, fini.stderr
    env = {**ENV_UV, "VIRTUAL_ENV": str(venv)}
    fini = subprocess.run(
        [UV, "pip", "install", "--offline", "-q", str(roue)],
        capture_output=True, text=True, check=False, timeout=300, cwd=tmp_path, env=env,
    )  # fmt: skip
    assert fini.returncode == 0, fini.stderr
    maison = tmp_path / "maison"
    maison.mkdir()
    fini = subprocess.run(
        [str(venv / "bin" / "empire"), "config", "verifier", str(EXEMPLE)],
        capture_output=True, text=True, check=False, timeout=60, cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin", "HOME": str(maison)},
    )  # fmt: skip
    assert (fini.returncode, fini.stdout, fini.stderr) == (
        0,
        f"accepté : {EXEMPLE}\n",
        "",
    )
    installe = subprocess.run(
        [str(venv / "bin" / "python"), "-c", "from empire_harnais import config; print(config.SCHEMA)"],
        capture_output=True, text=True, check=True, timeout=60, cwd=tmp_path,
    ).stdout.strip()  # fmt: skip
    assert installe.startswith(str(venv)), installe

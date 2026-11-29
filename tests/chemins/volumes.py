"""Les deux sortes de volumes, sur le vrai disque, pour les tests de la casse des chemins (V2).

Les tests mesurent eux-mêmes, en écrivant : un fichier créé, puis son nom en majuscules. La
fonction du socle, elle, mesure sans rien écrire (empire_harnais.chemins). Les deux mesures se
recoupent ainsi sans simulacre.

- `insensible(dossier)` : le dossier, s'il est sur un volume qui confond les casses (le disque
  du Mac, APFS par défaut), sinon le test est sauté avec la raison ;
- `sensible(dossier)` : un dossier sur un volume qui distingue les casses. Le dossier lui-même
  s'il l'est (ext4), sinon, sous macOS, une petite image « Case-sensitive APFS » créée et
  montée sous le dossier temporaire par `hdiutil` (sans droits d'administrateur, sans rien
  dans /Volumes), démontée à la fin. Sans l'un ni l'autre, le test est sauté avec la raison.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

TAILLE_IMAGE = "8m"
DELAI_S = 60


def confond_les_casses(dossier: Path) -> bool:
    """Mesure par écriture : un fichier créé, puis son nom en majuscules, même inode ?"""
    sonde = dossier / "sonde-casse-v2"
    sonde.write_text("")
    try:
        autre = dossier / "SONDE-CASSE-V2"
        return autre.exists() and os.path.samefile(sonde, autre)
    finally:
        sonde.unlink()


def insensible(dossier: Path) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    if not confond_les_casses(dossier):
        pytest.skip(f"{dossier} est sur un volume sensible à la casse")
    return dossier


def _hdiutil(*args: str) -> None:
    subprocess.run(["hdiutil", *args], check=True, capture_output=True, timeout=DELAI_S)


@contextlib.contextmanager
def sensible(dossier: Path) -> Iterator[Path]:
    """Un dossier sur un volume sensible à la casse (voir le module)."""
    dossier.mkdir(parents=True, exist_ok=True)
    if not confond_les_casses(dossier):
        yield dossier
        return
    if sys.platform != "darwin" or not shutil.which("hdiutil"):
        pytest.skip("aucun volume sensible à la casse sous la main")
    image, point = dossier / "sensible.dmg", dossier / "volume"
    point.mkdir()
    _hdiutil(
        "create", "-size", TAILLE_IMAGE, "-fs", "Case-sensitive APFS",
        "-volname", "empire-sonde", "-layout", "NONE", "-quiet", str(image),
    )  # fmt: skip
    _hdiutil(
        "attach", "-nobrowse", "-noverify", "-noautoopen",
        "-mountpoint", str(point), "-quiet", str(image),
    )  # fmt: skip
    try:
        racine = point / "essai"
        racine.mkdir()
        assert not confond_les_casses(racine), "l'image devait distinguer les casses"
        yield racine
    finally:
        try:
            _hdiutil("detach", str(point), "-quiet")
        except subprocess.CalledProcessError:
            _hdiutil("detach", str(point), "-force", "-quiet")
        image.unlink(missing_ok=True)

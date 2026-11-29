"""HP-4 : les copies réduites des montages des tests réels ont ce que leurs points d'entrée
importent.

Les tests réels de l'observateur et du flux tournent hors du bac, dans le vrai Hermes, sur une
copie réduite du harnais (`harnais_reduit` de `tests/observateur/hermes_reel.py` et de
`tests/flux/test_hermes_reel.py`). Depuis A4 (`evaluateur`) et A8 (`lecons`), ces copies
n'avaient plus ce que leurs points d'entrée importent : le plugin tombait en panne, et les
tests réels rougissaient pour une raison de montage (diagnostic de B1-a). Ce test tourne sous
le bac, sans Hermes ni `sandbox-exec`. Il construit chaque copie par la fonction même du
montage, puis, dans un sous-processus `python -I` qui n'a que la copie sur son chemin, joue
chaque point d'entrée du montage :

- copie de l'observateur (plugin `empire-observateur` de `test_tic_reel`, plugin d'essai de
  `test_crochet`) : `empire_harnais.flux.crochets`, `empire_harnais.observateur.crochets`,
  puis le chemin qui importe `empire_harnais.lecons` (`registres/ancre.py:285-295`) ;
- copie du flux (plugin `empire-observateur` de `test_le_plugin_tourne_dans_le_vrai_hermes`) :
  `empire_harnais.flux.crochets`. Ce montage ne copie pas l'observateur, à dessein : le tic
  l'importe sous garde et le dit introuvable (`flux/tic.py:127-131`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
MONTAGES = {
    "observateur": DEPOT / "tests" / "observateur" / "hermes_reel.py",
    "flux": DEPOT / "tests" / "flux" / "test_hermes_reel.py",
}
LECONS = "chemin des leçons (registres.ancre._controle_fiches)"
POINTS = {
    "observateur": (
        "empire_harnais.flux.crochets",
        "empire_harnais.observateur.crochets",
        LECONS,
    ),
    "flux": ("empire_harnais.flux.crochets",),
}
# Le sous-processus : la copie seule fournit empire_harnais. Le .venv du dépôt est éditable :
# son `.pth` met `src` sur le chemin, et cette entrée est retirée. Celui de l'export porte le
# paquet copié dans site-packages, à côté de yaml : il reste, et la copie, en tête, le masque.
# Chaque module du harnais chargé doit venir de la copie (`hors_copie`).
SONDE = r"""
import importlib, json, os, sys
copie = os.path.realpath(sys.argv[1])
point = sys.argv[2]
sys.path[:] = [copie] + [
    p
    for p in sys.path
    if os.path.basename(p) in ("site-packages", "dist-packages")
    or not os.path.isdir(os.path.join(p, "empire_harnais"))
]
rendu = {"erreur": None}
try:
    if point.startswith("chemin des le"):
        from empire_harnais.registres import ancre
        ancre._controle_fiches(None, "", {}, {})
    else:
        importlib.import_module(point)
except Exception as e:
    rendu["erreur"] = type(e).__name__ + " : " + str(e)[:300]
hors = []
for nom, module in list(sys.modules.items()):
    if nom == "empire_harnais" or nom.startswith("empire_harnais."):
        chemin = getattr(module, "__file__", None)
        if chemin is None:
            chemin = next(iter(getattr(module, "__path__", None) or []), "")
        if not os.path.realpath(chemin).startswith(copie + os.sep):
            hors.append(nom + " : " + str(chemin))
rendu["hors_copie"] = sorted(hors)
print(json.dumps(rendu, ensure_ascii=False))
"""


def _fonction_du_montage(montage: str):
    """`harnais_reduit` du montage, importée de son fichier, telle quelle."""
    spec = importlib.util.spec_from_file_location(
        f"montage_hp4_{montage}", MONTAGES[montage]
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.harnais_reduit


def _jouer(copie: Path, point: str, cwd: Path) -> list[str]:
    r = subprocess.run(
        [sys.executable, "-I", "-B", "-c", SONDE, str(copie), point],
        cwd=cwd,
        env={
            "HOME": os.environ.get("HOME", str(Path.home())),
            "PATH": "/usr/bin:/bin",
            "LANG": "fr_FR.UTF-8",
        },
        capture_output=True,
        text=True,
        timeout=120,
    )
    lignes = r.stdout.strip().splitlines()
    try:
        rendu = json.loads(lignes[-1])
    except (IndexError, ValueError):
        return [f"{point} : sonde illisible, code {r.returncode} : {r.stderr[-800:]}"]
    manques = [f"{point} : {rendu['erreur']}"] if rendu["erreur"] else []
    return manques + [f"{point} : hors de la copie : {h}" for h in rendu["hors_copie"]]


@pytest.mark.parametrize("montage", sorted(POINTS))
def test_hp4_la_copie_reduite_porte_ce_que_ses_points_d_entree_importent(
    tmp_path, montage
):
    """HP-4 : la copie réduite du montage, construite par sa propre fonction, importe ses
    points d'entrée dans un `python -I` qui n'a qu'elle sur son chemin."""
    copie = Path(_fonction_du_montage(montage)(tmp_path / montage))
    assert (copie / "empire_harnais" / "__init__.py").is_file(), (
        f"la fonction du montage {montage} ne rend pas un dossier src : {copie}"
    )
    manques = [m for point in POINTS[montage] for m in _jouer(copie, point, tmp_path)]
    assert manques == [], (
        f"la copie réduite du montage {montage} ({MONTAGES[montage].relative_to(DEPOT)}) "
        "n'a pas ce que ses points d'entrée importent : " + " ; ".join(manques)
    )

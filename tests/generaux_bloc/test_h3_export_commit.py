"""H3-7 (AP50) : controle/COMMIT d'un export porte le commit, et rapport_harnais ne refuse pas.

Tests d'acceptation de l'auteur neuf du paquet H3
([source privée], H3-7). Le soldat ne les
récrit pas.

Le geste est une épreuve : ces tests la font. Dans un dépôt git, un export du HEAD par
`git archive` (la voie de l'export figé) porte dans `src/empire_harnais/controle/COMMIT`
l'empreinte du HEAD, que `export-subst` y écrit ; `rapport_harnais`, lancé depuis l'export,
sans `.git`, rend cette empreinte. Sans `COMMIT` rempli ni `.git`, il refuse en nommant le
commit (le témoin). Depuis un export figé déjà fait (pas de `.git`), le fichier `COMMIT` du
paquet porte une empreinte, et `rapport_harnais` la rend. La roue qui emporte `COMMIT` se
prouve hors du bac par `tests/config/test_schema_embarque.py`, qui exige chaque fichier du
paquet dans la roue.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
RELATIF = Path("src") / "empire_harnais" / "controle" / "COMMIT"
EMPREINTE = re.compile(r"^[0-9a-f]{40}$")
GIT = shutil.which("git")
DANS_UN_DEPOT = (DEPOT / ".git").exists() and GIT is not None

SONDE = """
import json, sys
sys.path.insert(0, sys.argv[1])
import empire_harnais
from empire_harnais.controle import rapport
from empire_harnais.controle._commun import RefusControle
try:
    rendu = rapport.rapport_harnais({"modeles": {"controleur": None}})
except RefusControle as e:
    rendu = {"refus": str(e)}
rendu["paquet"] = empire_harnais.__file__
print(json.dumps(rendu))
"""


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [GIT, *args], cwd=DEPOT, capture_output=True, check=False, timeout=120
    )


def _exporter(cible: Path) -> str:
    tete = _git("rev-parse", "HEAD")
    assert tete.returncode == 0, tete.stderr.decode(errors="replace")
    archive = _git("archive", "--format=tar", "HEAD")
    assert archive.returncode == 0, archive.stderr.decode(errors="replace")[-2000:]
    cible.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(cible, filter="data")
    return tete.stdout.decode().strip()


def _sonder(export: Path) -> dict:
    fini = subprocess.run(
        [sys.executable, "-I", "-B", "-c", SONDE, str(export / "src")],
        cwd=export, capture_output=True, text=True, check=False, timeout=120,
    )  # fmt: skip
    assert fini.returncode == 0, fini.stderr[-3000:]
    rendu = json.loads(fini.stdout.strip().splitlines()[-1])
    assert Path(rendu.pop("paquet")).resolve().is_relative_to(export.resolve())
    return rendu


@pytest.mark.skipif(not DANS_UN_DEPOT, reason="hors d'un dépôt git : l'export figé")
def test_h3_7_l_export_du_head_porte_le_commit(tmp_path):
    export = tmp_path / "export"
    tete = _exporter(export)
    assert not (export / ".git").exists()
    assert (export / RELATIF).read_text(encoding="utf-8").strip() == tete


@pytest.mark.skipif(not DANS_UN_DEPOT, reason="hors d'un dépôt git : l'export figé")
def test_h3_7_rapport_harnais_lance_depuis_l_export_rend_le_commit(tmp_path):
    export = tmp_path / "export"
    tete = _exporter(export)
    rendu = _sonder(export)
    assert rendu.get("harnais_commit") == tete, rendu


@pytest.mark.skipif(not DANS_UN_DEPOT, reason="hors d'un dépôt git : l'export figé")
def test_h3_7_temoin_sans_commit_rempli_ni_git_le_refus_nomme_le_commit(tmp_path):
    export = tmp_path / "export"
    _exporter(export)
    (export / RELATIF).write_text("$Format:%H$\n", encoding="utf-8")
    rendu = _sonder(export)
    assert "refus" in rendu and "commit" in rendu["refus"], rendu


@pytest.mark.skipif(
    DANS_UN_DEPOT, reason="dans un dépôt git : l'export se fait plus haut"
)
def test_h3_7_un_export_fige_porte_son_commit():
    from empire_harnais.controle import rapport

    texte = rapport.FICHIER_COMMIT.read_text(encoding="utf-8").strip()
    assert EMPREINTE.match(texte), texte
    assert (
        rapport.rapport_harnais({"modeles": {"controleur": None}})["harnais_commit"]
        == texte
    )

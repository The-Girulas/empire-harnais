"""R39, part de J5 · l'essai à deux valeurs des clés `depot.*` (lot L2)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.depot import depot, fuites, regles, sensibles
from empire_harnais.depot import reglages as rg

from .conftest import ecrire, git


def _avec(reglages: dict, **depot_valeurs) -> dict:
    return config.fusionner(reglages, {"depot": depot_valeurs})


def test_r39_depot__branche(tmp_path, reglages):
    # depot.py:83 : la branche donnée à `git init`, lue par depot.preparer.
    branches = []
    for nom in ("main", "tronc"):
        r = _avec(
            reglages,
            branche=nom,
            git_dir=str(tmp_path / nom / "h.git"),
        )
        assert depot.preparer(r).accepte
        sortie = git(
            tmp_path / nom / "h.git",
            Path(reglages["chemins"]["hermes"]),
            "symbolic-ref",
            "HEAD",
        ).stdout.strip()
        branches.append(sortie)
    assert branches == ["refs/heads/main", "refs/heads/tronc"]


def test_r39_depot__delai_s(tmp_path, reglages, monkeypatch):
    # depot.py:65 : le délai donné à chaque git. Un git qui met 3 s (simulé, sans attente).
    vrai = subprocess.run

    def lent(argv, *args, **kw):
        if kw.get("timeout") is not None and kw["timeout"] < 3:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return vrai(argv, *args, **kw)

    monkeypatch.setattr(subprocess, "run", lent)
    court = depot.preparer(_avec(reglages, delai_s=1))
    long = depot.preparer(_avec(reglages, delai_s=60))
    assert not court.accepte
    assert [r.type for r in court.refus] == ["emplacement"]
    assert "TimeoutExpired" in court.refus[0].detail
    assert long.accepte
    assert long.refus == []


def test_r39_depot__exclus(reglages):
    # regles.py:95 : les exclus de l'utilisateur closent le texte des règles.
    avec = regles.rendre(_avec(reglages, exclus=["/skills/prive/"]))
    sans = regles.rendre(_avec(reglages, exclus=[]))
    assert avec.rstrip("\n").endswith("/skills/prive/")
    assert "/skills/prive/" not in sans
    assert sans.rstrip("\n").endswith(
        "# 5. Les exclus de l'utilisateur (depot.exclus)."
    )


def test_r39_depot__git_dir(tmp_path, reglages):
    # reglages.py:79 : le dossier git du mode ensemble, choisi par cibles().
    a = tmp_path / "a" / "h.git"
    b = tmp_path / "b" / "h.git"
    (ca,) = rg.cibles(_avec(reglages, git_dir=str(a)))
    (cb,) = rg.cibles(_avec(reglages, git_dir=str(b)))
    assert ca.fichier_regles == a / "info" / "exclude"
    assert cb.fichier_regles == b / "info" / "exclude"
    assert ca.fichier_regles != cb.fichier_regles


def test_r39_depot__gitleaks(tmp_path, reglages):
    # fuites.py:113 : le programme du scan. Le vrai gitleaks lit ; un chemin absent est un refus.
    ecrire(tmp_path / "x", "a.txt")
    reel = shutil.which("gitleaks")
    if reel is None:
        pytest.skip("gitleaks binary not on PATH")
    assert fuites.scanner_dossier(tmp_path / "x", _avec(reglages, gitleaks=reel)) == []
    absent = _avec(reglages, gitleaks=str(tmp_path / "rien"))
    try:
        fuites.scanner_dossier(tmp_path / "x", absent)
    except fuites.ScanImpossible as exc:
        refus = str(exc)
    else:
        refus = None
    assert refus is not None
    assert "gitleaks" in refus or "rien" in refus


def test_r39_depot__mode(tmp_path, reglages):
    # reglages.py:34 : ensemble, un seul dépôt et des règles dans info/exclude ; distribution,
    # un dépôt par profil et un .gitignore dans chacun.
    ensemble = rg.cibles(_avec(reglages, mode="ensemble"))
    distribution = rg.cibles(_avec(reglages, mode="distribution"))
    assert [c.profil for c in ensemble] == [None]
    assert ensemble[0].fichier_regles.name == "exclude"
    assert sorted(c.profil for c in distribution) == ["chasseur", "default", "poste"]
    assert {c.fichier_regles.name for c in distribution} == {".gitignore"}


def test_r39_depot__permis(reglages):
    # regles.py:50 : la liste permise rouvre ce qu'elle nomme, et seulement cela.
    avec = regles.rendre(_avec(reglages, permis=["monplugin/"]))
    sans = regles.rendre(_avec(reglages, permis=["autre/"]))
    assert "!/monplugin/" in avec
    assert "!/monplugin/" not in sans
    assert "!/autre/" in sans
    assert "!/autre/" not in avec


def test_r39_depot__sensibles(reglages):
    # sensibles.py:47 : les motifs rangent un chemin dans une nature, ou ne le rangent pas.
    un = _avec(reglages, sensibles={"secret": ["coffre.txt"]})
    deux = _avec(reglages, sensibles={"secret": ["autre.txt"]})
    assert sensibles.nature("coffre.txt", un) == "secret"
    assert sensibles.nature("coffre.txt", deux) is None
    assert sensibles.nature("autre.txt", deux) == "secret"

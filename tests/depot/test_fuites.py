"""Le scan gitleaks : un faux secret planté est trouvé, un ${VAR} passe, et chaque façon dont
gitleaks rendrait « rien trouvé » sans avoir lu (scan à vide) est un refus."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.depot import fuites
from empire_harnais.depot.git import Git

from .conftest import besoin_git, besoin_gitleaks, ecrire, secret_factice

pytestmark = [besoin_git, besoin_gitleaks]


def test_un_faux_secret_plante_est_trouve_sans_sa_valeur(tmp_path, reglages):
    jeton = secret_factice()
    ecrire(tmp_path / "x", "skills/demo/SKILL.md", f"jeton : {jeton}\n")
    (fuite,) = fuites.scanner_dossier(tmp_path / "x", reglages)
    assert (fuite.regle, fuite.fichier, fuite.ligne) == (
        "github-pat",
        "skills/demo/SKILL.md",
        1,
    )
    assert jeton not in repr(fuite) and jeton not in fuite.ligne_texte()


def test_une_reference_posee_passe(tmp_path, reglages):
    ecrire(tmp_path / "x", "config.yaml", "model:\n  api_key: ${OPENROUTER_API_KEY}\n")
    assert fuites.scanner_dossier(tmp_path / "x", reglages) == []


def test_un_fichier_de_reglages_gitleaks_dans_la_cible_est_refuse(tmp_path, reglages):
    ecrire(tmp_path / "x", ".gitleaks.toml", "[allowlist]\npaths = ['.*']\n")
    with pytest.raises(fuites.ScanImpossible, match="gitleaks"):
        fuites.scanner_dossier(tmp_path / "x", reglages)


def test_gitleaks_introuvable_est_un_refus(tmp_path, reglages):
    ecrire(tmp_path / "x", "a.txt")
    absent = config.fusionner(reglages, {"depot": {"gitleaks": str(tmp_path / "rien")}})
    with pytest.raises(fuites.ScanImpossible):
        fuites.scanner_dossier(tmp_path / "x", absent)


def test_un_dossier_vide_ou_absent_est_un_refus(tmp_path, reglages):
    with pytest.raises(fuites.ScanImpossible):
        fuites.scanner_dossier(tmp_path / "absent", reglages)


def _depot(tmp_path: Path, env_git) -> Git:
    arbre = tmp_path / "arbre"
    ecrire(arbre, "a.yaml", "a: 1\n")
    git_dir = tmp_path / "d.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(git_dir)], check=True
    )
    g = Git(git_dir=git_dir, work_tree=arbre)
    g.run("config", "core.bare", "false")
    g.run("add", "-A")
    g.run("commit", "-q", "-m", "a")
    return g


def test_l_historique_est_scanne_commit_par_commit(tmp_path, reglages, env_git):
    g = _depot(tmp_path, env_git)
    assert fuites.scanner_historique(g, "HEAD", reglages) == []
    ecrire(g.work_tree, "b.yaml", f"jeton: {secret_factice(3)}\n")
    g.run("add", "-A")
    g.run("commit", "-q", "-m", "b")
    (fuite,) = fuites.scanner_historique(g, "HEAD", reglages)
    assert fuite.fichier == "b.yaml" and fuite.commit


def test_une_plage_que_gitleaks_ne_lit_pas_est_un_refus(tmp_path, reglages, env_git):
    """gitleaks rend 0 et « no leaks found » sur une plage invalide : relevé le 28/10 (8.30.1)."""
    g = _depot(tmp_path, env_git)
    with pytest.raises(fuites.ScanImpossible):
        fuites.scanner_historique(g, "HEAD~5..HEAD~4", reglages)

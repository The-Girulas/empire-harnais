"""Intégration de la vague 1 de J3, paquet C8 : les parades de deux mineures de sûreté, ajoutées par
le soldat de l'intégration. Les tests de l'auteur et du soldat de C8 restent tels quels.

Mineures du Contrôleur de C8 ([source privée] de la campagne) :
- C8-6 : le motif du nom jugé par `re.match`, où `$` admet un saut de ligne final. Hermes ramène
  « forge\\n » à « forge » (hermes_cli/profiles.py:382), puis K28 lève après la création ;
- C8-7 : seul le dernier élément d'un chemin copié passait par `lstat`. Un dossier `memories` en
  lien symbolique était suivi pour `memories/MEMORY.md`.

Chaque refus : code 1, avant tout geste, même avec `--executer`.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from .conftest import creer, etat, fiche_clone, fiche_forge, journal


def _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path) -> str:
    avant = etat(hermes)
    code, d = creer(capsys, fiche, cfg, "--executer")
    assert code == 1, d
    assert d["donnees"]["refus"]
    assert journal(tmp_path) == [] and etat(hermes) == avant
    return " ".join(d["donnees"]["refus"])


# ---------------------------------------------------------------- C8-6 : le nom


@pytest.mark.parametrize("nom", ["forge\n", "forge-essai\n"])
def test_un_nom_qui_porte_un_saut_de_ligne_est_refuse(
    nom, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = ecrire_fiche(fiche_forge(source_forge, profil=nom))
    refus = _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)
    assert "un nom hors de" in refus
    assert not os.path.lexists(hermes / "profiles" / nom.strip())


# ---------------------------------------------------------------- C8-7 : un lien sur le chemin


def test_un_dossier_memories_en_lien_n_est_pas_suivi(
    capsys, cfg, ecrire_fiche, poste, hermes, tmp_path
):
    """Le clone de la Poste, dont `memories` est un lien vers un autre dossier : refusé."""
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    (ailleurs / "MEMORY.md").write_text("Mémoire d'ailleurs.\n")
    shutil.rmtree(poste / "memories")
    os.symlink(ailleurs, poste / "memories")
    refus = _refus_sans_geste(
        capsys, cfg, ecrire_fiche(fiche_clone()), hermes, tmp_path
    )
    assert "memories" in refus and "lien symbolique" in refus


def test_un_dossier_de_skills_en_lien_n_est_pas_suivi(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    """Une recrue dont `skills/empire` est un lien : `skills/empire/fiche-arme-forge/` refusé."""
    ailleurs = tmp_path / "ailleurs"
    shutil.move(source_forge / "skills" / "empire", ailleurs)
    os.symlink(ailleurs, source_forge / "skills" / "empire")
    fiche = ecrire_fiche(fiche_forge(source_forge, reglages=None, routines=None))
    refus = _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)
    assert "skills/empire" in refus and "lien symbolique" in refus


def test_garde_une_source_atteinte_par_un_lien_passe(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    """La racine de la source peut être atteinte par un lien : seul l'intérieur compte."""
    lien = tmp_path / "lien-vers-forge"
    os.symlink(source_forge, lien)
    fiche = ecrire_fiche(fiche_forge(Path(lien), reglages=None, routines=None))
    code, d = creer(capsys, fiche, cfg)
    assert code == 0, d

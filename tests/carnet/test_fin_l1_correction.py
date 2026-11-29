"""Correction de L1 : le gabarit du carnet survit à la réécriture du skill patron.

Bloquant du Contrôleur (L1-11) : `patron.skill.ecrire` retire tout fichier que
`patron.skill.rendre` ne connaît pas ; le gabarit du carnet disparaissait du skill.
Spécification : [source privée] (L1-11 et
« Les branchements », skill patron).
"""

from __future__ import annotations

import yaml

from empire_harnais.carnet import gabarit as gabarit_carnet
from empire_harnais.carnet.gabarit import texte
from empire_harnais.patron import skill

from .conftest import GABARIT, RACINE

CHEMIN = "templates/carnet-de-marche.yaml"


def test_fin_l1_correction_l_ecrivain_du_skill_connait_le_gabarit():
    fichiers = skill.rendre()
    assert CHEMIN in fichiers
    assert fichiers[CHEMIN] == texte()
    assert yaml.safe_load(fichiers[CHEMIN]) == gabarit_carnet()


def test_fin_l1_correction_la_reecriture_du_skill_garde_le_gabarit(tmp_path):
    cible = tmp_path / "patron"
    skill.ecrire(cible, hermes=tmp_path / "hermes")
    assert (cible / CHEMIN).read_text(encoding="utf-8") == texte()
    skill.ecrire(cible, hermes=tmp_path / "hermes")
    assert (cible / CHEMIN).read_text(encoding="utf-8") == texte()
    assert skill.comparer(cible) == []


def test_fin_l1_correction_le_gabarit_du_depot_est_celui_de_l_ecrivain():
    assert GABARIT == RACINE / "skills" / "patron" / CHEMIN
    assert GABARIT.is_file(), f"gabarit absent : {GABARIT}"
    assert GABARIT.read_text(encoding="utf-8") == skill.rendre()[CHEMIN]

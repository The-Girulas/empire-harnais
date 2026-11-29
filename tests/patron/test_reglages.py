"""Changer une valeur dans empire.yaml change le comportement (INTERFACES § 2)."""

from __future__ import annotations

from pathlib import Path

from empire_harnais.patron.controle_etape import verifier_sortie
from empire_harnais.config import charger
from empire_harnais.patron.reglages import lire

from .exemples import copie


def _fichier(tmp_path: Path, texte: str) -> Path:
    chemin = tmp_path / "empire.yaml"
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def test_defaut_du_module_sans_reglage():
    assert lire({}, "patron.boucle_max_tours") == 3
    assert lire(None, "patron.controle_carte_portes") == ["P2", "P4"]


def test_le_fichier_de_l_utilisateur_gagne(tmp_path):
    reglages = charger(_fichier(tmp_path, "patron:\n  boucle_max_tours: 5\n"))
    assert lire(reglages, "patron.boucle_max_tours") == 5
    assert lire(reglages, "patron.controle_carte_portes") == ["P2", "P4"]


def test_borne_de_boucle(tmp_path, sorties, dossier):
    sortie = copie(sorties[2])
    sortie["tour"] = 4
    assert verifier_sortie(2, sortie, reglages={}, base=dossier) != []
    reglages = charger(_fichier(tmp_path, "patron:\n  boucle_max_tours: 5\n"))
    assert verifier_sortie(2, sortie, reglages=reglages, base=dossier) == []


def test_borne_propre_a_p4(tmp_path, sorties, dossier):
    sortie = copie(sorties[7])
    sortie["tour"] = 4
    reglages = charger(_fichier(tmp_path, "patron:\n  boucle_max_tours: 5\n"))
    assert verifier_sortie(7, sortie, reglages=reglages, base=dossier) == [
        "boucle bornée : tour 4 au-delà de 3, remonter à l'orchestrateur"]
    reglages = charger(_fichier(tmp_path, "patron:\n  p4_tours_max: 4\n"))
    assert verifier_sortie(7, sortie, reglages=reglages, base=dossier) == []


def test_portes_de_controle_carte(tmp_path, sorties, dossier):
    sortie = copie(sorties[7])
    del sortie["carte_brouillard"]
    assert verifier_sortie(7, sortie, reglages={}, base=dossier) != []
    reglages = charger(_fichier(tmp_path, "patron:\n  controle_carte_portes: [P2]\n"))
    assert verifier_sortie(7, sortie, reglages=reglages, base=dossier) == []


def test_seuil_d_un_outil(tmp_path, sorties, dossier):
    sortie = copie(sorties[6])
    del sortie["outils"]["premortem"]
    assert verifier_sortie(6, sortie, reglages={}, base=dossier) != []
    texte = "patron:\n  outils_obligatoires_des:\n    premortem: D2\n"
    reglages = charger(_fichier(tmp_path, texte))
    assert verifier_sortie(6, sortie, reglages=reglages, base=dossier) == []


def test_mentions_interdites(tmp_path, sorties, dossier):
    sortie = copie(sorties[7])
    sortie["jalons"] = ["TBD"]
    assert verifier_sortie(7, sortie, reglages={}, base=dossier) == []
    reglages = charger(_fichier(tmp_path, "patron:\n  mentions_interdites: [TBD]\n"))
    assert verifier_sortie(7, sortie, reglages=reglages, base=dossier) == [
        "mention interdite : « TBD » (jalons[0])"
    ]


def test_en_une_ligne(tmp_path, dossier):
    sortie = {
        "etape": 6,
        "niveau": "quete",
        "sources": ["carte t_1"],
        "une_ligne": "option B",
    }
    assert verifier_sortie(6, sortie, reglages={}, base=dossier) != []
    texte = "patron:\n  niveaux:\n    quete:\n      en_une_ligne: [3, 5, 6]\n"
    reglages = charger(_fichier(tmp_path, texte))
    assert verifier_sortie(6, sortie, reglages=reglages, base=dossier) == []


def test_options_minimum_lu_dans_decision(tmp_path, sorties, dossier):
    sortie = copie(sorties[6])
    reglages = charger(_fichier(tmp_path, "decision:\n  options_min:\n    D1: {options: 4}\n"))
    assert verifier_sortie(6, sortie, reglages=reglages, base=dossier) == [
        "trop peu : options a 3 éléments, 4 exigés au palier D1"
    ]


def test_terrains_permis_lus_dans_le_reglage(tmp_path, sorties, dossier):
    sortie = copie(sorties[1])
    sortie["terrain"] = "chaotique"
    texte = "patron:\n  classement:\n    terrains: [clair, complique, complexe]\n"
    reglages = charger(_fichier(tmp_path, texte))
    assert verifier_sortie(1, sortie, reglages=reglages, base=dossier) == [
        "valeur non permise : terrain = « chaotique » (permis : clair, complique, complexe)"]

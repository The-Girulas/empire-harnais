"""C8-1, C8-2, C8-14 : la commande, ses codes, la sortie, l'à blanc, le module seul.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.cli import construire

from .conftest import (
    creer,
    etat,
    fiche_clone,
    fiche_forge,
    journal,
    lancer,
)


def test_c8_1_la_commande_est_enregistree():
    try:
        args = construire().parse_args(["creation", "creer", "fiche.yaml", "--executer", "--json"])  # fmt: skip
    except SystemExit as e:
        pytest.fail(
            f"`empire creation creer` est inconnue de la ligne de commande (code {e.code})"
        )
    assert callable(args.func)


def test_c8_1_la_sortie_json_a_la_forme_de_l_interface(
    capsys, cfg, ecrire_fiche, source_forge, hermes
):
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg)
    assert code == 0, d
    assert set(d) >= {"code", "lignes", "donnees"}
    assert isinstance(d["lignes"], list) and d["lignes"]
    donnees = d["donnees"]
    assert set(donnees) >= {"profil", "gestes", "refus", "echec"}
    assert donnees["profil"] == "forge"
    assert donnees["refus"] == [] and donnees["echec"] == ""
    assert donnees["gestes"]
    for g in donnees["gestes"]:
        # Correction A de l'intégration de la vague 2 (arbitrages 3 et 7) : le genre `config`,
        # la pose du terminal et de approvals.deny dans config.yaml.
        assert g["genre"] in ("hermes", "copie", "verification", "config"), g
        if g["genre"] == "hermes":
            assert g["argv"] and all(isinstance(a, str) for a in g["argv"])
        elif g["genre"] == "copie":
            assert os.path.isabs(g["source"]) and os.path.isabs(g["cible"])
        elif g["genre"] == "config":
            assert os.path.isabs(g["cible"]) and g["cible"].endswith("/config.yaml")
            assert isinstance(g.get("terminal", {}), dict)
            assert all(isinstance(m, str) for m in g.get("approvals_deny", []))
            assert "terminal" in g or g.get("approvals_deny")
        else:
            assert isinstance(g["titre"], str) and g["titre"]


FORMES_REFUSEES = {
    "yaml illisible": "profil: [forge\n",
    "pas une table": "- profil: forge\n",
    "clé inconnue": {"profil": "forge", "description": "La Forge.", "jeton": "x"},
    "ni profil ni clone": {"description": "Sans nom."},
    "profil et clone": {"profil": "forge", "clone_de": "poste", "description": "Les deux."},
    "recrue sans description": {"profil": "forge"},
    "recrue à description vide": {"profil": "forge", "description": "  "},
    "fichiers sans source": {"profil": "forge", "description": "La Forge.",
                             "fichiers": ["SOUL.md"]},
    "clone avec source": {"clone_de": "poste", "source": "/tmp"},
    "clone avec fichiers": {"clone_de": "poste", "fichiers": ["SOUL.md"]},
    "clone avec routines": {"clone_de": "poste",
                            "routines": [{"nom": "r", "horaire": "every 1h"}]},
    "clé de routine inconnue": {"profil": "forge", "description": "La Forge.",
                                "routines": [{"nom": "r", "horaire": "every 1h",
                                              "script": "x.py"}]},
}  # fmt: skip


@pytest.mark.parametrize("cas", sorted(FORMES_REFUSEES))
def test_c8_1_une_fiche_hors_de_sa_forme_rend_2(
    cas, capsys, cfg, ecrire_fiche, hermes, tmp_path
):
    avant = etat(hermes)
    code, d = creer(capsys, ecrire_fiche(FORMES_REFUSEES[cas]), cfg, "--executer")
    assert code == 2, d
    assert d["donnees"]["refus"], "le refus doit se dire"
    assert journal(tmp_path) == [] and etat(hermes) == avant


@pytest.mark.parametrize("genre", ["recrue", "clone"])
def test_c8_2_a_blanc_rien_n_est_lance_ni_ecrit(
    genre, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = fiche_forge(source_forge) if genre == "recrue" else fiche_clone()
    avant = etat(hermes)
    code, d = creer(capsys, ecrire_fiche(fiche), cfg)
    assert code == 0, d
    assert any(g["genre"] == "hermes" for g in d["donnees"]["gestes"])
    assert journal(tmp_path) == [], "à blanc, la commande hermes n'est jamais appelée"
    assert etat(hermes) == avant, "à blanc, rien n'est écrit sous la racine de Hermes"
    assert not (tmp_path / "alias").exists()


def test_c8_2_le_texte_nomme_chaque_commande(capsys, cfg, ecrire_fiche, source_forge):
    code, sortie = lancer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg)
    assert code == 0, sortie
    assert "hermes -p default profile create forge" in sortie
    assert "hermes -p forge status" in sortie


def test_c8_14_le_module_n_a_ni_defauts_ni_cle_neuve(cfg):
    module = importlib.import_module("empire_harnais.creation")
    dossier = Path(module.__file__).resolve().parent
    assert dossier.name == "creation"
    assert not (dossier / "defauts.yaml").exists()
    modules, erreurs = config.defauts_modules()
    assert "creation" not in modules and erreurs == []
    config.charger(cfg)  # le chargeur accepte toujours un empire.yaml sans clé neuve

"""Tests d'acceptation de C3, critères C3-9, C3-17 et C3-18 : la commande et la doc.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`).
"""

from __future__ import annotations

import argparse

from .arbre import RACINE_DEPOT, analyseur, lancer

ACTIONS = ("recenser", "ecarts", "controle-ajouts", "audit")


def test_c3_17_la_commande_pose_ses_quatre_actions():
    parser = analyseur()
    racine = next(
        a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
    )
    armurerie = racine.choices["armurerie"]
    actions = next(
        a for a in armurerie._actions if isinstance(a, argparse._SubParsersAction)
    )
    assert set(actions.choices) >= set(ACTIONS)


def test_c3_17_un_config_nomme_absent_rend_2(tmp_path):
    absent = str(tmp_path / "absent.yaml")
    registre = tmp_path / "armurerie.md"
    registre.write_text(
        "---\nregistre: armurerie\nredacteur: default\n---\n", encoding="utf-8"
    )
    assert lancer("recenser", "--config", absent, "--sortie", str(tmp_path / "s")) == 2
    assert (
        lancer("controle-ajouts", "--config", absent, "--registre", str(registre)) == 2
    )
    assert not (tmp_path / "s" / "catalogue.json").exists()


def test_c3_18_la_doc_nomme_les_actions_la_cle_et_le_lieu():
    doc = (RACINE_DEPOT / "docs" / "armurerie.md").read_text(encoding="utf-8")
    for action in ACTIONS:
        assert action in doc, action
    assert "extensions.armurerie" in doc
    assert "dashboard/manifest.json" in doc

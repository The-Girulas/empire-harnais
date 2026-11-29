"""Tests d'acceptation de C5, critères C5-9 à C5-11 : la commande, la doc, et le module qui ne
touche qu'à lui.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`).
"""

from __future__ import annotations

import argparse
import re

from .montage import DOC, MODULE, RAISONS, TESTS, analyseur, module

TIRETS = (chr(0x2014), chr(0x2013))  # le cadratin et le demi-cadratin
IMPORTS_INTERDITS = re.compile(
    r"^\s*(?:import|from)\s+"
    r"(subprocess|socket|sqlite3|urllib|http|requests|hermes_cli|cerveau)\b",
    re.M,
)


def _fichiers_du_module():
    module()
    fichiers = sorted(MODULE.rglob("*.py"))
    assert MODULE / "cli.py" in fichiers, "la commande vit dans citations/cli.py"
    return fichiers


# ---------------------------------------------------------------- C5-9


def test_c5_9_la_commande_pose_verifier():
    parser = analyseur()
    racine = next(
        a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
    )
    citations = racine.choices["citations"]
    actions = next(
        a for a in citations._actions if isinstance(a, argparse._SubParsersAction)
    )
    assert "verifier" in actions.choices


# ---------------------------------------------------------------- C5-10


def test_c5_10_la_doc():
    doc = DOC.read_text(encoding="utf-8")
    attendus = (
        "empire citations verifier",
        "`fait`",
        "`source`",
        "`citation`",
        "grounded-citations",
        "chemins.hermes",
        "chemins.personnel",
        "chemins.banc_cache",
        "R48",
        *RAISONS,
    )
    assert [x for x in attendus if x not in doc] == []


# ---------------------------------------------------------------- C5-11


def test_c5_11_aucun_defauts_yaml():
    _fichiers_du_module()
    assert sorted(MODULE.rglob("defauts.yaml")) == []


def test_c5_11_aucun_import_interdit():
    trouves = {
        f.name: IMPORTS_INTERDITS.findall(f.read_text(encoding="utf-8"))
        for f in _fichiers_du_module()
    }
    assert {nom: x for nom, x in trouves.items() if x} == {}


def test_c5_11_aucun_tiret_cadratin():
    fichiers = [*_fichiers_du_module(), DOC, *sorted(TESTS.glob("*.py"))]
    assert DOC.is_file(), "docs/citations.md"
    avec_tiret = [
        str(f)
        for f in fichiers
        if any(t in f.read_text(encoding="utf-8") for t in TIRETS)
    ]
    assert avec_tiret == []

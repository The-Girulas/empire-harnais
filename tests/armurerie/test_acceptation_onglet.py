"""Tests d'acceptation de C3, critères C3-7 et C3-8 : l'onglet de l'Armurerie (R43, R39).

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). L'onglet est un plugin de tableau de bord
de Hermes : `~/.hermes/hermes-agent/website/docs/user-guide/features/extending-the-dashboard.md`,
lignes 364, 427 à 485 et 818 à 832.
"""

from __future__ import annotations

import json
import re

from .arbre import arbre_simple, catalogue, empire_yaml, ids, modeles, recenser

APPELS_RESEAU = ("fetch(", "XMLHttpRequest", "WebSocket", "import(")


def test_c3_7_l_onglet_est_un_plugin_de_tableau_de_bord(tmp_path):
    hermes = arbre_simple(tmp_path)
    sortie = tmp_path / "sortie"
    config = empire_yaml(tmp_path, hermes, onglet=True)
    assert recenser(config, sortie, "--modeles", str(modeles(tmp_path))) == 0

    manifeste = json.loads(
        (sortie / "onglet" / "dashboard" / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifeste["name"] == "armurerie"
    assert manifeste["label"] == "Armurerie"
    assert manifeste["tab"]["path"] == "/armurerie"
    assert manifeste["entry"] == "dist/index.js"
    assert "api" not in manifeste

    paquet = (sortie / "onglet" / "dashboard" / "dist" / "index.js").read_text(
        encoding="utf-8"
    )
    assert re.search(r"__HERMES_PLUGINS__\.register\(\s*[\"']armurerie[\"']", paquet)
    for ident in ids(catalogue(sortie)):
        assert ident in paquet, ident
    for appel in APPELS_RESEAU:
        assert appel not in paquet, appel


def test_c3_8_l_onglet_coupe(tmp_path):
    hermes = arbre_simple(tmp_path)
    declaration = str(modeles(tmp_path))
    avec = empire_yaml(tmp_path, hermes, onglet=True, nom="avec.yaml")
    sans = empire_yaml(tmp_path, hermes, onglet=False, nom="sans.yaml")

    assert recenser(avec, tmp_path / "avec", "--modeles", declaration) == 0
    assert recenser(sans, tmp_path / "sans", "--modeles", declaration) == 0

    assert (tmp_path / "avec" / "onglet" / "dashboard" / "manifest.json").is_file()
    assert not (tmp_path / "sans" / "onglet").exists()
    assert (tmp_path / "avec" / "catalogue.json").read_bytes() == (
        tmp_path / "sans" / "catalogue.json"
    ).read_bytes()

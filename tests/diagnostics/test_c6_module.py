"""C6-16 : le module ne touche qu'à lui, et sa doc dit ce qu'il fait.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from .montage import module

RACINE = Path(__file__).resolve().parents[2]
DOC = RACINE / "docs" / "diagnostics.md"

CODES = (
    "date_hors_format",
    "date_impossible",
    "citation_sans_adresse",
    "citation_sans_consultation",
    "chronologie_sans_source",
    "piece_hors_format",
    "lien_mort",
    "lien_injoignable",
    "ecriture_desequilibree",
    "montants_manquants",
    "montant_illisible",
)


def _dossier_du_module() -> Path:
    return Path(module().__file__).resolve().parent


def test_c6_16_le_module_vit_dans_src_empire_harnais_diagnostics():
    assert _dossier_du_module() == RACINE / "src" / "empire_harnais" / "diagnostics"
    assert (_dossier_du_module() / "cli.py").is_file()


def test_c6_16_aucun_defauts_yaml():
    assert not (_dossier_du_module() / "defauts.yaml").exists()


def test_c6_16_aucune_ecriture_au_flux():
    for fichier in sorted(_dossier_du_module().rglob("*.py")):
        texte = fichier.read_text(encoding="utf-8")
        assert not re.search(r'"source": "', texte), fichier.name
        assert not re.search(r"^SOURCE[A-Z_]* = \"", texte, re.M), fichier.name


def test_c6_16_la_doc_existe():
    assert DOC.is_file(), "docs/diagnostics.md manque"


@pytest.mark.parametrize(
    "mot",
    [
        "juriste",
        "tresorier",
        "eclaireur",
        "empire diagnostics verifier",
        "apres_ecriture",
        "formater",
        "hledger",
        *CODES,
    ],
)
def test_c6_16_la_doc_nomme(mot):
    assert DOC.is_file(), "docs/diagnostics.md manque"
    assert mot in DOC.read_text(encoding="utf-8"), mot

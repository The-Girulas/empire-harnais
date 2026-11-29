"""C11-12 : les docs disent le branchement du diagnostic à chaque écriture.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
INTERFACES = RACINE / "docs" / "INTERFACES.md"
DOC = RACINE / "docs" / "diagnostics.md"
SECTION_BRANCHEMENT = "## Le branchement à chaque écriture"


def _texte(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8")


def _section(texte: str, tete: str) -> str:
    """Les lignes de la section `tete` (une ligne qui commence par elle), jusqu'au titre de
    niveau 2 suivant ; vide si elle manque."""
    lignes = texte.splitlines()
    for i, ligne in enumerate(lignes):
        if ligne.startswith(tete):
            fin = next(
                (j for j in range(i + 1, len(lignes)) if lignes[j].startswith("## ")),
                len(lignes),
            )
            return "\n".join(lignes[i:fin])
    return ""


def _ligne_du_module(module: str) -> str:
    lignes = [
        x for x in _texte(INTERFACES).splitlines() if x.startswith(f"| {module} |")
    ]
    assert len(lignes) == 1, f"la ligne « {module} » du § 1 : {len(lignes)} trouvées"
    return lignes[0]


def _section_8() -> str:
    section = _section(_texte(INTERFACES), "## 8.")
    assert section, "le § 8 de docs/INTERFACES.md manque"
    return section


# ---------------------------------------------------------------- docs/INTERFACES.md, § 1


def test_c11_12_la_ligne_diagnostics_nomme_le_crochet():
    ligne = _ligne_du_module("diagnostics")
    assert "src/empire_harnais/diagnostics/crochet.py" in ligne
    assert "C11" in ligne


def test_c11_12_la_ligne_diagnostics_ne_dit_plus_reste_a_faire():
    assert "reste à faire" not in _ligne_du_module("diagnostics")


def test_c11_12_la_ligne_portes_nomme_c11():
    assert "C11" in _ligne_du_module("portes")


# ---------------------------------------------------------------- docs/INTERFACES.md, § 8


def test_c11_12_le_paragraphe_8_dit_sept_crochets():
    assert "sept crochets" in _section_8()


@pytest.mark.parametrize(
    "mot",
    [
        "transform_tool_result",
        "empire_harnais.diagnostics.crochet.Crochet",
        "PanneDiagnostic",
        "diagnostics_empire",
    ],
)
def test_c11_12_le_paragraphe_8_nomme(mot):
    assert mot in _section_8(), mot


def test_c11_12_le_manifeste_n_a_plus_deux_sortes():
    assert "nomme les deux sortes de crochets" not in _section_8()


# ---------------------------------------------------------------- docs/diagnostics.md


def test_c11_12_la_doc_a_sa_section_du_branchement():
    assert _section(_texte(DOC), SECTION_BRANCHEMENT), (
        f"docs/diagnostics.md n'a pas la section « {SECTION_BRANCHEMENT} »"
    )


@pytest.mark.parametrize(
    "mot",
    [
        "pre_tool_call",
        "transform_tool_result",
        "diagnostics_empire",
        ".obsidian",
        "PanneDiagnostic",
        "profils.suffixe_essai",
        "OCTETS_MAX",
        "ATTENTE_MAX",
        "zones_interdites",
    ],
)
def test_c11_12_la_section_du_branchement_nomme(mot):
    section = _section(_texte(DOC), SECTION_BRANCHEMENT)
    assert section, f"docs/diagnostics.md n'a pas la section « {SECTION_BRANCHEMENT} »"
    assert mot in section, mot


def test_c11_12_hors_du_module_ne_porte_plus_le_branchement():
    section = _section(_texte(DOC), "## Hors du module")
    puces = [
        x for x in section.splitlines() if re.match(r"^\s*[-*+]\s+Le branchement", x)
    ]
    assert puces == [], puces

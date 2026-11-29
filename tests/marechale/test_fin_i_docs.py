"""Paquet I, I-15 : la doc dit les jetons, la référence, les deux commandes, le terminal par
général et la limite d'outils par général.

Tests d'acceptation de l'auteur neuf ([source privée]).
"""

from __future__ import annotations

from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"


def _section(texte: str, titre: str) -> str | None:
    lignes = texte.splitlines()
    if titre not in lignes:
        return None
    debut = lignes.index(titre) + 1
    fin = next(
        (i for i in range(debut, len(lignes)) if lignes[i].startswith("## ")),
        len(lignes),
    )
    return "\n".join(lignes[debut:fin])


@pytest.mark.parametrize(
    "mot",
    [
        "{{appel}}",
        "{{nom}}",
        "principal.nom",
        "principal.titre",
        "generaux.<profil>.appel",
        "contraintes_dures.md",
        "profil",
        "contraintes",
    ],
)
def test_i_15_marechale(mot):
    texte = (DOCS / "marechale.md").read_text(encoding="utf-8")
    corps = _section(texte, "## Les jetons de l'instance")
    assert corps is not None, "aucune section « ## Les jetons de l'instance »"
    assert mot in corps, mot


@pytest.mark.parametrize("mot", ["generaux.<profil>.terminal", "config.yaml"])
def test_i_15_releve(mot):
    texte = (DOCS / "releve.md").read_text(encoding="utf-8")
    assert mot in texte, mot


@pytest.mark.parametrize(
    "mot",
    [
        "generaux.<profil>.outils_permanents_max",
        "organisation.outils_noyau_correspondance",
    ],
)
def test_i_15_controle(mot):
    texte = (DOCS / "controle.md").read_text(encoding="utf-8")
    assert mot in texte, mot

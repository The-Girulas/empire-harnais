"""AB5 · Les lignes des fichiers partagés, que le soldat de M3 écrit, et lui seul.

Dans `src/empire_harnais/cli.py`, la ligne `"cartes"` de `MODULES`. Dans `docs/INTERFACES.md`,
les lignes `lanceurs` et `cartes` du tableau 1, les actions d'`empire cartes` au § 3, et les
options `--interpreteur-routines` et `--dossier-routines` sur la ligne `releve`. Le contenu des
lignes est celui de la table de `criteres.md` (colonne « À ajouter aux fichiers partagés »).
`tests/config/test_interfaces.py` doit rester vert : il juge chaque chemin cité ; ce fichier ne
juge que la présence des lignes.
Source : `[source privée]`, AB5 ; `criteres.md`, la table des paquets.
"""

from __future__ import annotations

import pytest

from .aides import ACTIONS, INTERFACES


def _section(texte: str, numero: int) -> str:
    debut = texte.index(f"\n## {numero}. ")
    fin = texte.find("\n## ", debut + 1)
    return texte[debut : fin if fin > 0 else None]


def _ligne_du_tableau_1(nom: str) -> str:
    texte = INTERFACES.read_text(encoding="utf-8")
    for ligne in _section(texte, 1).splitlines():
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if ligne.startswith("| ") and cellules and cellules[0] == nom:
            return ligne
    raise AssertionError(f"tableau 1 de docs/INTERFACES.md : aucune ligne {nom}")


def test_ab5_cartes_dans_les_modules_de_la_commande():
    """AB5 : `"cartes"` est dans `cli.MODULES`, et `empire cartes <action>` répond par `empire`."""
    from empire_harnais import cli

    assert "cartes" in cli.MODULES
    with pytest.raises(SystemExit) as fin:
        cli.main(["cartes", "continuation", "--help"])
    assert fin.value.code == 0


def test_ab5_la_ligne_cartes_du_tableau_1():
    """AB5 : la ligne `cartes` du tableau 1 cite `src/empire_harnais/cartes/`, `docs/cartes.md`
    et `tests/cartes/`."""
    ligne = _ligne_du_tableau_1("cartes")
    for cite in ("`src/empire_harnais/cartes/`", "`docs/cartes.md`", "`tests/cartes/`"):
        assert cite in ligne, cite


def test_ab5_les_actions_d_empire_cartes_au_paragraphe_3():
    """AB5 : le § 3 nomme `empire cartes` et ses six actions."""
    section = _section(INTERFACES.read_text(encoding="utf-8"), 3)
    assert "empire cartes" in section
    manquantes = [a for a in ACTIONS if a not in section]
    assert manquantes == []


def test_ab5_la_ligne_lanceurs_du_tableau_1():
    """AB5 : la ligne `lanceurs` du tableau 1 cite `src/empire_harnais/lanceurs/`,
    `profils/default/scripts/decision/`, `profils/default/routines/decision/`,
    `docs/lanceurs.md` et `tests/lanceurs/`."""
    ligne = _ligne_du_tableau_1("lanceurs")
    for cite in (
        "`src/empire_harnais/lanceurs/`",
        "`profils/default/scripts/decision/`",
        "`profils/default/routines/decision/`",
        "`docs/lanceurs.md`",
        "`tests/lanceurs/`",
    ):
        assert cite in ligne, cite


def test_ab5_les_options_neuves_sur_la_ligne_releve():
    """AB5 : la ligne `releve` du tableau 1 nomme `--interpreteur-routines` et
    `--dossier-routines` de `empire releve preparer`."""
    ligne = _ligne_du_tableau_1("releve")
    for option in ("--interpreteur-routines", "--dossier-routines"):
        assert option in ligne, option

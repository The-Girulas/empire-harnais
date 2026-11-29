"""L1 de la dette (A1) : chaque fichier .py de la racine du paquet a sa ligne au § 1.

Point : `[source privée]`. `src/empire_harnais/chemins.py` (V2,
commit 6b2e5a7) n'est cité nulle part dans `docs/INTERFACES.md` à H, et le test du tableau
(`tests/config/test_interfaces.py`) ne relit que les dossiers du paquet. Attendu : une ligne du
tableau du § 1 cite `src/empire_harnais/chemins.py` dans sa colonne Code, `tests/chemins/` dans
sa colonne Tests et V2 dans sa colonne Propriétaire ; et chaque fichier .py posé à la racine du
paquet est cité dans la colonne Code d'une ligne du § 1, hors `__init__.py` (le marqueur du
paquet) et hors les fichiers que la phrase « appartiennent au pilote » du § 1 donne au pilote.
Tests d'acceptation écrits avant la correction : le soldat ne les récrit pas (spécification :
`[source privée]` du dépôt de la campagne).
"""

from __future__ import annotations

import re

from empire_harnais import config

from .conftest import RACINE

CHEMINS = "src/empire_harnais/chemins.py"


def _section_1() -> str:
    texte = (RACINE / "docs" / "INTERFACES.md").read_text(encoding="utf-8")
    debut = texte.index("\n## 1. ")
    fin = texte.find("\n## ", debut + 1)
    return texte[debut : fin if fin > 0 else None]


def _lignes_du_tableau() -> list[list[str]]:
    lignes = [x for x in _section_1().splitlines() if x.startswith("| ")]
    return [[c.strip() for c in x.strip("|").split("|")] for x in lignes[2:]]


def _cites(cellule: str) -> set[str]:
    return set(re.findall(r"`([^`]+)`", cellule))


def _au_pilote() -> set[str]:
    phrases = [x for x in _section_1().splitlines() if "appartiennent au pilote" in x]
    assert len(phrases) == 1, phrases
    return {c.rsplit("/", 1)[-1] for c in _cites(phrases[0]) if c.endswith(".py")}


def test_chemins_py_a_sa_ligne_au_paragraphe_1():
    lignes = [x for x in _lignes_du_tableau() if CHEMINS in _cites(x[1])]
    assert len(lignes) == 1, (
        f"{CHEMINS} cité dans la colonne Code de {len(lignes)} lignes"
    )
    (ligne,) = lignes
    assert "tests/chemins/" in _cites(ligne[2])
    assert re.search(r"\bV2\b", ligne[3]), ligne[3]


def test_chaque_fichier_py_de_la_racine_du_paquet_a_sa_ligne():
    racine = sorted(p.name for p in config.PAQUET.glob("*.py"))
    pilote = _au_pilote()
    assert "chemins.py" in racine and "cli.py" in pilote
    cites = set().union(*(_cites(x[1]) for x in _lignes_du_tableau()))
    sans_ligne = [
        nom
        for nom in racine
        if nom != "__init__.py"
        and nom not in pilote
        and f"src/empire_harnais/{nom}" not in cites
    ]
    assert sans_ligne == []

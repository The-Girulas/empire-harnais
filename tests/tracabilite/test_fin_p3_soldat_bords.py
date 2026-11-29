"""Essais du soldat de P3 : des bords que les tests de l'auteur ne couvrent pas."""

from __future__ import annotations

import json
from pathlib import Path

from .conftest import Instance, module


def test_fin_p3_soldat_registre_deux_tables_collees(tmp_path: Path) -> None:
    chemin = tmp_path / "r.md"
    chemin.write_text(
        "| ID | Statut |\n| --- | --- |\n| R1 | ok |\n"
        "| Clé | Valeur |\n| --- | --- |\n| R2 | x |\n"
        "| N° | Statut |\n|:--|--:|\n| R3 | ok |\n",
        encoding="utf-8",
    )
    assert module().lire_registre(chemin) == ["R1", "R3"]


def test_fin_p3_soldat_comparer_listes_et_types() -> None:
    assert module().comparer({"a": [1, 2]}, {"a": [1, 2.0000001]}) == []
    assert module().comparer({"a": True}, {"a": 1}) != []
    assert module().comparer({"a": 1}, 3) == [
        {"chemin": [], "sorte": "different", "tenu": {"a": 1}, "calcule": 3}
    ]


def test_fin_p3_soldat_verifier_liste_absente(instance: Instance) -> None:
    dossier = instance.empire / "vide"
    dossier.mkdir()
    try:
        module().verifier_revue(dossier)
    except ValueError as erreur:
        assert "liste.json" in str(erreur)
    else:
        raise AssertionError("un dossier sans liste doit lever")


def test_fin_p3_soldat_etat_sans_flux_ni_cartes(instance: Instance) -> None:
    instance.board("campagne")
    assert module().calculer_etat(instance.reglages) == {
        "cartes": {"campagne": {}},
        "depenses": {},
        "irreversibles": {},
        "portes": {},
    }
    json.dumps(module().calculer_etat(instance.reglages))

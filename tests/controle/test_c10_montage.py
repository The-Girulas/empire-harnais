"""C10 · Les aides des tests d'acceptation de l'historique d'intensité (R68).

Ce fichier ne porte aucun test : il lit l'historique, lance la simulation et bâtit ses
séquences. La spécification est `[source privée]` de la campagne ; ses
critères sont cités par leur numéro, C10-1 à C10-14.

Une ligne de tirage porte exactement `horodatage`, `type` (`tirage`), `general`, `intensite`,
`raison`, `graine` et `cartes` ; une carte de la ligne porte exactement `carte`, `niveau`,
`tiree` et `raison` (C10-2). Une ligne de lot porte `type` (`lot`) et les champs d'A3-2.

La simulation s'importe dans une fixture : avant le code, chaque test est rouge pour la bonne
raison (le module manque), et la session tourne jusqu'au bout. Aucun test ne lit la machine :
tout vit sous `tmp_path`, et les réglages sont l'exemple `empire.yaml` du harnais.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from .aides import MODULE

TIRAGE, LOT = "tirage", "lot"
CHAMPS_TIRAGE = {
    "horodatage",
    "type",
    "general",
    "intensite",
    "raison",
    "graine",
    "cartes",
}
CHAMPS_CARTE = {"carte", "niveau", "tiree", "raison"}
SEQUENCE_R68 = MODULE / "sequences" / "r68.yaml"
GENERAL_NOUVEAU = "général nouveau"
CLE_INITIALE = "controle.intensite_initiale_general"


# ---------------------------------------------------------------- l'historique


def lignes(chemin: Path) -> list[dict[str, Any]]:
    """Chaque ligne non vide de l'historique, lue en JSON."""
    return [
        json.loads(x)
        for x in Path(chemin).read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


def tirages(chemin: Path, general: str | None = None) -> list[dict[str, Any]]:
    """Les lignes de tirage, d'un seul général si `general` est donné."""
    return [
        x
        for x in lignes(chemin)
        if x.get("type") == TIRAGE and (general is None or x.get("general") == general)
    ]


def lots(chemin: Path, general: str | None = None) -> list[dict[str, Any]]:
    """Les lignes de lot, d'un seul général si `general` est donné."""
    return [
        x
        for x in lignes(chemin)
        if x.get("type") != TIRAGE and (general is None or x.get("general") == general)
    ]


def sans_horodatage(ligne: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in ligne.items() if k != "horodatage"}


def carte_de(ligne: dict[str, Any], ident: str) -> dict[str, Any]:
    """L'entrée de la carte `ident` dans une ligne de tirage."""
    trouvees = [c for c in ligne["cartes"] if c["carte"] == ident]
    assert len(trouvees) == 1, f"carte {ident} : {ligne['cartes']}"
    return trouvees[0]


# ---------------------------------------------------------------- la simulation


@pytest.fixture
def simulation():
    """Le module `empire_harnais.controle.simulation` (C10-8)."""
    return importlib.import_module("empire_harnais.controle.simulation")


def carte_simulee(
    ident: str, general: str = "poste", categorie: str = "routine", **champs: Any
) -> dict[str, Any]:
    """Une carte de séquence (C10-8) ; une routine prend la phase `passage` par défaut."""
    donnees: dict[str, Any] = {
        "carte": ident,
        "general": general,
        "categorie": categorie,
    }
    if categorie == "routine":
        donnees["phase"] = "passage"
    donnees.update(champs)
    return donnees


def lots_simules(general: str, resultats: str, prefixe: str) -> list[dict[str, str]]:
    """Des lots de séquence, un par lettre : A pour accepte, R pour refuse."""
    nom = {"A": "accepte", "R": "refuse"}
    return [
        {"general": general, "carte": f"{prefixe}{i}", "resultat": nom[lettre]}
        for i, lettre in enumerate(resultats)
    ]


def ecrire_sequence(dossier: Path, donnees: Any, nom: str = "sequence.yaml") -> Path:
    chemin = Path(dossier) / nom
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


def simuler(
    simulation, capsys, config: Path, sequence: Path, historique: Path, *options: str
) -> tuple[int, str, str]:
    """`principal` de la simulation, en processus ; rend le code, la sortie et l'erreur."""
    capsys.readouterr()
    code = simulation.principal(
        [
            "--config",
            str(config),
            "--sequence",
            str(sequence),
            "--historique",
            str(historique),
            *options,
        ]  # fmt: skip
    )
    sortie = capsys.readouterr()
    return code, sortie.out, sortie.err

"""Les montages des tests de P3, la traçabilité et le rejeu (R85, R95, R82 l'outil).

Critères : [source privée] (P3-1 à P3-18). Le
paquet `empire_harnais.tracabilite` est importé à l'appel : tant qu'il manque, chaque test le
dit, un par un. Les réglages passent par un dictionnaire (le socle, puis les chemins de
l'essai), jamais par un `empire.yaml` réel. Tout chemin est sous tmp_path ; le Tableau se bâtit
au schéma réduit de Hermes v0.22.5 (tests/routines/donnees/tableau.sql).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from empire_harnais import config

SCHEMA = Path(__file__).resolve().parents[1] / "routines" / "donnees" / "tableau.sql"
T0 = 1793534400  # une naissance de carte d'essai, en secondes, comme Hermes

QUESTIONS_DEFAUT = [
    "Construit-on toujours ce qui a été demandé ?",
    "Que manque-t-il ?",
    "Qu'y a-t-il en trop ?",
]

# Le registre d'essai : deux formes d'en-tête retenues, une en minuscules, une rangée vide,
# un doublon, et deux tableaux qui ne sont pas des tables de recette.
REGISTRE = """# Registre d'essai

| ID | Exigence | Preuve attendue | Jalon | Statut |
| --- | --- | --- | --- | --- |
| R01 | La première | sa preuve | J1 | tenue |
| R02 | La deuxième | sa preuve | J1 | en échec |
| R85 | La traçabilité | la sortie | J4 | en échec |
|  | rangée sans identifiant | | | |

| N° | Preuve | Ce qui la prouve | Jalon | Statut |
| --- | --- | --- | --- | --- |
| R90 | Une ligne d'observation | sa preuve | J5 | en échec |
| R01 | doublon de la première | | J1 | tenue |

| N° | Texte proposé | Question |
| --- | --- | --- |
| R99 | une proposition | hors table de recette |

| Clé | Valeur |
| --- | --- |
| R98 | un autre tableau |

|  id  | Exigence | Preuve attendue | Jalon |  statut  |
| --- | --- | --- | --- | --- |
| R03 | en minuscules | sa preuve | J2 | en échec |
"""
IDS_REGISTRE = ["R01", "R02", "R85", "R90", "R03"]


def module() -> Any:
    return importlib.import_module("empire_harnais.tracabilite")


def module_cli() -> Any:
    return importlib.import_module("empire_harnais.tracabilite.cli")


def sha(donnees: bytes) -> str:
    return hashlib.sha256(donnees).hexdigest()


def regler(reglages: dict[str, Any], cle: str, valeur: Any) -> None:
    """Pose une clé pointée dans le dictionnaire des réglages."""
    noeud = reglages
    parts = cle.split(".")
    for part in parts[:-1]:
        noeud = noeud.setdefault(part, {})
    noeud[parts[-1]] = valeur


def releve(racine: Path) -> dict[str, Any]:
    """Chaque fichier sous `racine` et son empreinte ; chaque dossier, nommé."""
    etat: dict[str, Any] = {}
    for dossier, sous, fichiers in os.walk(racine):
        for nom in sous:
            etat[os.path.join(dossier, nom)] = "dossier"
        for nom in fichiers:
            chemin = Path(dossier) / nom
            etat[str(chemin)] = sha(chemin.read_bytes())
    return etat


class Tableau:
    """Une base de board au lieu que Hermes lui donne, créée vide, que l'essai remplit."""

    def __init__(self, hermes: Path, board: str) -> None:
        self.board = board
        if board == "default":
            self.chemin = hermes / "kanban.db"
        else:
            self.chemin = hermes / "kanban" / "boards" / board / "kanban.db"
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.chemin)) as con:
            con.executescript(SCHEMA.read_text(encoding="utf-8"))
            con.commit()

    def carte(
        self, ident: str, titre: str, corps: str | None = None, statut: str = "todo"
    ) -> str:
        with closing(sqlite3.connect(self.chemin)) as con:
            con.execute(
                "INSERT INTO tasks (id, title, body, assignee, status, created_by, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ident, titre, corps, "default", statut, "default", T0),
            )
            con.commit()
        return ident


class Instance:
    """Les dossiers d'une instance d'essai et ses réglages."""

    def __init__(self, racine: Path) -> None:
        self.racine = racine
        self.empire = racine / "empire"
        self.hermes = racine / "hermes"
        self.personnel = racine / "personnel"
        self.banc = racine / "banc-secret"
        self.flux = self.empire / "Flux"
        for d in (self.empire, self.hermes, self.personnel, self.banc, self.flux):
            d.mkdir(parents=True, exist_ok=True)
        self.reglages: dict[str, Any] = copy.deepcopy(config.SOCLE)
        regler(self.reglages, "chemins.empire", str(self.empire))
        regler(self.reglages, "chemins.hermes", str(self.hermes))
        regler(self.reglages, "chemins.personnel", str(self.personnel))
        regler(self.reglages, "chemins.banc_cache", str(self.banc))
        regler(self.reglages, "chemins.flux", str(self.flux))
        regler(self.reglages, "boards.campagne", "campagne")

    def regler(self, cle: str, valeur: Any) -> None:
        regler(self.reglages, cle, valeur)

    def board(self, nom: str = "campagne") -> Tableau:
        return Tableau(self.hermes, nom)

    def ecrire(self, relatif: str, texte: str) -> Path:
        chemin = self.empire / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    def ligne(self, jour: str, **champs: Any) -> None:
        """Une ligne du flux, ajoutée au fichier `<jour>.jsonl`."""
        with open(self.flux / f"{jour}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(champs, ensure_ascii=False) + "\n")

    def brut(self, jour: str, texte: str) -> None:
        """Une ligne brute du flux, telle quelle."""
        with open(self.flux / f"{jour}.jsonl", "a", encoding="utf-8") as f:
            f.write(texte + "\n")


@pytest.fixture
def instance(tmp_path: Path) -> Instance:
    return Instance(tmp_path)


@pytest.fixture
def lancer(instance: Instance, monkeypatch: pytest.MonkeyPatch, capsys: Any):
    """`empire tracabilite <argv>` : (code, sortie, erreur). Les réglages viennent de
    l'instance par `config.charger`, remplacé pour l'essai (P3-6)."""

    def charger(chemin: Any = None) -> dict[str, Any]:
        return copy.deepcopy(instance.reglages)

    monkeypatch.setattr(config, "charger", charger)

    def _lancer(*argv: str) -> tuple[int, str, str]:
        parser = argparse.ArgumentParser(prog="empire")
        sub = parser.add_subparsers(dest="commande", required=True)
        module_cli().register(sub)
        capsys.readouterr()
        args = parser.parse_args(["tracabilite", *argv])
        code = int(args.func(args) or 0)
        sortie = capsys.readouterr()
        return code, sortie.out, sortie.err

    return _lancer

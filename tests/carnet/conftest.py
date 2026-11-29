"""Montage des tests d'acceptation de L1, le carnet de marche (R05, R33).

Spécification : [source privée]. Un carnet complet
et valide, des réglages pointés vers un dossier temporaire, les lignes du flux. Aucun simulacre :
les fichiers sont réels, sous `tmp_path`. Le module se charge dans une fixture, pour que chaque
essai échoue seul tant que L1 n'est pas construit.
"""

from __future__ import annotations

import argparse
import copy
import importlib
import json
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
GABARIT = RACINE / "skills" / "patron" / "templates" / "carnet-de-marche.yaml"
SOURCES = RACINE / "src" / "empire_harnais" / "carnet"

ORDRE = [
    "version",
    "carte",
    "niveau",
    "objectif",
    "criteres",
    "statut",
    "prise_de_poste",
    "progression",
    "surprises",
    "decisions",
    "resultats",
    "faits",
]
CLES_STATUT = {"etat", "etape", "resume", "prochaine_action", "attend", "maj"}
CLES_PRISE = {"lire", "verifier", "etat_connu"}
JOURNAUX = ("progression", "surprises", "decisions", "resultats")

CARTE = "t_l1essai"
OBJECTIF = "Rendre le module des essais vert sur la suite entière"
CRITERES = [
    "La suite tests/essais passe sans échec",
    "Aucun fichier hors de src/essais n'est changé",
]
RESUME = "Trois incréments sur cinq sont faits et vérifiés"
PROCHAINE = "Écrire le quatrième incrément : la lecture du fichier vide"
LIRE = ["cartes/t_l1essai.md", "registres/recette.md"]
VERIFIER = ["pytest -q tests/essais"]
ETAT_CONNU = "revenir au commit abc1234, où la suite est verte"
ENONCE_VERIFIE = "La suite tests/essais compte douze essais"
ENONCE_RAPPORTE = "Le module voisin utilise le même format"
TS = "2026-11-18T10:00:00+01:00"
PREUVE_RELATIVE = "preuves/sortie.txt"


def charger(nom: str = "empire_harnais.carnet"):
    """Le module de L1 ; un échec nommé s'il n'existe pas encore."""
    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        pytest.fail(f"module absent : {e.name} (L1 n'est pas encore construit)")


def carnet_complet(base: Path) -> dict:
    """Un carnet complet et valide ; son fichier de preuve est posé sous `base`."""
    preuve = base / PREUVE_RELATIVE
    preuve.parent.mkdir(parents=True, exist_ok=True)
    preuve.write_text("12 passed\n", encoding="utf-8")
    return {
        "version": 1,
        "carte": CARTE,
        "niveau": "quete",
        "objectif": OBJECTIF,
        "criteres": list(CRITERES),
        "statut": {
            "etat": "en_cours",
            "etape": 9,
            "resume": RESUME,
            "prochaine_action": PROCHAINE,
            "attend": None,
            "maj": TS,
        },
        "prise_de_poste": {
            "lire": list(LIRE),
            "verifier": list(VERIFIER),
            "etat_connu": ETAT_CONNU,
        },
        "progression": [
            {"ts": TS, "texte": "Incrément 1 : le parseur, vu rouge puis vert"}
        ],
        "surprises": [
            {"ts": TS, "texte": "Le fichier vide lève au lieu de rendre une liste vide"}
        ],
        "decisions": [
            {
                "ts": TS,
                "decision": "Garder un seul objet JSON par carte",
                "raison": "Le statut se réécrit d'un seul tenant",
            }
        ],
        "resultats": [
            {
                "ts": TS,
                "texte": "Le parseur passe ses douze essais",
                "preuve": {"nature": "fichier", "chemin": PREUVE_RELATIVE},
            }
        ],
        "faits": [
            {
                "id": "f1",
                "enonce": ENONCE_VERIFIE,
                "marque": "verifie",
                "preuve": {
                    "nature": "commande",
                    "commande": "pytest -q tests/essais",
                    "sortie": "12 passed",
                },
            },
            {
                "id": "f2",
                "enonce": ENONCE_RAPPORTE,
                "marque": "rapporte",
                "origine": "compte_rendu",
            },
        ],
    }


def reglages_pour(
    racine: Path, carnet: dict | None = None, flux: str | None = None
) -> dict:
    """Réglages pointés vers `racine` ; `carnet` pose la section du module."""
    (racine / "Empire").mkdir(parents=True, exist_ok=True)
    reglages = {
        "chemins": {
            "empire": str(racine / "Empire"),
            "flux": flux or str(racine / "Empire" / "Flux"),
            "personnel": str(racine / "Prive"),
            "hermes": str(racine / "hermes"),
        }
    }
    if carnet is not None:
        reglages["carnet"] = copy.deepcopy(carnet)
    return reglages


def lignes_du_flux(reglages: dict) -> list[dict]:
    dossier = Path(reglages["chemins"]["flux"])
    lignes: list[dict] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        for brute in fichier.read_text(encoding="utf-8").splitlines():
            lignes.append(json.loads(brute))
    return lignes


def lancer(argv: list[str]) -> int:
    """`empire carnet …` par le seul `register` du module, sans la commande commune."""
    cli = charger("empire_harnais.carnet.cli")
    parseur = argparse.ArgumentParser(prog="empire")
    sous = parseur.add_subparsers(dest="commande", required=True)
    cli.register(sous)
    try:
        args = parseur.parse_args(argv)
        return int(args.func(args) or 0)
    except SystemExit as e:
        return int(e.code or 0)


@pytest.fixture
def C():
    return charger()


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """Le dossier des carnets, sous la Bibliothèque d'essai."""
    d = tmp_path / "Empire" / "Carnets"
    d.mkdir(parents=True)
    return d


@pytest.fixture
def carnet(dossier: Path) -> dict:
    return carnet_complet(dossier)


@pytest.fixture
def reglages(tmp_path: Path) -> dict:
    return reglages_pour(tmp_path)

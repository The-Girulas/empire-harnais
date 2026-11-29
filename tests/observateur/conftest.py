"""Montages de l'observateur : des réglages réels (chargeur, schéma et défauts du harnais) pointés
vers un dossier temporaire, un registre des problèmes, et un Tableau écrit par le vrai Hermes."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from .hermes_reel import (
    DISPONIBLE,
    commande_hermes,
    harnais_reduit,
    lancer_scenario,
)

REGISTRE = """---
registre: problemes
redacteur: default
relecture: hebdomadaire
lecteurs: [tous]
---

# Le registre des problèmes

Registre d'essai.
"""


def ecrire_reglages(
    racine: Path, dans_le_bac: bool = False, commande: list | None = None, **observateur
) -> Path:
    """empire.yaml d'essai : chemins, garde et état sous `racine` ; rend son chemin."""
    for dossier in ("Empire/Registres", "Empire/Flux", "garde", "etat"):
        (racine / dossier).mkdir(parents=True, exist_ok=True)
    registre = racine / "Empire" / "Registres" / "problemes.md"
    if not registre.exists():
        registre.write_text(REGISTRE, encoding="utf-8")
    donnees = {
        "chemins": {
            "empire": str(racine / "Empire"),
            "personnel": str(racine / "Prive"),
            "banc_cache": str(racine / "Banc-secret"),
            "flux": str(racine / "Empire" / "Flux"),
            "hermes": str(racine / "home"),
        },
        "garde": {
            "journal": str(racine / "garde" / "journal.jsonl"),
            "dossier_autorisations": str(racine / "garde" / "autorisations"),
        },
        "flux": {"kanban": {"curseurs": str(racine / "etat" / "flux")}},
        # La commande hermes est une clé du socle (docs/INTERFACES.md, § 2).
        "commandes": {
            "hermes": commande_hermes(dans_le_bac) if commande is None else commande
        },
        "observateur": {"etat": str(racine / "etat" / "observateur"), **observateur},
    }
    chemin = racine / "empire.yaml"
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return chemin


def charger(chemin: Path, src: Path) -> dict:
    """Le vrai chargeur, sur les défauts du harnais réduit ; aucun refus toléré."""
    res = config.charger_detail(chemin, dossier_modules=src / "empire_harnais")
    assert [e.ligne() for e in res.erreurs] == []
    return res.reglages


@pytest.fixture
def harnais(tmp_path: Path) -> Path:
    return harnais_reduit(tmp_path / "harnais")


@pytest.fixture
def reglages(tmp_path: Path, harnais: Path) -> dict:
    (tmp_path / "home").mkdir(exist_ok=True)
    return charger(ecrire_reglages(tmp_path), harnais)


def lignes_du_flux(reglages: dict) -> list[dict]:
    dossier = Path(reglages["chemins"]["flux"])
    lignes: list[dict] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        lignes += [
            json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines()
        ]
    return lignes


def registre_de(reglages: dict) -> str:
    chemin = Path(reglages["chemins"]["empire"]) / "Registres" / "problemes.md"
    return chemin.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def tableau_modele(tmp_path_factory) -> tuple[Path, dict]:
    """Un Tableau écrit une seule fois par le vrai Hermes (scénario « tout ») ; les essais en
    prennent chacun une copie. Rend (dossier du modèle, identifiants)."""
    if not DISPONIBLE:
        pytest.skip("Hermes installé ou sandbox-exec absent sur cette machine")
    racine = tmp_path_factory.mktemp("modele")
    home = racine / "home"
    home.mkdir()
    rapport = lancer_scenario("tout", home)
    return racine, rapport


@pytest.fixture
def tableau(tmp_path: Path, tableau_modele, harnais: Path) -> tuple[dict, dict]:
    """Une copie du Tableau modèle sous `tmp_path/home`, et les réglages qui la visent."""
    modele, rapport = tableau_modele
    shutil.copytree(modele / "home", tmp_path / "home")
    return charger(ecrire_reglages(tmp_path), harnais), rapport

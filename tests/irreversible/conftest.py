"""Montages des tests de l'irréversible : de vrais réglages, chargés et validés par le chargeur
de A1, avec le bloc de l'Empire (donnees/empire_irreversible.yaml) et des chemins temporaires."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.irreversible import crochets, saisie

DONNEES = Path(__file__).parent / "donnees"
VARIABLES = (
    "HERMES_KANBAN_TASK",
    "HERMES_KANBAN_BOARD",
    "HERMES_KANBAN_DB",
    "HERMES_KANBAN_HOME",
    "HERMES_PROFILE",
    "HERMES_PROFILE_NAME",
    "HERMES_HOME",
    "EMPIRE_CONFIG",
)


def ecrire_empire(racine: Path, plus: dict | None = None) -> Path:
    """Un empire.yaml d'essai : le bloc de l'Empire, des chemins sous `racine`, et `plus`."""
    bloc = yaml.safe_load(
        (DONNEES / "empire_irreversible.yaml").read_text(encoding="utf-8")
    )
    (racine / "Empire").mkdir(exist_ok=True)
    propre = {
        "chemins": {
            "empire": str(racine / "Empire"),
            "flux": str(racine / "Empire" / "Flux"),
            "personnel": str(racine / "Prive"),
            "banc_cache": str(racine / "Banc-secret"),
            "hermes": str(racine / "hermes"),
        },
        "garde": {
            "dossier_autorisations": str(racine / "autorisations"),
            "journal": str(racine / "garde.jsonl"),
        },
        "irreversible": {"verrou_plafonds": str(racine / "etat" / "plafonds.lock")},
    }
    donnees = config.fusionner(config.fusionner(bloc, propre), plus or {})
    fichier = racine / "empire.yaml"
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return fichier


@pytest.fixture(autouse=True)
def _maison_temporaire(tmp_path, monkeypatch):
    """Chaque test du dossier, qu'il demande `racine` ou non : maison, état et dossier courant
    temporaires, variables de Hermes et EMPIRE_CONFIG retirées. Un chemin par défaut
    (~/empire/Bibliotheque/Flux, ~/.config/empire/empire.yaml, ./empire.yaml du dépôt, ~/empire/garde)
    ne mène jamais au vrai vault ni aux vrais réglages : pendant la vague 2, des tests sans ce
    montage ont écrit 14 lignes au vrai flux (test_chemins.py)."""
    for nom in VARIABLES:
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "etat"))
    monkeypatch.chdir(tmp_path)
    crochets.configurer(None)
    saisie.oublier()  # le texte en attente des séances de process_manage (W3)
    yield
    crochets.configurer(None)
    saisie.oublier()


@pytest.fixture
def racine(tmp_path) -> Path:
    """Le dossier temporaire du test (déjà la maison, par le montage automatique), avec les
    dossiers que les essais attendent."""
    (tmp_path / "hermes" / "profiles").mkdir(parents=True)
    (tmp_path / "autorisations").mkdir()
    return tmp_path


@pytest.fixture
def reglages(racine) -> dict:
    return config.charger(ecrire_empire(racine))


@pytest.fixture
def configure(racine, reglages) -> Path:
    """Le crochet pointé vers l'empire.yaml d'essai, comme le plugin `empire` le fera."""
    fichier = racine / "empire.yaml"
    crochets.configurer(fichier)
    return fichier


def profil(monkeypatch, racine: Path, nom: str) -> None:
    """Le HERMES_HOME du profil (la racine pour `default`), comme Hermes le pose."""
    home = (
        racine / "hermes" if nom == "default" else racine / "hermes" / "profiles" / nom
    )
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HERMES_HOME", str(home))


def autoriser(racine: Path, nom: str, cibles: list[str], echeance: str) -> Path:
    """Une autorisation au format du garde (garde/autorisations.py:1-16)."""
    fichier = racine / "autorisations" / f"{nom}.yaml"
    contenu = {"fiche": f"C2-essai-{nom}", "cibles": cibles, "echeance": echeance}
    fichier.write_text(yaml.safe_dump(contenu, allow_unicode=True), encoding="utf-8")
    return fichier


def charge(outil: str, args: dict | None = None) -> dict:
    """Les arguments de pre_tool_call (hermes_cli/plugins.py:1957-1961), plus le champ que le
    répartiteur ajoute (hermes_cli/plugins_dispatch.py:272-273)."""
    return {
        "tool_name": outil,
        "args": args or {},
        "task_id": "",
        "session_id": "20261028_140500_ab12cd",
        "tool_call_id": "call_0042",
        "turn_id": "turn-9",
        "api_request_id": "req-0009",
        "middleware_trace": [],
        "telemetry_schema_version": "hermes.observer.v1",
    }


def lignes_du_flux(racine: Path) -> list[dict]:
    dossier = racine / "Empire" / "Flux"
    lignes: list[dict] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        lignes += [
            json.loads(x) for x in fichier.read_text(encoding="utf-8").splitlines()
        ]
    return lignes


def octets_du_flux(racine: Path) -> str:
    dossier = racine / "Empire" / "Flux"
    return "".join(
        f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.jsonl"))
    )

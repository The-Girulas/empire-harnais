"""R39, part de J5 · l'essai à deux valeurs des clés du lot L2 lues par le flux."""

from __future__ import annotations

import copy
import sqlite3
from pathlib import Path

import pytest

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.crochets import Observateur
from empire_harnais.flux.ecrire import EvenementRefuse, ecrire
from empire_harnais.flux.kanban import synchroniser
from empire_harnais.flux.tic import Tic

from . import charges_appels as ca
from . import charges_hermes as ch
from .conftest import lignes_du_flux
from .kanban_synthetique import base_synthetique

TS = "2026-10-28T14:05:00+01:00"

SESSIONS = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, model TEXT, started_at REAL NOT NULL,
    input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0, cache_write_tokens INTEGER DEFAULT 0,
    reasoning_tokens INTEGER DEFAULT 0, estimated_cost_usd REAL, actual_cost_usd REAL,
    cost_status TEXT
)
"""


def _avec(reglages: dict, cle: str, valeur) -> dict:
    """Une copie des réglages où `flux.<cle>` vaut `valeur`."""
    copie = copy.deepcopy(reglages)
    copie["flux"][cle] = valeur
    return copie


def _poste(reglages: dict, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Un HERMES_HOME de profil sous chemins.hermes, avec une state.db au schéma de Hermes."""
    home = Path(reglages["chemins"]["hermes"]) / "profiles" / "juriste"
    home.mkdir(parents=True)
    con = sqlite3.connect(home / "state.db")
    con.execute(SESSIONS)
    con.execute(
        "INSERT INTO sessions (id, source, model, started_at, input_tokens, output_tokens, "
        "estimated_cost_usd) VALUES ('20261028_140500_ab12cd', 'discord', 'xiaomi/mimo-v2', "
        "1.0, 5000, 700, 0.02)"
    )
    con.commit()
    con.close()
    for nom in (
        "HERMES_KANBAN_TASK",
        "HERMES_KANBAN_BOARD",
        "HERMES_PROFILE",
        "HERMES_PROFILE_NAME",
    ):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setenv("HERMES_HOME", str(home))
    return home


def _evenement(**champs) -> dict:
    return {"ts": TS, "type": "outil", "source": "post_tool_call", **champs}


def test_r39_chemins__empire(tmp_path, reglages):
    # reglages.py:43 : sans chemins.flux, le flux vit sous <chemins.empire>/Flux.
    fichiers = []
    for nom in ("vie-a", "vie-b"):
        r = copy.deepcopy(reglages)
        r["chemins"]["flux"] = ""
        r["chemins"]["empire"] = str(tmp_path / nom)
        (tmp_path / nom).mkdir()
        fichiers.append(ecrire(_evenement(), r))
    assert fichiers[0] == tmp_path / "vie-a" / "Flux" / "2026-10-28.jsonl"
    assert fichiers[1] == tmp_path / "vie-b" / "Flux" / "2026-10-28.jsonl"
    assert fichiers[0].is_file() and fichiers[1].is_file()


def test_r39_chemins__flux(tmp_path, reglages):
    # reglages.py:56 : le fichier du jour s'écrit sous chemins.flux.
    fichiers = []
    for nom in ("un", "deux"):
        r = copy.deepcopy(reglages)
        r["chemins"]["flux"] = str(tmp_path / "Empire" / nom)
        fichiers.append(ecrire(_evenement(), r))
    assert fichiers[0] == tmp_path / "Empire" / "un" / "2026-10-28.jsonl"
    assert fichiers[1] == tmp_path / "Empire" / "deux" / "2026-10-28.jsonl"


def test_r39_chemins__hermes(tmp_path, reglages):
    # reglages.py:51 : le lecteur du Tableau lit la base de kanban sous chemins.hermes.
    vide = copy.deepcopy(reglages)
    vide["chemins"]["hermes"] = str(tmp_path / "hermes_vide")
    Path(vide["chemins"]["hermes"]).mkdir()
    garni = copy.deepcopy(reglages)
    garni["chemins"]["hermes"] = str(tmp_path / "hermes_garni")
    Path(garni["chemins"]["hermes"]).mkdir()
    base_synthetique(Path(garni["chemins"]["hermes"]) / "kanban.db")
    synchroniser(vide)
    assert lignes_du_flux(reglages) == []
    synchroniser(garni)
    assert len(lignes_du_flux(reglages)) == 8


def test_r39_chemins__personnel(tmp_path, reglages):
    # ecrire.py:116 : un événement qui cite un chemin sous chemins.personnel est refusé.
    prive, ailleurs = "zone-privee", "zone-autre"
    evenement = _evenement(modele=f"{prive}/x")
    r_prive = copy.deepcopy(reglages)
    r_prive["chemins"]["personnel"] = prive
    r_ailleurs = copy.deepcopy(reglages)
    r_ailleurs["chemins"]["personnel"] = ailleurs
    with pytest.raises(EvenementRefuse) as refus:
        ecrire(evenement, r_prive)
    assert any("chemin vers Prive/" in m for m in refus.value.raisons)
    assert ecrire(evenement, r_ailleurs).is_file()


def test_r39_flux__appels_modele(tmp_path, reglages, monkeypatch):
    # crochets.py:314 : le crochet post_api_request écrit une ligne, ou aucune.
    _poste(reglages, monkeypatch)
    Observateur(_avec(reglages, "appels_modele", False)).post_api_request(
        **ca.post_api_request()
    )
    assert lignes_du_flux(reglages) == []
    Observateur(_avec(reglages, "appels_modele", True)).post_api_request(
        **ca.post_api_request()
    )
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["type"] == "appel_modele"


def test_r39_flux__enrichir_sessions(tmp_path, reglages, monkeypatch):
    # crochets.py:269 : la fin de session reçoit le modèle lu dans state.db, ou ne le reçoit pas.
    _poste(reglages, monkeypatch)
    Observateur(_avec(reglages, "enrichir_sessions", False)).on_session_finalize(
        **ch.on_session_finalize()
    )
    Observateur(_avec(reglages, "enrichir_sessions", True)).on_session_finalize(
        **ch.on_session_finalize()
    )
    sans, avec = lignes_du_flux(reglages)
    assert "modele" not in sans
    assert avec["modele"] == "xiaomi/mimo-v2"
    assert avec["tokens_entree"] == 5000


def test_r39_flux__kanban(tmp_path, reglages, board_synthetique):
    # kanban.py:176 : la table `etats` de la clé kanban donne le statut de chaque événement.
    a = _avec(reglages, "kanban", {**reglages["flux"]["kanban"], "ignores": []})
    a["flux"]["kanban"]["etats"] = {"created": "creee"}
    b = copy.deepcopy(a)
    b["flux"]["kanban"]["etats"] = {"created": "nouvelle"}
    synchroniser(a)
    statuts_a = [ligne["statut"] for ligne in lignes_du_flux(reglages)]
    assert "creee" in statuts_a and "nouvelle" not in statuts_a
    for fichier in Path(a["flux"]["kanban"]["curseurs"]).glob("*.json"):
        fichier.unlink()
    synchroniser(b)
    statuts_b = [ligne["statut"] for ligne in lignes_du_flux(reglages)][
        len(statuts_a) :
    ]
    assert "nouvelle" in statuts_b and "creee" not in statuts_b


def test_r39_flux__prefixes_refus(tmp_path, reglages, monkeypatch):
    # crochets.py:137 : l'erreur d'un outil qui s'ouvre par un préfixe réglé s'écrit « bloque ».
    _poste(reglages, monkeypatch)
    charge = ch.post_tool_call_refus_hors_terminal(
        "computer_use", '{"error": "BLOCKED: le garde refuse"}'
    )
    Observateur(_avec(reglages, "prefixes_refus", ["BLOCKED"])).post_tool_call(**charge)
    Observateur(_avec(reglages, "prefixes_refus", ["REFUSE"])).post_tool_call(**charge)
    refuse, ordinaire = lignes_du_flux(reglages)
    assert refuse["statut"] == "bloque"
    assert ordinaire["statut"] == "erreur"


def test_r39_flux__statuts_outil(tmp_path, reglages, monkeypatch):
    # crochets.py:136 : la table du statut de Hermes vers le statut du flux.
    _poste(reglages, monkeypatch)
    Observateur(_avec(reglages, "statuts_outil", {"ok": "ok"})).post_tool_call(
        **ch.post_tool_call()
    )
    Observateur(_avec(reglages, "statuts_outil", {"ok": "reussi"})).post_tool_call(
        **ch.post_tool_call()
    )
    premiere, seconde = lignes_du_flux(reglages)
    assert premiere["statut"] == "ok"
    assert seconde["statut"] == "reussi"


def test_r39_flux__tic(tmp_path, reglages, board_synthetique):
    # tic.py:58 : un tic éteint (flux.tic.actif faux) n'écrit rien ; allumé, il lit le board.
    r_eteint = _avec(reglages, "tic", {**reglages["flux"]["tic"], "fond": False})
    r_eteint["flux"]["tic"].update(actif=False, observateur=False)
    r_allume = copy.deepcopy(r_eteint)
    r_allume["flux"]["tic"]["actif"] = True
    Tic(r_eteint)(board="default", dry_run=False)
    assert lignes_du_flux(reglages) == []
    Tic(r_allume)(board="default", dry_run=False)
    assert len(lignes_du_flux(reglages)) == 8
    assert rg.dossier_flux(r_allume) == rg.dossier_flux(r_eteint)

"""V2-3, V23-5 et V23-6 : les crochets `post_auxiliary_call` et `post_gateway_admission`.

Spécification : `[source privée]` du dépôt de la campagne. Les charges suivent le
code installé : agent/auxiliary_hooks.py:97-176 et l'exemple de hermes_cli/hooks.py:159-168 ;
gateway/run_inbound_consumer.py:34-56.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pytest

from empire_harnais.evaluateur.cout import charger_table
from empire_harnais.flux.ecrire import valider

from . import montage_v2_3 as m


def crochets():
    return importlib.import_module("empire_harnais.pulse.crochets")


CHARGE_AUX: dict[str, Any] = {
    "aux_task": "title_generation", "session_id": "", "task_id": "tache-CANARI-T",
    "turn_id": "", "platform": "cli", "model": "meta/muse-ember", "provider": "openrouter",
    "base_url": "https://CANARI-URL.example", "api_mode": "chat_completions",
    "api_request_id": "aux-CANARI-REQ", "api_call_count": 1, "retry_count": 0,
    "streaming": False, "api_duration": 0.42, "started_at": 1763632800.0,
    "ended_at": 1763632800.42, "finish_reason": "stop", "response_model": "meta/muse-ember",
    "usage": {"input_tokens": 256, "output_tokens": 12, "cache_read_tokens": 0,
              "cache_write_tokens": 0, "reasoning_tokens": 0, "prompt_tokens": 256,
              "total_tokens": 268},
    "response": {"assistant_message": {"content": "CANARI-REPONSE"}},
    "assistant_content_chars": 14, "assistant_tool_call_count": 0, "error": None,
    "error_type": None,
}  # fmt: skip

CHARGE_ADMISSION: dict[str, Any] = {
    "session_key": "agent:main:discord:dm:CANARI-CLE",
    "platform": "discord",
    "source": {"chat_id": "CANARI-SALON", "user_id": "CANARI-PERSONNE"},
    "message_id": "CANARI-MESSAGE",
    "text": "CANARI-TEXTE du message entrant",
}


@pytest.fixture
def reglages(tmp_path: Path) -> dict:
    return m.reglages(tmp_path, tmp_path / "hermes")


@pytest.fixture
def table(tmp_path: Path):
    prix = tmp_path / "prix.yaml"
    prix.write_text(
        "prix:\n  meta/muse-ember:\n    entree: 1.0\n    sortie: 2.0\n",
        encoding="utf-8",
    )
    return charger_table(prix)


def lignes_du_flux(reglages: dict) -> list[dict]:
    dossier = Path(reglages["chemins"]["flux"])
    if not dossier.is_dir():
        return []
    return [
        json.loads(ligne)
        for f in sorted(dossier.glob("*.jsonl"))
        for ligne in f.read_text(encoding="utf-8").splitlines()
        if ligne.strip()
    ]


# ------------------------------------------------------------------ V23-5


def test_v23_5_hors_session(reglages: dict, table) -> None:
    ev = crochets().depuis_post_auxiliary_call(CHARGE_AUX, reglages, table)
    assert ev == {
        "type": "appel_auxiliaire",
        "source": "post_auxiliary_call",
        "statut": "hors_session",
        "outil": "title_generation",
        "modele": "meta/muse-ember",
        "fournisseur": "openrouter",
        "tokens_entree": 256,
        "tokens_sortie": 12,
        "duree_ms": 420,
        # 256 x 1,0 / 1e6 + 12 x 2,0 / 1e6
        "cout_usd": pytest.approx(0.00028),
    }
    assert valider(ev, reglages) == []


def test_v23_5_session_et_erreur(reglages: dict, table) -> None:
    en_session = {**CHARGE_AUX, "session_id": "s-j1"}
    assert crochets().depuis_post_auxiliary_call(en_session, reglages, table)[
        "statut"
    ] == ("session")
    erreur = {**en_session, "error": "RateLimit: CANARI-ERREUR", "error_type": "RateLimit",
              "usage": None, "response": None}  # fmt: skip
    ev = crochets().depuis_post_auxiliary_call(erreur, reglages, table)
    assert ev["statut"] == "erreur"
    assert "cout_usd" not in ev
    assert "CANARI" not in json.dumps(ev)


def test_v23_5_rien_d_autre_ne_sort(reglages: dict, table) -> None:
    ev = crochets().depuis_post_auxiliary_call(
        {**CHARGE_AUX, "session_id": "session-CANARI-S", "turn_id": "tour-CANARI"},
        reglages,
        table,
    )
    assert "CANARI" not in json.dumps(ev)


def test_v23_5_modele_de_la_reponse_et_champ_hors_forme(reglages: dict, table) -> None:
    charge = {**CHARGE_AUX, "model": "", "aux_task": "tâche avec blanc"}
    ev = crochets().depuis_post_auxiliary_call(charge, reglages, table)
    assert ev["modele"] == "meta/muse-ember"
    assert "outil" not in ev
    assert valider(ev, reglages) == []


def test_v23_5_cout_inconnu_absent(reglages: dict, table) -> None:
    charge = {**CHARGE_AUX, "model": "x/absent-de-la-table", "response_model": None}
    ev = crochets().depuis_post_auxiliary_call(charge, reglages, table)
    assert "cout_usd" not in ev


def test_v23_5_table_du_module_par_defaut(reglages: dict) -> None:
    ev = crochets().depuis_post_auxiliary_call(CHARGE_AUX, reglages)
    # prix.yaml de l'évaluateur : 0,10 en entrée, 0,50 en sortie pour meta/muse-ember.
    assert ev["cout_usd"] == pytest.approx(256 * 0.10 / 1e6 + 12 * 0.50 / 1e6)


# ------------------------------------------------------------------ V23-6


def test_v23_6_admission(reglages: dict) -> None:
    ev = crochets().depuis_post_gateway_admission(CHARGE_ADMISSION, reglages)
    assert ev == {
        "type": "admission",
        "statut": "admis",
        "source": "post_gateway_admission",
        "outil": "discord",
    }
    assert "CANARI" not in json.dumps(ev)
    assert valider(ev, reglages) == []


def test_v23_6_crochets_ecrivent_et_rendent_none(
    reglages: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_9")
    monkeypatch.delenv("HERMES_KANBAN_BOARD", raising=False)
    prix = tmp_path / "prix.yaml"
    prix.write_text("prix:\n  meta/muse-ember:\n    entree: 1.0\n    sortie: 2.0\n")
    c = crochets().Crochets(reglages, prix=prix)
    assert c.post_gateway_admission(**CHARGE_ADMISSION) is None
    assert c.post_auxiliary_call(**CHARGE_AUX) is None
    lignes = lignes_du_flux(reglages)
    assert [x["type"] for x in lignes] == ["admission", "appel_auxiliaire"]
    assert {x["profil"] for x in lignes} == {"juriste"}
    assert {x["carte"] for x in lignes} == {"t_9"}
    assert lignes[1]["cout_usd"] == pytest.approx(0.00028)
    assert "CANARI" not in json.dumps(lignes)


def test_v23_6_jamais_handled(reglages: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    c = crochets().Crochets(reglages)
    for texte in ("", "/stop", "handled", "{'action': 'handled'}"):
        assert c.post_gateway_admission(**{**CHARGE_ADMISSION, "text": texte}) is None


def test_v23_6_fail_open(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Le parent du dossier du flux manque : l'écriture échoue, le crochet ne lève pas."""
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    r = m.reglages(tmp_path, tmp_path / "hermes")
    r["chemins"]["flux"] = str(tmp_path / "absent" / "encore" / "Flux")
    c = crochets().Crochets(r)
    assert c.post_gateway_admission(**CHARGE_ADMISSION) is None
    assert c.post_auxiliary_call(**CHARGE_AUX) is None
    assert c.post_auxiliary_call(usage="pas une table", api_duration="x") is None


def test_v23_6_reglages_absents_rien_ecrit(tmp_path: Path) -> None:
    c = crochets().Crochets(None)
    assert c.post_gateway_admission(**CHARGE_ADMISSION) is None
    assert c.post_auxiliary_call(**CHARGE_AUX) is None
    assert not (tmp_path / "Empire" / "Flux").exists()


def test_v23_6_source_retiree_rien_ecrit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    r = m.reglages(tmp_path, tmp_path / "hermes", cout={"sources": ["admissions"]})
    c = crochets().Crochets(r)
    c.post_auxiliary_call(**CHARGE_AUX)
    assert lignes_du_flux(r) == []
    c.post_gateway_admission(**CHARGE_ADMISSION)
    assert [x["type"] for x in lignes_du_flux(r)] == ["admission"]
    (tmp_path / "b").mkdir(exist_ok=True)
    r2 = m.reglages(
        tmp_path / "b", tmp_path / "hermes", cout={"sources": ["auxiliaires"]}
    )
    c2 = crochets().Crochets(r2)
    c2.post_gateway_admission(**CHARGE_ADMISSION)
    assert lignes_du_flux(r2) == []
    c2.post_auxiliary_call(**CHARGE_AUX)
    assert [x["type"] for x in lignes_du_flux(r2)] == ["appel_auxiliaire"]

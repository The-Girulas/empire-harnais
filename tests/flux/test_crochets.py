"""Les crochets de l'observateur : charges utiles réelles de Hermes en entrée, bonne ligne en sortie."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from pathlib import Path

import pytest

from empire_harnais.flux.crochets import Observateur

from . import charges_hermes as ch
from .conftest import lignes_du_flux, octets_du_flux

# Colonnes de la table sessions utilisées, telles que dans hermes_state_common.py:461-499.
SCHEMA_SESSIONS = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, model TEXT, started_at REAL NOT NULL,
    input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0, cache_write_tokens INTEGER DEFAULT 0,
    reasoning_tokens INTEGER DEFAULT 0, estimated_cost_usd REAL, actual_cost_usd REAL,
    cost_status TEXT
)
"""


@pytest.fixture
def hermes_home(tmp_path, monkeypatch) -> Path:
    """Un HERMES_HOME de profil réel sur disque, avec une state.db au schéma de Hermes."""
    home = tmp_path / "hermes" / "profiles" / "juriste"
    home.mkdir(parents=True)
    con = sqlite3.connect(home / "state.db")
    con.execute(SCHEMA_SESSIONS)
    con.executemany(
        "INSERT INTO sessions (id, source, model, started_at, input_tokens, output_tokens, "
        "cache_read_tokens, cache_write_tokens, estimated_cost_usd, actual_cost_usd) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                "20261028_140600_ef34gh",
                "subagent",
                "z-ai/glm-5.3-flash",
                1.0,
                900,
                120,
                100,
                0,
                0.0031,
                None,
            ),
            (
                "20261028_140500_ab12cd",
                "discord",
                "xiaomi/mimo-v2",
                1.0,
                5000,
                700,
                2000,
                10,
                0.02,
                0.0185,
            ),
        ],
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


@pytest.fixture
def observateur(reglages, hermes_home) -> Observateur:
    return Observateur(reglages)


def test_un_appel_d_outil_donne_la_bonne_ligne(observateur, reglages):
    observateur.post_tool_call(**ch.post_tool_call())
    (ligne,) = lignes_du_flux(reglages)
    assert ligne == {
        "ts": ligne["ts"],
        "profil": "juriste",
        "type": "outil",
        "statut": "ok",
        "duree_ms": 42,
        "outil": "terminal",
        "source": "post_tool_call",
    }


def test_un_appel_bloque_donne_le_statut_bloque_sans_le_message(observateur, reglages):
    observateur.post_tool_call(**ch.post_tool_call_bloque())
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "bloque" and ligne["outil"] == "kanban_complete"
    assert ligne["duree_ms"] == 0


def test_un_refus_d_approbation_arrive_en_erreur_et_s_ecrit_bloque(
    observateur, reglages
):
    """Hermes livre le refus d'approbation avec status="error" (model_tools.py:656-661) ;
    seule la clé `status` du résultat, qui vaut "blocked", le distingue d'une erreur."""
    observateur.post_tool_call(**ch.post_tool_call_refus_approbation())
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["statut"], ligne["outil"], ligne["duree_ms"]) == (
        "bloque",
        "terminal",
        3,
    )
    brut = octets_du_flux(reglages).decode("utf-8")
    assert "CONTENU" not in brut and "user_summary" not in brut


def test_le_statut_bloque_d_un_refus_suit_le_reglage(reglages, hermes_home):
    reglages["flux"]["statuts_outil"]["blocked"] = "refus_garde"
    Observateur(reglages).post_tool_call(**ch.post_tool_call_refus_approbation())
    assert lignes_du_flux(reglages)[0]["statut"] == "refus_garde"


@pytest.mark.parametrize(
    "resultat",
    [
        '{"error": "x", "status": "blocked"',  # JSON tronqué
        "pas du JSON du tout",
        '["blocked"]',
        '{"error": "x", "status": ["blocked"]}',
        '{"error": "x", "status": "error"}',
        '{"error": "x", "detail": {"status": "blocked"}}',
        None,
        "[" * 100_000,  # trop profond pour json.loads (RecursionError)
    ],
)
def test_une_erreur_ordinaire_ou_illisible_reste_erreur_sans_lever(
    observateur, reglages, resultat
):
    charge = ch.post_tool_call(status="error")
    charge["result"] = resultat
    observateur.post_tool_call(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "erreur"


def test_la_docstring_borne_le_statut_blocked_au_terminal():
    """La docstring ne dit plus qu'un refus d'approbation porte toujours "status": "blocked" :
    elle borne ce marqueur au terminal et cite les refus qui ne le portent pas."""
    from empire_harnais.flux import crochets

    doc = " ".join((crochets.__doc__ or "").split())
    assert "son résultat portant" not in doc
    for citation in (
        "tools/terminal_tool.py:1033-1039, 1106",
        "(1401)",
        "tools/code_execution_tool.py:530-535, 775-777",
        "tools/computer_use/tool.py:404",
        # Re-disposé par W2 : la limite « impossible sans lire le texte du message » est levée,
        # la marque constante des gabarits de refus de Hermes les reconnaît.
        "La marque des refus (W2, R23)",
        "flux.prefixes_refus",
    ):
        assert citation in doc, citation
    assert "impossible sans lire le texte du message" not in doc


def test_un_resultat_deja_en_dictionnaire_est_lu_aussi(observateur, reglages):
    """`_tool_result_observer_fields` accepte un résultat déjà décodé (model_tools.py:659)."""
    charge = ch.post_tool_call_refus_approbation()
    charge["result"] = json.loads(charge["result"])
    observateur.post_tool_call(**charge)
    assert lignes_du_flux(reglages)[0]["statut"] == "bloque"


def test_un_appel_reussi_n_est_jamais_relu_en_bloque(observateur, reglages):
    charge = ch.post_tool_call(status="ok")
    charge["result"] = '{"status": "blocked"}'
    observateur.post_tool_call(**charge)
    assert lignes_du_flux(reglages)[0]["statut"] == "ok"


@pytest.mark.parametrize(
    "statut_hermes, statut_flux",
    [("error", "erreur"), ("cancelled", "annule"), ("?", "inconnu")],
)
def test_les_autres_statuts_d_outil(observateur, reglages, statut_hermes, statut_flux):
    observateur.post_tool_call(**ch.post_tool_call(status=statut_hermes))
    assert lignes_du_flux(reglages)[0]["statut"] == statut_flux


def test_aucun_contenu_ne_passe_au_flux(observateur, reglages):
    observateur.post_tool_call(**ch.post_tool_call())
    observateur.post_tool_call(**ch.post_tool_call_bloque())
    observateur.post_tool_call(**ch.post_tool_call_refus_approbation())
    observateur.subagent_start(**ch.subagent_start())
    observateur.subagent_stop(**ch.subagent_stop())
    observateur.on_session_finalize(**ch.on_session_finalize())
    brut = octets_du_flux(reglages).decode("utf-8")
    assert len(brut.splitlines()) == 6
    for marqueur in ch.MARQUEURS:
        assert marqueur.split(" ")[0] not in brut
    for interdit in (
        "args",
        "result",
        "child_goal",
        "child_summary",
        "tool_call_history",
        "notes/x.md",
    ):
        assert interdit not in brut


def test_le_debut_d_un_sous_agent(observateur, reglages):
    observateur.subagent_start(**ch.subagent_start())
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["source"]) == (
        "sous_agent",
        "demarre",
        "subagent_start",
    )


def test_la_fin_d_un_sous_agent_porte_modele_tokens_et_cout(observateur, reglages):
    observateur.subagent_stop(**ch.subagent_stop())
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "termine" and ligne["duree_ms"] == 61234
    assert ligne["modele"] == "z-ai/glm-5.3-flash"
    assert (ligne["tokens_entree"], ligne["tokens_sortie"], ligne["cout_usd"]) == (
        1000,
        120,
        0.0031,
    )


def test_un_sous_agent_echoue_sans_session_connue(observateur, reglages):
    observateur.subagent_stop(
        **ch.subagent_stop(child_status="failed", child_session_id="inconnue")
    )
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "echoue"
    assert "modele" not in ligne and "cout_usd" not in ligne


@pytest.mark.parametrize(
    "statut_hermes, statut_flux",
    [
        # Statuts que Hermes v0.22.5 passe à subagent_stop (child_status) :
        ("completed", "termine"),  # tools/delegate_tool_child_run.py:629
        ("failed", "echoue"),  # tools/delegate_tool_child_run.py:620, 629
        (
            "interrupted",
            "interrompu",
        ),  # delegate_tool_child_run.py:607 ; delegate_tool_dispatch.py:141
        # Enfant qui a levé : tools/delegate_tool.py:421, delegate_tool_dispatch.py:146,
        # delegate_tool_child_run.py:1004 (hors délai dépassé).
        ("error", "echoue"),
        ("timeout", "expire"),  # tools/delegate_tool_child_run.py:1004
    ],
)
def test_chaque_statut_de_fin_de_sous_agent_est_connu(
    observateur, reglages, statut_hermes, statut_flux
):
    observateur.subagent_stop(**ch.subagent_stop(child_status=statut_hermes))
    assert lignes_du_flux(reglages)[0]["statut"] == statut_flux


def test_la_fin_de_session_prefere_le_cout_reel(observateur, reglages):
    observateur.on_session_finalize(**ch.on_session_finalize())
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["source"]) == (
        "session",
        "finalisee",
        "on_session_finalize",
    )
    assert ligne["modele"] == "xiaomi/mimo-v2"
    assert (ligne["tokens_entree"], ligne["tokens_sortie"], ligne["cout_usd"]) == (
        7010,
        700,
        0.0185,
    )


def test_la_lecture_de_state_db_ne_la_modifie_pas(observateur, hermes_home):
    avant = hashlib.sha256((hermes_home / "state.db").read_bytes()).hexdigest()
    observateur.on_session_finalize(**ch.on_session_finalize())
    observateur.subagent_stop(**ch.subagent_stop())
    assert hashlib.sha256((hermes_home / "state.db").read_bytes()).hexdigest() == avant
    assert not (hermes_home / "state.db-wal").exists()


def test_le_reglage_d_enrichissement_change_le_comportement(reglages, hermes_home):
    reglages["flux"]["enrichir_sessions"] = False
    Observateur(reglages).on_session_finalize(**ch.on_session_finalize())
    (ligne,) = lignes_du_flux(reglages)
    assert "modele" not in ligne


def test_une_session_sans_identifiant(observateur, reglages):
    observateur.on_session_finalize(**ch.on_session_finalize(session_id=None))
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "finalisee" and "modele" not in ligne


def test_un_worker_kanban_porte_sa_carte_et_son_board(
    observateur, reglages, monkeypatch
):
    # Variables posées par le répartiteur sur chaque worker (hermes_cli/kanban_db_dispatch.py:2812, 2852).
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_9f8e7d")
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "chantier")
    observateur.post_tool_call(**ch.post_tool_call())
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["carte"], ligne["board"]) == ("t_9f8e7d", "chantier")


def test_le_profil_default_et_le_profil_epingle(reglages, hermes_home, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", reglages["chemins"]["hermes"])
    Observateur(reglages).post_tool_call(**ch.post_tool_call())
    monkeypatch.setenv("HERMES_PROFILE", "chasseur")
    Observateur(reglages).post_tool_call(**ch.post_tool_call())
    assert [ligne["profil"] for ligne in lignes_du_flux(reglages)] == [
        "default",
        "chasseur",
    ]


def test_un_crochet_ne_casse_jamais_la_session(tmp_path, reglages, hermes_home, caplog):
    reglages["chemins"]["flux"] = str(tmp_path / "absent" / "Flux")
    observateur = Observateur(reglages)
    with caplog.at_level(logging.WARNING):
        observateur.post_tool_call(**ch.post_tool_call())
        observateur.post_tool_call(**ch.post_tool_call())
    assert sum("flux" in r.getMessage() for r in caplog.records) == 1


def test_des_reglages_illisibles_eteignent_l_observateur_sans_ecrire(
    tmp_path, hermes_home, caplog
):
    illisible = tmp_path / "empire.yaml"
    illisible.write_text("chemins: [pas: une: table\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        observateur = Observateur.depuis_reglages(str(illisible))
    assert not observateur.actif
    observateur.post_tool_call(**ch.post_tool_call())
    observateur.on_session_finalize(**ch.on_session_finalize())
    assert any("éteint" in r.getMessage() for r in caplog.records)
    assert not list(tmp_path.rglob("*.jsonl"))


def test_un_fichier_de_reglages_nomme_mais_absent_eteint_aussi(tmp_path, hermes_home):
    assert not Observateur.depuis_reglages(str(tmp_path / "absent.yaml")).actif


def test_une_charge_utile_malformee_ne_leve_jamais(observateur, reglages):
    observateur.post_tool_call(
        status=["pas", "hachable"], duration_ms="12", tool_name=None
    )
    observateur.subagent_stop(child_status={"x": 1}, child_session_id=42)
    lignes = lignes_du_flux(reglages)
    assert [ligne["statut"] for ligne in lignes] == ["inconnu", "inconnu"]
    assert "duree_ms" not in lignes[0] and "outil" not in lignes[0]

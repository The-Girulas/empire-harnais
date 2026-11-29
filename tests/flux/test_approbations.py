"""Le crochet post_approval_response (B5, reste d'A3, R23) : un refus d'approbation hors terminal
arrive au flux en `bloque`, sans la commande ni la description."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais.flux.crochets import Observateur

from . import charges_appels as ca
from . import charges_hermes as ch
from .conftest import lignes_du_flux, octets_du_flux


@pytest.fixture
def observateur(reglages, monkeypatch) -> Observateur:
    home = Path(reglages["chemins"]["hermes"]) / "profiles" / "juriste"
    home.mkdir(parents=True)
    for nom in (
        "HERMES_KANBAN_TASK",
        "HERMES_KANBAN_BOARD",
        "HERMES_PROFILE",
        "HERMES_PROFILE_NAME",
    ):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setenv("HERMES_HOME", str(home))
    return Observateur(reglages)


def test_un_refus_d_execute_code_donne_une_ligne_bloque_sans_contenu(
    observateur, reglages
):
    observateur.post_approval_response(**ca.post_approval_response())
    (ligne,) = lignes_du_flux(reglages)
    assert ligne == {
        "ts": ligne["ts"],
        "profil": "juriste",
        "type": "approbation",
        "statut": "bloque",
        "outil": "execute_code",
        "source": "post_approval_response",
    }
    brut = octets_du_flux(reglages).decode("utf-8")
    assert not [m for m in ca.MARQUEURS if m in brut]


def test_seuls_choice_pattern_key_et_decided_by_sont_lus(observateur, reglages):
    """`command` et `description` portent la commande : chaque autre champ lève à la lecture."""
    charge = ca.post_approval_response(decided_by="aux_llm", choice="smart_deny")
    for champ in (
        "command",
        "description",
        "pattern_keys",
        "session_key",
        "surface",
        "turn_id",
        "tool_call_id",
        "session_id",
    ):
        charge[champ] = ca.Poison()
    observateur.post_approval_response(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["outil"]) == (
        "approbation_juge",
        "bloque",
        "execute_code",
    )


@pytest.mark.parametrize(
    ("choice", "statut"),
    [
        ("deny", "bloque"),
        ("timeout", "bloque"),
        ("cancelled", "bloque"),
        ("notify_failed", "bloque"),
        ("smart_deny", "bloque"),
        ("once", "accorde"),
        ("session", "accorde"),
        ("always", "accorde"),
        ("smart_approve", "accorde"),
        ("transport_timeout", "inconnu"),
    ],
)
def test_chaque_choix_a_son_statut(observateur, reglages, choice, statut):
    observateur.post_approval_response(**ca.post_approval_response(choice=choice))
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == statut


def test_computer_use_est_reconnu_a_son_pattern_key(observateur, reglages):
    observateur.post_approval_response(
        **ca.post_approval_response(pattern_key="cua:click:ask")
    )
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["outil"] == "computer_use" and ligne["statut"] == "bloque"


@pytest.mark.parametrize(
    "pattern_key",
    [
        "recursive delete",
        "ssh_config_write",
        "plugin_rule:send_mail",
        ca.CONTENU_DESCRIPTION,
    ],
)
def test_sans_motif_connu_l_outil_reste_absent_et_le_pattern_key_ne_passe_pas(
    observateur, reglages, pattern_key
):
    observateur.post_approval_response(
        **ca.post_approval_response(pattern_key=pattern_key)
    )
    (ligne,) = lignes_du_flux(reglages)
    assert "outil" not in ligne and ligne["statut"] == "bloque"
    assert pattern_key not in octets_du_flux(reglages).decode("utf-8")


def test_une_valeur_de_decided_by_inconnue_ne_se_fait_pas_passer_pour_humaine(
    observateur, reglages
):
    observateur.post_approval_response(
        **ca.post_approval_response(decided_by="regle_x")
    )
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["type"] == "approbation_autre"


def test_le_plugin_declare_et_enregistre_les_deux_crochets():
    import yaml

    depot = Path(__file__).resolve().parents[2]
    manifeste = yaml.safe_load(
        (depot / "plugins" / "empire-observateur" / "plugin.yaml").read_text()
    )
    assert {"post_api_request", "post_approval_response"} <= set(
        manifeste["provides_hooks"]
    )
    code = (depot / "plugins" / "empire-observateur" / "__init__.py").read_text(
        encoding="utf-8"
    )
    assert '"post_api_request"' in code and '"post_approval_response"' in code


# ------------------------------------------------------------- R23 : les refus sans personne


def test_la_docstring_dit_l_impossible_pour_les_refus_sans_personne():
    """post_approval_response ne part que si une personne ou le juge répond : les refus en cron,
    en -q (chaque worker du Tableau) et sur une plateforme sans personne n'émettent aucun crochet
    (`_denied`, tools/approval.py:1247-1253 ; `_blocked`, approval.py:1004-1013 et 1026)."""
    from empire_harnais.flux import appels, crochets

    for module in (crochets, appels):
        doc = " ".join((module.__doc__ or "").split())
        assert "fait enfin arriver" not in doc and "les refus d'approbation hors terminal" not in doc
        for citation in (
            "impossible",
            "tools/approval.py:1247-1253",
            "1004-1013",
            "HERMES_CRON_SESSION",
            "refus_sans_personne",
        ):
            assert citation in doc, (module.__name__, citation)


def test_les_emetteurs_de_post_approval_response_sont_bien_sources():
    """Manque 4 de B5 : tools/file_tools_write_guards.py:335 émet post_approval_response pour
    l'écriture d'un fichier d'instructions protégé (pattern_key protected_instruction_file,
    ligne 330), pas pour la config SSH ; celle-ci passe par la porte commune
    (_run_approval_gate, pattern_key ssh_config_write, lignes 389-401), qui émet le crochet par
    le panneau de la CLI (tools/approval.py:916) ou par la passerelle."""
    import re

    from empire_harnais.flux import appels

    doc = " ".join((appels.__doc__ or "").split())
    for citation in (
        "tools/file_tools_write_guards.py:330, 335",
        "protected_instruction_file",
        "ssh_config_write",
        "file_tools_write_guards.py:389-401",
        "tools/approval.py:968",
    ):
        assert citation in doc, citation
    assert not re.search(r"SSH[^.;]{0,80}:335", doc)


def test_la_parade_de_r23_est_dite_branchee():
    from empire_harnais.flux import appels, crochets

    for module in (appels, crochets):
        doc = " ".join((module.__doc__ or "").split())
        assert "non branchée" not in doc and "geste du pilote" not in doc
        assert "_statut_hermes_outil" in doc


def _resultat_refus_sans_personne(avec_resume: bool = True) -> str:
    """Le résultat d'execute_code refusé sans personne : `_error_result(message,
    user_summary=...)` (tools/code_execution_tool.py:530-535, 775-777), où le garde a rendu
    `_denied(..., outcome="blocked", noun="code")` (tools/approval.py:541-547, 1247-1253)."""
    return ch.resultat_refus_execute_code(avec_resume=avec_resume)


def test_la_parade_reconnait_le_refus_sans_personne_d_execute_code():
    from empire_harnais.flux.appels import refus_sans_personne

    assert refus_sans_personne("execute_code", _resultat_refus_sans_personne()) is True
    assert refus_sans_personne("execute_code", json.loads(_resultat_refus_sans_personne()))


@pytest.mark.parametrize(
    ("outil", "resultat"),
    [
        # sans user_summary : refus du juge sans humain, approbation en attente, erreur ordinaire
        ("execute_code", ch.resultat_refus_execute_code(avec_resume=False)),
        ("execute_code", json.dumps({"status": "success", "output": "x", "user_summary": "y"})),
        ("execute_code", json.dumps({"status": "error", "error": "x", "user_summary": ""})),
        ("execute_code", "pas du JSON"),
        ("execute_code", None),
        # les autres outils n'ont pas cette preuve (computer_use : tool.py:404)
        ("computer_use", ch.resultat_refus_computer_use()),
        ("terminal", _resultat_refus_sans_personne()),
    ],
)
def test_la_parade_ne_voit_rien_d_autre(outil, resultat):
    from empire_harnais.flux.appels import refus_sans_personne

    assert refus_sans_personne(outil, resultat) is False


def test_la_parade_ne_lit_que_la_presence_des_cles():
    """`user_summary` et `error` portent le texte du refus : seuls leur type et leur présence
    comptent, rien n'est recopié."""
    from empire_harnais.flux.appels import refus_sans_personne

    resultat = {"status": "error", "error": "x", "user_summary": ch.CONTENU_REFUS_HUMAIN}
    assert refus_sans_personne("execute_code", resultat) is True

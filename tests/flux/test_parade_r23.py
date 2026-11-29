"""La parade de R23, branchée par B5b dans `_statut_hermes_outil` (flux/crochets.py) : le refus
d'approbation d'execute_code, que post_approval_response ne voit pas sans personne (cron, -q,
plateforme sans personne : tools/approval.py:1247-1253), arrive au flux en « bloque » par
post_tool_call. Les autres refus hors terminal s'écrivent « bloque » par leur marque (W2,
tests/flux/test_refus_bloque.py) ; une erreur sans la marque reste « erreur ».
Tiré de tests/flux/test_crochets.py, qui dépassait 400 lignes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais.flux.crochets import Observateur

from . import charges_hermes as ch
from .conftest import lignes_du_flux, octets_du_flux


@pytest.fixture
def hermes_home(reglages, monkeypatch) -> Path:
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
    return home


@pytest.fixture
def observateur(reglages, hermes_home) -> Observateur:
    return Observateur(reglages)


def test_un_refus_d_execute_code_s_ecrit_bloque(observateur, reglages):
    """La parade de R23, branchée (B5b) : le refus d'execute_code par le garde, sans personne
    (cron, -q, plateforme sans personne : aucun post_approval_response, tools/approval.py:
    1247-1253) ou par une personne, porte `user_summary` (`_denied`, approval.py:541-547 ;
    `_error_result`, tools/code_execution_tool.py:530-535, 777). Hermes le livre en "error" ;
    le flux l'écrit « bloque », sans rien recopier du résultat."""
    resultat = ch.resultat_refus_execute_code(avec_resume=True)
    observateur.post_tool_call(
        **ch.post_tool_call_refus_hors_terminal("execute_code", resultat)
    )
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["statut"], ligne["outil"]) == ("bloque", "execute_code")
    brut = octets_du_flux(reglages).decode("utf-8")
    assert "CONTENU" not in brut and "user_summary" not in brut


def test_le_statut_d_un_refus_d_execute_code_suit_le_reglage(reglages, hermes_home):
    reglages["flux"]["statuts_outil"]["blocked"] = "refus_garde"
    resultat = ch.resultat_refus_execute_code(avec_resume=True)
    Observateur(reglages).post_tool_call(
        **ch.post_tool_call_refus_hors_terminal("execute_code", resultat)
    )
    assert lignes_du_flux(reglages)[0]["statut"] == "refus_garde"


@pytest.mark.parametrize(
    "outil, resultat",
    [
        # execute_code, refus sans la phrase pour l'humain (approval.py:786-793 ; 567-600) :
        ("execute_code", ch.resultat_refus_execute_code(avec_resume=False)),
        # computer_use : tools/computer_use/tool.py:404.
        ("computer_use", ch.resultat_refus_computer_use()),
        # write_file vers la config SSH : tools/file_tools.py:877, 883-884.
        ("write_file", ch.resultat_refus_ecriture()),
        # un autre outil qui rendrait la forme d'execute_code : la parade ne vaut que pour lui.
        ("terminal", ch.resultat_refus_execute_code(avec_resume=True)),
    ],
    ids=[
        "execute_code-sans-resume",
        "computer_use",
        "write_file",
        "terminal-forme-execute_code",
    ],
)
def test_une_erreur_sans_la_marque_du_refus_reste_erreur(
    observateur, reglages, outil, resultat
):
    """Re-disposé par W2 : ces résultats ont la forme d'un refus, mais leur `error` ne s'ouvre pas
    par la marque des refus de Hermes (« BLOCKED », flux.prefixes_refus) : une erreur ordinaire,
    écrite « erreur ». Les vrais refus de ces outils s'écrivent « bloque »
    (tests/flux/test_refus_bloque.py). Rien du résultat n'est recopié."""
    observateur.post_tool_call(**ch.post_tool_call_refus_hors_terminal(outil, resultat))
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["statut"], ligne["outil"]) == ("erreur", outil)
    brut = octets_du_flux(reglages).decode("utf-8")
    assert "CONTENU" not in brut and "user_summary" not in brut


def test_une_execution_reussie_ou_une_erreur_ordinaire_d_execute_code_n_est_pas_un_refus(
    observateur, reglages
):
    for statut, resultat in (
        ("ok", json.dumps({"status": "success", "output": "x", "user_summary": "y"})),
        ("error", json.dumps({"status": "error", "error": "NameError: x"})),
    ):
        observateur.post_tool_call(
            **ch.post_tool_call_refus_hors_terminal("execute_code", resultat)
            | {"status": statut}
        )
    assert [x["statut"] for x in lignes_du_flux(reglages)] == ["ok", "erreur"]

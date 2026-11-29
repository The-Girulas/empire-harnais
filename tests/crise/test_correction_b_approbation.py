"""Correction de la vague 2, part des branchements : la sortie de crise à l'approbation native
(V25-6, G10 point 7 ; arbitrage 11).

Le rappel `pre_tool_call` rend `{"action": "approve", ...}`, que Hermes soumet à sa porte
d'approbation humaine (hermes_cli/plugins.py, `_get_pre_tool_call_directive_details` et
`_resolve_block_from_details` ; tools/approval.py, `request_tool_approval`), pour une redescente
vers le mode de rang 0, et pour elle seule. Sans Hermes.
"""

from __future__ import annotations

import json

import pytest

from empire_harnais.crise import approbation
from empire_harnais.crise.approbation import Crochet, demande, modes_vises

SORTIE = (
    'empire crise redescendre veille --auteur default --raison "accord du 19/11" '
    "--critere objectifs_ou_stable"
)


def _terminal(commande: str, reglages=None):
    return demande("terminal", {"command": commande}, reglages or {})


def test_11_la_sortie_vers_le_rang_0_demande_l_approbation():
    d = _terminal(SORTIE)
    assert d is not None and d["action"] == "approve"
    assert "rang 0" in d["message"] and d["rule_key"].startswith(approbation.REGLE)


@pytest.mark.parametrize(
    "commande",
    [
        "empire crise redescendre alerte --auteur default --raison r",
        "empire crise etat",
        "empire crise declarer crise --auteur a --chef b",
        "ls -la",
        "echo redescendre",
    ],
)
def test_11_une_redescente_intermediaire_ou_un_autre_geste_passe(commande):
    assert _terminal(commande) is None


@pytest.mark.parametrize(
    "commande",
    [
        "cd /tmp && empire crise redescendre veille --auteur a --raison r",
        "empire crise --config /x/empire.yaml redescendre --auteur a --raison r veille",
        "python -m empire_harnais.crise redescendre veille --auteur a --raison r",
        "empire crise etat; empire crise redescendre veille --auteur a --raison r",
        "empire crise redescendre $MODE --auteur a --raison r",
        "empire crise redescendre --auteur a --raison r",
        "empire crise redescendre 'veille --auteur a",
    ],
)
def test_11_les_formes_du_shell_et_le_doute_demandent(commande):
    d = _terminal(commande)
    assert d is not None and d["action"] == "approve", commande


def test_11_deux_valeurs_de_crise_modes_le_rang_0_suit_la_cle():
    """Essai à deux valeurs : `crise.modes` change le mode de rang 0."""
    autres = {"crise": {"modes": ["calme", "veille", "alerte"]}}
    assert (
        _terminal("empire crise redescendre veille --auteur a --raison r") is not None
    )
    assert (
        _terminal("empire crise redescendre veille --auteur a --raison r", autres)
        is None
    )
    assert _terminal("empire crise redescendre calme --auteur a --raison r", autres)


def test_11_execute_code_qui_nomme_la_redescente_demande():
    code = "import subprocess\nsubprocess.run(['empire', 'crise', 'redescendre', 'veille'])"
    assert demande("execute_code", {"code": code}, {})["action"] == "approve"
    assert demande("execute_code", {"code": "print(1)"}, {}) is None


def test_11_la_cle_de_la_regle_porte_l_heure_du_mode_en_cours(tmp_path):
    crise = tmp_path / "Crise"
    crise.mkdir()
    ligne = {"acte": "declaration", "mode": "crise", "ts": "2027-03-01T09:00:00Z"}
    (crise / "registre-modes.jsonl").write_text(
        json.dumps(ligne) + "\n", encoding="utf-8"
    )
    reglages = {"crise": {"dossier": str(crise)}}
    d = _terminal(SORTIE, reglages)
    assert d["rule_key"] == f"{approbation.REGLE}:2027-03-01T09:00:00Z"
    assert _terminal(SORTIE)["rule_key"] == f"{approbation.REGLE}:sans-registre"


def test_11_les_modes_vises_se_lisent_comme_le_shell():
    assert modes_vises("empire crise redescendre veille --auteur a") == ["veille"]
    assert modes_vises("empire crise redescendre --critere x --exercice alerte") == [
        "alerte"
    ]
    assert modes_vises("redescendre veille") == []
    assert modes_vises("'non ferme") is None


def test_11_le_crochet_ne_leve_jamais_et_ses_reglages_illisibles_tiennent_les_defauts():
    def source():
        raise OSError("empire.yaml illisible")

    d = Crochet(source).pre_tool_call(tool_name="terminal", args={"command": SORTIE})
    assert d is not None and d["action"] == "approve"
    assert Crochet(source).pre_tool_call(tool_name="terminal", args=None) is None


# ---------------------------------------------------------------- arbitrage 28


def test_28_le_cout_en_fin_de_ligne_de_la_main_courante(tmp_path):
    """V23-11 : `cout_usd` en fin de ligne, quatre décimales et `USD` ; inconnu, `-`."""
    from datetime import datetime, timezone

    from empire_harnais.crise import main_courante
    from empire_harnais.flux.ecrire import ecrire

    reglages = {"chemins": {"empire": str(tmp_path), "flux": str(tmp_path / "Flux")}}
    base = {"ts": "2027-03-01T09:00:00Z", "source": "pulse", "profil": "juriste"}
    ecrire(base | {"type": "cout", "statut": "depassement", "cout_usd": 0.77}, reglages)
    ecrire(base | {"type": "cout", "statut": "releve"}, reglages)
    lignes = main_courante.produire(
        debut=datetime(2027, 3, 1, tzinfo=timezone.utc),
        fin=datetime(2027, 3, 2, tzinfo=timezone.utc),
        reglages=reglages,
    )
    assert lignes == [
        "2027-03-01T09:00:00Z | juriste | cout | depassement | - | - | 0.7700 USD",
        "2027-03-01T09:00:00Z | juriste | cout | releve | - | - | -",
    ]

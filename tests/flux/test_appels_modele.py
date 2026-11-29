"""Le crochet post_api_request (B5, prépare R45) : une ligne par appel de modèle, sans contenu."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.flux.crochets import Observateur

from . import charges_appels as ca
from .conftest import lignes_du_flux, octets_du_flux


@pytest.fixture
def observateur(reglages, tmp_path, monkeypatch) -> Observateur:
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


def test_une_charge_reelle_donne_une_ligne_sans_aucun_texte(observateur, reglages):
    observateur.post_api_request(**ca.post_api_request())
    (ligne,) = lignes_du_flux(reglages)
    assert (
        ligne
        == {
            "ts": ligne["ts"],
            "profil": "juriste",
            "type": "appel_modele",
            "statut": "ok",
            "duree_ms": 2346,  # 2,3456 s arrondi à la milliseconde
            "modele": "z-ai/glm-5.3-flash",
            "fournisseur": "openrouter",  # R45 : `provider` (turn_response_intake.py:76)
            "tokens_entree": 2000,  # prompt_tokens : entrée 1200 + cache lu 800 + cache écrit 0
            "tokens_sortie": 340,
            "source": "post_api_request",
        }
    )
    brut = octets_du_flux(reglages).decode("utf-8")
    assert not [m for m in ca.MARQUEURS if m in brut]
    assert "CONTENU" not in brut


def test_le_cout_n_est_pas_donne_par_hermes_et_reste_absent(observateur, reglages):
    """`usage` n'a aucun coût (agent/api_request_hooks.py:35-48 retire `raw_usage`)."""
    observateur.post_api_request(**ca.post_api_request())
    (ligne,) = lignes_du_flux(reglages)
    assert "cout_usd" not in ligne


def test_seuls_le_modele_le_fournisseur_l_usage_et_la_duree_sont_lus(observateur, reglages):
    """Le texte de la réponse, les appels d'outils et la requête ne sont jamais touchés : chaque
    champ de contenu est remplacé par une valeur qui lève à la moindre lecture."""
    charge = ca.post_api_request()
    for champ in (
        "response",
        "assistant_message",
        "finish_reason",
        "response_model",
        "base_url",
        "session_id",
        "turn_id",
        "api_request_id",
        "moa_references",
    ):
        charge[champ] = ca.Poison()
    observateur.post_api_request(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["modele"] == "z-ai/glm-5.3-flash" and ligne["tokens_sortie"] == 340
    assert ligne["fournisseur"] == "openrouter"


def test_sans_usage_les_tokens_manquent(observateur, reglages):
    observateur.post_api_request(**ca.post_api_request(avec_usage=False))
    (ligne,) = lignes_du_flux(reglages)
    assert "tokens_entree" not in ligne and "tokens_sortie" not in ligne
    assert ligne["modele"] == "z-ai/glm-5.3-flash"


def test_des_valeurs_hors_forme_ne_passent_pas(observateur, reglages):
    charge = ca.post_api_request()
    charge["usage"] = {"prompt_tokens": -3, "output_tokens": True}
    charge["api_duration"] = "lent"
    charge["model"] = "un modèle avec des espaces"
    charge["response_model"] = "un autre nom hors forme"
    charge["provider"] = "https://openrouter.ai/api/v1"
    observateur.post_api_request(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert set(ligne) == {"ts", "profil", "type", "statut", "source"}


def test_le_reglage_appels_modele_eteint_le_crochet(reglages, observateur):
    reglages["flux"]["appels_modele"] = False
    observateur.post_api_request(**ca.post_api_request())
    assert lignes_du_flux(reglages) == []


def test_un_crochet_qui_echoue_ne_casse_pas_la_session(reglages, monkeypatch, caplog):
    """Un flux impossible à écrire : le crochet journalise et rend None, sans lever."""
    reglages["chemins"]["flux"] = "/chemin/qui/n/existe/pas/Flux"
    observateur = Observateur(reglages)
    assert observateur.post_api_request(**ca.post_api_request()) is None
    assert "non écrite" in caplog.text


# ------------------------------------------------------------- R45 : le fournisseur


@pytest.mark.parametrize("fournisseur", ["openrouter", "custom", "openai-codex", "custom:llama"])
def test_chaque_appel_porte_son_fournisseur(observateur, reglages, fournisseur):
    """R45, tranché par le pilote : le fournisseur configuré de l'appel (`provider`,
    agent/turn_response_intake.py:76), jamais `upstream_provider`, qui vit dans `response`
    avec le texte de la réponse (agent/api_request_hooks.py:149-152)."""
    observateur.post_api_request(**ca.post_api_request(fournisseur=fournisseur))
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["fournisseur"] == fournisseur and ligne["type"] == "appel_modele"


@pytest.mark.parametrize("fournisseur", [None, "", "deux mots", "a/b", 42, True])
def test_un_fournisseur_absent_ou_hors_forme_est_laisse_de_cote(
    observateur, reglages, fournisseur
):
    """Un nom hors forme ne fait pas refuser la ligne : modèle et tokens restent."""
    observateur.post_api_request(**ca.post_api_request(fournisseur=fournisseur))
    (ligne,) = lignes_du_flux(reglages)
    assert "fournisseur" not in ligne and ligne["tokens_sortie"] == 340


def test_la_duree_reste_au_flux_et_aucun_texte(observateur, reglages):
    """R45 garde `duree_ms` (une durée n'est pas un contenu) ; toujours aucun texte."""
    observateur.post_api_request(**ca.post_api_request())
    (ligne,) = lignes_du_flux(reglages)
    assert set(ligne) == {
        "ts", "profil", "type", "statut", "duree_ms", "modele", "fournisseur",
        "tokens_entree", "tokens_sortie", "source",
    }  # fmt: skip
    assert "CONTENU" not in octets_du_flux(reglages).decode("utf-8")

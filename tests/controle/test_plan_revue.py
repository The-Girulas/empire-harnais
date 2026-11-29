"""A3-5 · Le plan de revue complète et adverse : un test par alinéa.

Interface : `plan_revue(intensite, reglages, relecteurs, *, auteur, genre=None) -> dict`.
Un relecteur disponible est une table `{"profil": ..., "modele": ...}` ; sa famille est celle
de son modèle (A3-10). Le plan porte `entrees`, chacune `{"relecteur": <profil>, "couches":
[...]}`, plus `axe` (genre `code`) ou `role` (genre `livrable_client`) ; ou bien `statut:
"humain_requis"` et `raison` (par exemple « 1 sur 2 »). Une entrée adverse porte la couche 3.
`consolider(verdicts, reglages, *, genre=None) -> dict` rend le verdict consolidé `statut` et
`constats` ; avec `fusion: false`, `constats` est la liste des constats de chaque verdict,
séparés, dans l'ordre des verdicts. Un refus lève `ValueError`.
"""

from __future__ import annotations

import pytest

from .aides import CONTROLEUR, avec

CTRL = {"profil": "controleur", "modele": CONTROLEUR}
ZAI = {"profil": "verif-zai", "modele": "z-ai/glm-5"}
XIAOMI = {"profil": "verif-xiaomi", "modele": "xiaomi/autre"}
AUTEUR = {"profil": "chasseur", "modele": "deepseek/v4"}


def _relecteurs(plan: dict) -> list[str]:
    return [e["relecteur"] for e in plan["entrees"]]


def _adverses(plan: dict) -> list[dict]:
    return [e for e in plan.get("entrees", []) if 3 in e["couches"]]


def test_a3_5_intensite_2_une_entree_controleur(controle, reglages):
    """A3-5 : intensité 2 : une entrée, `profils.controleur`."""
    plan = controle.plan_revue(2, reglages, [CTRL], auteur="chasseur")
    assert _relecteurs(plan) == ["controleur"]
    assert isinstance(plan["entrees"][0]["couches"], list)
    assert plan.get("statut") != "humain_requis"


def test_a3_5_intensite_3_couche_3_et_relecteurs_min_d_autres_familles(
    controle, reglages
):
    """A3-5 : intensité 3, couche 3 active : `controle.adverse.relecteurs_min` entrées, chacune
    d'une autre famille que celle des exécutants (`autres_familles` vrai)."""
    plan = controle.plan_revue(3, reglages, [CTRL, XIAOMI, ZAI], auteur="chasseur")
    assert plan.get("statut") != "humain_requis"
    assert len(plan["entrees"]) == 2
    assert len(_adverses(plan)) == 2
    assert set(_relecteurs(plan)) == {"controleur", "verif-zai"}


def test_a3_5_intensite_3_sans_assez_de_relecteurs_humain_requis(controle, reglages):
    """A3-5 : avec moins de relecteurs qu'il n'en faut : `humain_requis`, avec le compte."""
    plan = controle.plan_revue(3, reglages, [CTRL, XIAOMI], auteur="chasseur")
    assert plan["statut"] == "humain_requis"
    assert "1 sur 2" in plan["raison"]


def test_a3_5_autres_familles_faux_admet_la_famille_des_executants(controle, reglages):
    """A3-5 : la règle de famille ne vaut que si `controle.adverse.autres_familles` est vrai."""
    r = avec(reglages, "controle.adverse.autres_familles", False)
    plan = controle.plan_revue(3, r, [CTRL, XIAOMI], auteur="chasseur")
    assert plan.get("statut") != "humain_requis"
    assert set(_relecteurs(plan)) == {"controleur", "verif-xiaomi"}


def test_a3_5_couche_3_inactive_aucune_entree_adverse(controle, reglages):
    """A3-5 : la couche 3 n'est au plan que si 3 est dans `controle.couches_actives`."""
    r = avec(reglages, "controle.couches_actives", [1, 2])
    plan = controle.plan_revue(3, r, [CTRL, ZAI], auteur="chasseur")
    assert _adverses(plan) == []


@pytest.mark.parametrize(
    "intensite, couches, nommee", [(3, [1, 2, 3, 4], "4"), (2, [1, 2, 3, 5], "5")]
)
def test_a3_5_une_couche_4_ou_5_est_refusee_nommee(
    controle, reglages, intensite, couches, nommee
):
    """A3-5 : une couche 4 ou 5 dans `controle.couches_actives` est refusée, nommée."""
    r = avec(reglages, "controle.couches_actives", couches)
    with pytest.raises(ValueError, match=nommee):
        controle.plan_revue(intensite, r, [CTRL, ZAI], auteur="chasseur")


def test_a3_5_genre_code_une_entree_par_axe(controle, reglages):
    """A3-5 : genre `code` : `revue.relecteurs_code.nombre` entrées, une par axe."""
    plan = controle.plan_revue(
        2, reglages, [CTRL, ZAI], auteur="chasseur", genre="code"
    )
    assert len(plan["entrees"]) == 2
    axes = [e["axe"] for e in plan["entrees"]]
    assert len(set(map(str, axes))) == 2


def test_a3_5_genre_code_fusion_faux_constats_separes(controle, reglages):
    """A3-5 : avec `fusion: false`, les constats restent séparés au verdict consolidé."""
    c1 = {"severite": "P2", "constat": "axe 1", "preuve": "p1", "cause": "k1"}
    c2 = {"severite": "P3", "constat": "axe 2", "preuve": "p2", "cause": "k2"}
    verdicts = [
        {"statut": "ecarts", "constats": [c1]},
        {"statut": "ecarts", "constats": [c2]},
    ]
    consolide = controle.consolider(verdicts, reglages, genre="code")
    assert consolide["constats"] == [[c1], [c2]]
    assert consolide["statut"] == "ecarts"


def test_a3_5_livrable_client_une_entree_par_role(controle, reglages):
    """A3-5 : genre `livrable_client` : `revue.relecteurs_livrables_clients.nombre` entrées,
    une par rôle de `roles`."""
    dispo = [CTRL, ZAI, {"profil": "verif-3", "modele": "openai/gpt"}]
    plan = controle.plan_revue(
        2, reglages, dispo, auteur="chasseur", genre="livrable_client"
    )
    assert len(plan["entrees"]) == 3
    assert {e["role"] for e in plan["entrees"]} == {"aveugle", "cas_limites", "trous"}


def test_a3_5_livrable_client_fait_par_humain_jamais_passe(controle, reglages):
    """A3-5 (EX-338) : avec `fait_par_humain: true`, le verdict consolidé n'est jamais `passe` :
    il est `humain_requis` quand tous passent."""
    passe = {"statut": "passe", "constats": []}
    tous = controle.consolider([passe] * 3, reglages, genre="livrable_client")
    assert tous["statut"] == "humain_requis"
    ecart = {
        "statut": "ecarts",
        "constats": [{"severite": "P1", "constat": "c", "preuve": "p", "cause": "k"}],
    }
    un_ecart = controle.consolider(
        [passe, ecart, passe], reglages, genre="livrable_client"
    )
    assert un_ecart["statut"] != "passe"


@pytest.mark.parametrize(
    "intensite, genre", [(2, None), (3, None), (2, "code"), (2, "livrable_client")]
)
def test_a3_5_aucune_entree_ne_nomme_l_auteur(controle, reglages, intensite, genre):
    """A3-5 : aucune entrée ne nomme l'auteur de la carte."""
    dispo = [AUTEUR, CTRL, ZAI, {"profil": "verif-3", "modele": "openai/gpt"}]
    plan = controle.plan_revue(
        intensite, reglages, dispo, auteur="chasseur", genre=genre
    )
    assert "chasseur" not in _relecteurs(plan)

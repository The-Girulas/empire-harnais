"""L3, les garde-fous natifs de Hermes déclarés pour les profils exécutants (R34, EX-238).

Critères : `[source privée]` de la campagne, L3-12 et L3-13. Les feuilles
attendues sont celles que la relève pousse déjà (`releve.cles_hermes.poussees`) ; L3 les rend
profil exécutant par profil exécutant (les clés de `generaux`) et compare un `config.yaml`.
Le module est importé à l'appel, par le montage `enl`.
"""

from __future__ import annotations

import copy
import importlib

import pytest
import yaml

from empire_harnais.config import ReglagesInvalides
from empire_harnais.releve.cles_hermes import poussees

GARDE = {
    "hard_stop_enabled": True,
    "warn_after": {"exact_failure": 2, "same_tool_failure": 3, "idempotent_no_progress": 2},
    "hard_stop_after": {"exact_failure": 5, "same_tool_failure": 8, "idempotent_no_progress": 5},
}  # fmt: skip
EXECUTANTS = ("profil_a", "profil_b", "profil_c")


@pytest.fixture
def enl():
    return importlib.import_module("empire_harnais.routines.enlisement")


def reglages_de(scene, garde=None, stall=True, generaux=EXECUTANTS):
    return scene.avec(
        {
            "profils": {"orchestrateur": "default"},
            "generaux": {g: {"max_turns": None} for g in generaux},
            "hermes": {
                "agent": {"stall_guards": stall, "max_turns": None},
                "tool_loop_guardrails": copy.deepcopy(
                    GARDE if garde is None else garde
                ),
            },
        }
    )


def attendues(reglages, profil):
    return {
        cle: valeur
        for cle, (valeur, _source) in poussees(reglages, profil).items()
        if cle.startswith("tool_loop_guardrails.") or cle == "agent.stall_guards"
    }


def config_complete(reglages, profil) -> dict:
    """Le `config.yaml` d'un profil qui porte toutes les feuilles attendues, imbriquées."""
    arbre: dict = {}
    for cle, valeur in attendues(reglages, profil).items():
        noeud = arbre
        *haut, bas = cle.split(".")
        for part in haut:
            noeud = noeud.setdefault(part, {})
        noeud[bas] = valeur
    return arbre


# ---------------------------------------------------------------- L3-12


def test_l3_12_un_profil_executant_par_cle_de_generaux(enl, scene):
    reg = reglages_de(scene)
    rendu = enl.garde_fous(reg)
    assert set(rendu) == set(EXECUTANTS)
    assert "default" not in rendu


def test_l3_12_les_feuilles_sont_celles_que_la_releve_pousse(enl, scene):
    reg = reglages_de(scene)
    rendu = enl.garde_fous(reg)
    for profil in EXECUTANTS:
        assert rendu[profil] == attendues(reg, profil)
    un = rendu["profil_a"]
    assert un["tool_loop_guardrails.hard_stop_enabled"] is True
    assert un["agent.stall_guards"] is True
    assert un["tool_loop_guardrails.hard_stop_after.exact_failure"] == 5
    assert un["tool_loop_guardrails.warn_after.same_tool_failure"] == 3
    assert not any(k.startswith("agent.max_turns") for k in un)


@pytest.mark.parametrize("valeur", [True, False])
def test_l3_12_hard_stop_enabled_a_deux_valeurs(enl, scene, valeur):
    reg = reglages_de(scene, garde=GARDE | {"hard_stop_enabled": valeur})
    rendu = enl.garde_fous(reg)
    assert all(
        r["tool_loop_guardrails.hard_stop_enabled"] is valeur for r in rendu.values()
    )


@pytest.mark.parametrize("valeur", [True, False])
def test_l3_12_stall_guards_a_deux_valeurs(enl, scene, valeur):
    rendu = enl.garde_fous(reglages_de(scene, stall=valeur))
    assert all(r["agent.stall_guards"] is valeur for r in rendu.values())


def test_l3_12_les_executants_suivent_generaux(enl, scene):
    rendu = enl.garde_fous(reglages_de(scene, generaux=("seul",)))
    assert set(rendu) == {"seul"}


@pytest.mark.parametrize(
    "garde, stall, cle",
    [
        (GARDE | {"hard_stop_enabled": None}, True, "hermes.tool_loop_guardrails.hard_stop_enabled"),
        ({k: v for k, v in GARDE.items() if k != "hard_stop_enabled"}, True,
         "hermes.tool_loop_guardrails.hard_stop_enabled"),
        (GARDE, None, "hermes.agent.stall_guards"),
    ],
    ids=["hard_stop_nul", "hard_stop_absent", "stall_guards_nul"],
)  # fmt: skip
def test_l3_12_un_garde_fou_non_declare_est_refuse(enl, scene, garde, stall, cle):
    reg = reglages_de(scene, garde=garde, stall=stall)
    with pytest.raises(ReglagesInvalides) as refus:
        enl.garde_fous(reg)
    assert cle in str(refus.value)


# ---------------------------------------------------------------- L3-13


def test_l3_13_un_config_complet_ne_donne_aucun_ecart(enl, scene):
    reg = reglages_de(scene)
    assert (
        enl.ecarts_garde_fous(reg, "profil_a", config_complete(reg, "profil_a")) == []
    )


def test_l3_13_une_feuille_absente_est_nommee(enl, scene):
    reg = reglages_de(scene)
    conf = config_complete(reg, "profil_a")
    del conf["agent"]["stall_guards"]
    ecarts = enl.ecarts_garde_fous(reg, "profil_a", conf)
    assert len(ecarts) == 1 and "agent.stall_guards" in ecarts[0]


def test_l3_13_une_autre_valeur_est_nommee_sans_la_valeur(enl, scene):
    reg = reglages_de(scene)
    conf = config_complete(reg, "profil_a")
    conf["tool_loop_guardrails"]["hard_stop_enabled"] = False
    conf["tool_loop_guardrails"]["hard_stop_after"]["exact_failure"] = 97
    ecarts = enl.ecarts_garde_fous(reg, "profil_a", conf)
    assert len(ecarts) == 2
    texte = "\n".join(ecarts)
    assert "tool_loop_guardrails.hard_stop_enabled" in texte
    assert "tool_loop_guardrails.hard_stop_after.exact_failure" in texte
    assert "97" not in texte and "False" not in texte and "false" not in texte


def test_l3_13_un_profil_hors_de_generaux_est_refuse(enl, scene):
    reg = reglages_de(scene)
    with pytest.raises(ValueError):
        enl.ecarts_garde_fous(reg, "default", {})


def test_l3_13_verifier_profils_lit_chaque_config_des_executants(enl, scene):
    reg = reglages_de(scene)
    racine = scene.hermes / "profiles"
    for profil, conf in (
        ("profil_a", config_complete(reg, "profil_a")),
        ("profil_b", {"agent": {"stall_guards": True}}),
    ):
        (racine / profil).mkdir(parents=True)
        (racine / profil / "config.yaml").write_text(
            yaml.safe_dump(conf), encoding="utf-8"
        )
    rendu = enl.verifier_profils(reg)
    assert set(rendu) == set(EXECUTANTS)
    assert rendu["profil_a"] == []
    assert rendu["profil_b"] and all(
        "tool_loop_guardrails." in e for e in rendu["profil_b"]
    )
    assert len(rendu["profil_c"]) == 1

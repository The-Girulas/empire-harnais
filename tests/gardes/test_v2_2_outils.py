"""V2-2, les outils : V22-7 (`skill_manage` refusé aux généraux, D-2 et N12) et V22-8 (le
statut hors de l'énumération, PI-10 et C10).

Spécification : [source privée].
"""

from __future__ import annotations

import pytest

from .montage_v2_2 import CTRL, GENERAL, ORCH, banc, permis, refuse

ARGS_SKILL = {
    "action": "patch",
    "name": "une-skill",
    "old_string": "a",
    "new_string": "b",
}

# ------------------------------------------------------------------ V22-7, skill_manage


@pytest.mark.parametrize(
    "profil", [GENERAL, "orch-essai", "ctrl-essai", "inconnu", None, ""]
)
def test_v22_7_skill_manage_refuse_aux_generaux(profil):
    b = banc(profil=profil)
    refuse(b.pre("skill_manage", ARGS_SKILL), "skill_manage")


@pytest.mark.parametrize("profil", [ORCH, CTRL])
def test_v22_7_skill_manage_permis_a_l_orchestrateur_et_au_controleur(profil):
    b = banc(profil=profil)
    permis(b.pre("skill_manage", ARGS_SKILL))


def test_v22_7_profil_qui_leve_vaut_refus():
    def profil():
        raise RuntimeError("profil illisible")

    b = banc(profil=profil)
    refuse(b.pre("skill_manage", ARGS_SKILL), "skill_manage")


@pytest.mark.parametrize("outil", ["skills_list", "skill_view"])
def test_v22_7_lire_les_skills_reste_permis(outil):
    b = banc(profil=GENERAL)
    permis(b.pre(outil, {"name": "une-skill"}))


def test_v22_7_permis_a_deux_valeurs():
    """Essai de `gardes.skill_manage.permis` : null, puis [general-x], puis []."""
    choisi = banc({"skill_manage": {"permis": [GENERAL]}}, profil=GENERAL)
    permis(choisi.pre("skill_manage", ARGS_SKILL))
    refuse(
        banc({"skill_manage": {"permis": [GENERAL]}}, profil=ORCH).pre(
            "skill_manage", ARGS_SKILL
        ),
        "skill_manage",
    )
    refuse(
        banc({"skill_manage": {"permis": []}}, profil=ORCH).pre(
            "skill_manage", ARGS_SKILL
        ),
        "skill_manage",
    )


def test_v22_7_les_noms_viennent_des_reglages():
    from .montage_v2_2 import reglages_base

    regl = reglages_base(profils={"orchestrateur": "chef", "controleur": "juge"})
    permis(banc(reglages=regl, profil="chef").pre("skill_manage", ARGS_SKILL))
    permis(banc(reglages=regl, profil="juge").pre("skill_manage", ARGS_SKILL))
    refuse(
        banc(reglages=regl, profil=ORCH).pre("skill_manage", ARGS_SKILL), "skill_manage"
    )


# ------------------------------------------------------------------ V22-8, le statut hors de l'énumération

REGLE = {
    "outil": "store",
    "quand": {"op": "set_status"},
    "champ": "status",
    "valeurs": ["a", "b"],
}


def _b(regles=(REGLE,)):
    return banc({"enumerations": [dict(r) for r in regles]})


def test_v22_8_statut_hors_enumeration_refuse():
    message = refuse(
        _b().pre("store", {"op": "set_status", "application_id": "x", "status": "c"}),
        "statut_hors_enumeration",
    )
    assert "status" in message and "a" in message and "b" in message


@pytest.mark.parametrize("valeur", ["a", "b"])
def test_v22_8_statut_de_l_enumeration_permis(valeur):
    permis(
        _b().pre("store", {"op": "set_status", "application_id": "x", "status": valeur})
    )


@pytest.mark.parametrize("valeur", [3, ["a"], {"v": "a"}, True, " a", "A"])
def test_v22_8_comparaison_exacte(valeur):
    refuse(
        _b().pre("store", {"op": "set_status", "status": valeur}),
        "statut_hors_enumeration",
    )


@pytest.mark.parametrize(
    "outil,args",
    [
        ("store", {"op": "get_status", "status": "c"}),
        ("store", {"op": "set_status"}),
        ("store", {"op": "set_status", "status": None}),
        ("autre", {"op": "set_status", "status": "c"}),
    ],
)
def test_v22_8_hors_de_la_regle_rien_n_est_juge(outil, args):
    permis(_b().pre(outil, args))


def test_v22_8_regle_sans_quand():
    regle = {"outil": "noter", "champ": "etat", "valeurs": ["ouvert", "clos"]}
    b = _b([regle])
    refuse(b.pre("noter", {"etat": "perdu"}), "statut_hors_enumeration")
    permis(b.pre("noter", {"etat": "clos"}))


def test_v22_8_quand_a_plusieurs_cles():
    regle = {
        "outil": "store",
        "quand": {"op": "set_status", "lot": "x"},
        "champ": "status",
        "valeurs": ["a"],
    }
    b = _b([regle])
    permis(b.pre("store", {"op": "set_status", "status": "c"}))
    refuse(
        b.pre("store", {"op": "set_status", "lot": "x", "status": "c"}),
        "statut_hors_enumeration",
    )


def test_v22_8_enumerations_a_deux_valeurs():
    """Essai de `gardes.enumerations` : [], puis une règle. Aucune énumération dans le code."""
    permis(banc().pre("store", {"op": "set_status", "status": "c"}))
    refuse(
        _b().pre("store", {"op": "set_status", "status": "c"}),
        "statut_hors_enumeration",
    )

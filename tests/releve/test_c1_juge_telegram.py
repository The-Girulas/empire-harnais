"""C1-2 (le juge du goal mode, R15) et C1-3 (une routine qui livre sur une plateforme coupée), sur
des sources factices et la doublure des trois bots.

Spécification : [source privée]. Le plan est ce que rend
`preparer` à blanc ; « rien d'écrit » : `preparer` pour de bon refuse et ne crée aucun dossier de
relève. Les tests nommés `garde` passent déjà avant le paquet : ils bornent le refus, pour qu'il ne
s'étende pas à ce que la spécification admet.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais.releve.procedure import preparer

from .donnees_c1 import fabrique as f

JUGE = "auxiliary.goal_judge"


@pytest.fixture
def racine(hermes: Path):
    f.poser_doublure(hermes)
    yield hermes
    f.remettre_droits(hermes)


@pytest.fixture
def monde(tmp_path, ecrire_config, racine):
    def _monde(modeles: dict | None):
        return f.reglages(ecrire_config, racine, modeles=modeles)

    return _monde


def _texte(r) -> str:
    return "\n".join(r.lignes)


def _refuse_sans_rien_ecrire(r, tmp_path, bot, *mots):
    assert r.code == 1, r.lignes
    for mot in mots:
        assert mot in _texte(r), (mot, r.lignes)
    assert not (tmp_path / "releves" / bot).exists()


# ------------------------------------------------------------------ C1-2 : le juge


@pytest.mark.parametrize(
    "bot,controleur",
    [
        ("poste", f.CONTROLEUR),
        ("chasseur", f.CONTROLEUR),
        ("juriste", f.CONTROLEUR),
        (
            "chasseur",
            "z-ai/glm-5.3",
        ),  # ni la famille des exécutants, ni celle du Chasseur
    ],
)
def test_c1_2_le_juge_est_pose_au_modele_resolu(bot, controleur, tmp_path, monde):
    """C1-2 : juge_goal: controleur vaut modeles.controleur ; le plan pose le modèle et un
    fournisseur non vide autre que auto."""
    reglages = monde({**f.MODELES, "controleur": controleur})
    r = preparer(bot, f.source_factice(tmp_path, bot), reglages)
    assert r.code == 0, r.lignes
    plan = f.reglages_du_plan(r.lignes)
    assert plan.get(f"{JUGE}.model") == controleur
    fournisseur = plan.get(f"{JUGE}.provider")
    assert fournisseur and fournisseur != "auto", fournisseur


def test_c1_2_un_juge_donne_par_son_identifiant(tmp_path, monde):
    """C1-2 : une valeur de juge_goal autre que controleur est l'identifiant du modèle."""
    reglages = monde({**f.MODELES, "juge_goal": "google/gemini-3-flash-preview"})
    r = preparer("juriste", f.source_factice(tmp_path, "juriste"), reglages)
    assert r.code == 0, r.lignes
    assert (
        f.reglages_du_plan(r.lignes).get(f"{JUGE}.model")
        == "google/gemini-3-flash-preview"
    )


@pytest.mark.parametrize(
    "bot,controleur",
    [
        ("poste", "xiaomi/mimo-v2.6-flash"),  # la famille des exécutants
        ("chasseur", "xiaomi/mimo-v2.6-flash"),
        ("juriste", "xiaomi/mimo-v2.6-flash"),
        ("poste", "z-ai/glm-5.3"),  # la famille du modèle de la Poste
    ],
)
def test_c1_2_a_un_juge_d_une_famille_executante_est_refuse(
    bot, controleur, tmp_path, monde
):
    """C1-2 (a) : un juge de la famille d'un exécutant, ou de celle du modèle du profil relevé,
    est refusé, code 1, auxiliary.goal_judge nommé, rien d'écrit."""
    reglages = monde({**f.MODELES, "controleur": controleur})
    r = preparer(bot, f.source_factice(tmp_path, bot), reglages, executer=True)
    _refuse_sans_rien_ecrire(r, tmp_path, bot, JUGE)


def test_c1_2_b_un_juge_qui_ne_se_resout_pas_est_refuse(tmp_path, monde):
    """C1-2 (b) : juge_goal: controleur sans modeles.controleur, pour un profil autre que
    l'orchestrateur : refusé, rien d'écrit."""
    reglages = monde({"executants": f.EXECUTANTS, "juge_goal": "controleur"})
    r = preparer("poste", f.source_factice(tmp_path, "poste"), reglages, executer=True)
    _refuse_sans_rien_ecrire(r, tmp_path, "poste", JUGE)


@pytest.mark.parametrize(
    "valeur,code",
    [("google/gemini-3-flash-preview", 1), (f.CONTROLEUR, 0)],
)
def test_c1_2_c_le_manifeste_ne_contredit_pas_le_juge(valeur, code, tmp_path, monde):
    """C1-2 (c) : un manifeste qui pose auxiliary.goal_judge.model à une autre valeur que le juge
    est refusé ; à la même valeur, il passe, et le fournisseur est posé."""
    reglages = monde(f.MODELES)
    source = f.source_factice(
        tmp_path, "chasseur", reglages_={"agent.max_turns": 60, f"{JUGE}.model": valeur}
    )
    r = preparer("chasseur", source, reglages, executer=True)
    if code == 1:
        _refuse_sans_rien_ecrire(r, tmp_path, "chasseur", f"{JUGE}.model")
        return
    assert r.code == 0, r.lignes
    plan = f.reglages_du_plan(r.lignes)
    assert plan.get(f"{JUGE}.model") == f.CONTROLEUR
    assert plan.get(f"{JUGE}.provider") not in (None, "", "auto")


def test_c1_2_garde_sans_juge_goal_rien_n_est_pose(tmp_path, monde):
    """C1-2, garde : sans modeles.juge_goal, la relève d'avant ne change pas : aucun juge."""
    r = preparer("poste", f.source_factice(tmp_path, "poste"), monde(None))
    assert r.code == 0, r.lignes
    assert not [c for c in f.reglages_du_plan(r.lignes) if c.startswith(JUGE)]


# ------------------------------------------------------------------ C1-3 : la plateforme coupée


COUPE = {"agent.max_turns": 60, "platforms.telegram.enabled": False}


def test_c1_3_une_routine_gardee_qui_livre_sur_telegram_coupe_est_refusee(
    tmp_path, monde
):
    """C1-3 : le manifeste du Juriste coupe Telegram et garde sa routine livrée sur Telegram :
    refusé, code 1, la routine et la plateforme nommées, rien d'écrit."""
    source = f.source_factice(
        tmp_path,
        "juriste",
        reglages_=COUPE,
        routines=[{"id": "199b0e83a208", "decision": "garder"}],
    )
    r = preparer("juriste", source, monde(None), executer=True)
    _refuse_sans_rien_ecrire(r, tmp_path, "juriste", "199b0e83a208", "telegram")


def test_c1_3_un_echec_livre_sur_telegram_coupe_est_refuse(tmp_path, monde, racine):
    """C1-3 : la routine modifiée vers local, mais dont failure_deliver vise encore Telegram :
    refusée de même."""
    chemin = racine / "profiles" / "juriste" / "cron" / "jobs.json"
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    donnees["jobs"][0]["failure_deliver"] = f"telegram:{f.ADMIN_FACTICE}"
    chemin.write_text(
        json.dumps(donnees, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    source = f.source_factice(
        tmp_path, "juriste", reglages_=COUPE
    )  # modifier, deliver local
    r = preparer("juriste", source, monde(None), executer=True)
    _refuse_sans_rien_ecrire(r, tmp_path, "juriste", "199b0e83a208", "telegram")


@pytest.mark.parametrize(
    "reglages_,routine",
    [
        (COUPE, {"id": "199b0e83a208", "decision": "modifier",
                 "changements": {"deliver": "local"}}),
        (COUPE, {"id": "199b0e83a208", "decision": "pause"}),
        ({"agent.max_turns": 60}, {"id": "199b0e83a208", "decision": "garder"}),
    ],
    ids=["modifiee-vers-local", "mise-en-pause", "telegram-non-coupe"],
)  # fmt: skip
def test_c1_3_garde_une_routine_qui_ne_livre_plus_sur_la_plateforme_coupee_passe(
    reglages_, routine, tmp_path, monde
):
    """C1-3, garde : le refus ne vise que la routine gardée ou modifiée qui livre encore sur une
    plateforme que le manifeste coupe."""
    source = f.source_factice(
        tmp_path, "juriste", reglages_=reglages_, routines=[routine]
    )
    r = preparer("juriste", source, monde(None))
    assert r.code == 0, r.lignes

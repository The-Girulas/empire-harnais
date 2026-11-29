"""Les choix du soldat de C1 (J3) au-delà des tests de l'auteur, fonction par fonction.

Spécification : [source privée]. Ces essais bornent ce
que le code ajoute à la lettre des critères : une livraison à plusieurs jetons (cron.md:583-604 de
Hermes v0.22.5), un ajout qui livre sur une plateforme coupée, un fournisseur de juge vide ou à
`auto`, le juge de l'orchestrateur qui ne se résout pas, un skill cité par son chemin.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.releve import juge_goal, livraisons
from empire_harnais.releve.manifeste import Decision, Manifeste
from empire_harnais.releve.preparation import noms_actifs

MODELES = {
    "executants": "xiaomi/mimo-v2.6-pro",
    "controleur": "meta/muse-ember",
    "juge_goal": "controleur",
}
AU_RELEVE = {"model.provider": "openrouter", "model.default": "z-ai/glm-5.3-flash"}


def _manifeste(reglages: dict, routines: list[dict]) -> Manifeste:
    return Manifeste(
        profil="juriste", conditions={}, fichiers=(), reglages=reglages, description=None,
        routines=tuple(Decision.depuis(r, supprimer=True) for r in routines), retraits=(),
        rebranchements=(), source=Path("."), empreinte_source="",
    )  # fmt: skip


# ------------------------------------------------------------------ les livraisons


@pytest.mark.parametrize(
    "valeur,attendu",
    [
        ("telegram:100", {"telegram"}),
        ("local", {"local"}),
        ("discord, telegram:-100123:17585", {"discord", "telegram"}),
        (None, set()),
        ("", set()),
    ],
)
def test_une_livraison_nomme_chaque_plateforme_de_ses_jetons(valeur, attendu):
    assert livraisons.plateformes(valeur) == attendu


def test_une_plateforme_coupee_par_une_table_compte_aussi():
    assert livraisons.coupees({"platforms.telegram": {"enabled": False}}) == {
        "telegram"
    }
    assert livraisons.coupees({"platforms.telegram.enabled": "false"}) == {"telegram"}
    assert livraisons.coupees({"platforms.telegram.enabled": True}) == set()


def test_une_livraison_a_plusieurs_jetons_vers_la_plateforme_coupee_est_refusee():
    m = _manifeste(
        {"platforms.telegram.enabled": False},
        [{"id": "199b0e83a208", "decision": "garder"}],
    )
    jobs = [{"id": "199b0e83a208", "deliver": "local,telegram:100"}]
    lignes = livraisons.refus(m, jobs)
    assert len(lignes) == 1 and "199b0e83a208" in lignes[0] and "telegram" in lignes[0]


def test_un_ajout_qui_livre_sur_la_plateforme_coupee_est_refuse():
    ajout = {"decision": "ajouter", "nom": "neuve", "schedule": "every 2h",
             "prompt": "x", "deliver": "telegram"}  # fmt: skip
    m = _manifeste({"platforms.telegram.enabled": False}, [ajout])
    lignes = livraisons.refus(m, [])
    assert len(lignes) == 1 and "neuve" in lignes[0] and "telegram" in lignes[0]


# ------------------------------------------------------------------ le juge


def test_le_fournisseur_du_juge_vient_du_profil():
    j = juge_goal.juger({"modeles": MODELES}, "poste", AU_RELEVE, {})
    assert j.refus == ()
    assert j.poses == {
        "auxiliary.goal_judge.model": "meta/muse-ember",
        "auxiliary.goal_judge.provider": "openrouter",
    }


@pytest.mark.parametrize(
    "au_releve,manifeste",
    [
        ({"model.default": "z-ai/glm-5.3-flash"}, {}),
        ({**AU_RELEVE, "model.provider": "auto"}, {}),
        (AU_RELEVE, {"auxiliary.goal_judge.provider": "auto"}),
        (AU_RELEVE, {"auxiliary.goal_judge.provider": ""}),
    ],
    ids=["absent", "auto-au-profil", "auto-au-manifeste", "vide-au-manifeste"],
)
def test_un_fournisseur_absent_vide_ou_auto_est_refuse(au_releve, manifeste):
    j = juge_goal.juger({"modeles": MODELES}, "poste", au_releve, manifeste)
    assert j.poses == {}
    assert [r for r in j.refus if "auxiliary.goal_judge.provider" in r]


def test_le_modele_que_le_manifeste_donne_au_profil_compte_aussi():
    """Le manifeste qui passe la Poste sur la famille du juge : refusé."""
    manifeste = {"model.default": "meta/autre-modele"}
    j = juge_goal.juger({"modeles": MODELES}, "poste", AU_RELEVE, manifeste)
    assert j.poses == {} and j.refus


def test_sur_l_orchestrateur_un_juge_qui_ne_se_resout_pas_ne_pose_rien():
    modeles = {"executants": "xiaomi/mimo-v2.6-pro", "juge_goal": "controleur"}
    j = juge_goal.juger({"modeles": modeles}, "default", AU_RELEVE, {})
    assert j.poses == {} and j.refus == ()


def test_un_juge_sans_famille_est_refuse():
    modeles = {**MODELES, "juge_goal": "muse-ember"}
    j = juge_goal.juger({"modeles": modeles}, "juriste", AU_RELEVE, {})
    assert j.poses == {} and j.refus


# ------------------------------------------------------------------ les skills


def test_un_skill_actif_se_cite_par_son_nom_ou_par_son_chemin():
    noms = noms_actifs(
        ["skills/freelance/freelance-pipeline/SKILL.md", "skills/x/SKILL.md"]
    )
    assert noms == {"freelance-pipeline", "freelance/freelance-pipeline", "x"}

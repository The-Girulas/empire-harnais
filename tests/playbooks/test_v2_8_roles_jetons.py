"""V2-8 : les rôles `@orchestrateur` et `@controleur` et les jetons `{{appel}}` et `{{nom}}` dans
un playbook (V28-13).

Spécification : [source privée] du dépôt de la
campagne. Le playbook de base est celui du conftest du module (`base`) ; les noms de profils et
les titres d'appel sont fictifs.
"""

from __future__ import annotations

import importlib

import pytest

from empire_harnais import config
from empire_harnais.playbooks.instancier import Refus, planifier
from empire_harnais.playbooks.valider import valider

from .conftest import modifie


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    """Aucun empire.yaml du poste ni du dépôt ne pèse sur un test."""
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))


def roles():
    return importlib.import_module("empire_harnais.playbooks.roles")


def reglages(dessus: dict | None = None) -> dict:
    base = config.fusionner(
        config.charger(), {"profils": {"orchestrateur": "chef", "controleur": "juge"}}
    )
    return config.fusionner(base, dessus or {})


def avec_roles(base: dict) -> dict:
    pb = modifie(base, "revue", assignee="@controleur")
    pb = modifie(pb, "cadrage", assignee="@orchestrateur")
    return pb


def plan(
    pb: dict, r: dict, profils=frozenset({"general", "controleur", "chef", "juge"})
):
    return planifier(
        pb, instance="essai-1", board="essais", profils=profils,
        parametres={"periode": "mars"}, reglages=r,
    )  # fmt: skip


def argv_de(p) -> dict[str, list[str]]:
    return {c.carte: list(c.argv) for c in p.commandes}


# ---------------------------------------------------------------- les rôles


def test_v28_13_resoudre_a_deux_valeurs():
    m = roles()
    assert m.resoudre("@orchestrateur", reglages()) == "chef"
    assert m.resoudre("@controleur", reglages()) == "juge"
    autre = reglages({"profils": {"orchestrateur": "default", "controleur": "arbitre"}})
    assert m.resoudre("@orchestrateur", autre) == "default"
    assert m.resoudre("@controleur", autre) == "arbitre"
    assert m.resoudre("juriste", autre) == "juriste"


def test_v28_13_un_role_inconnu():
    m = roles()
    sans_controleur = config.charger()  # le socle n'a pas profils.controleur
    with pytest.raises(m.RoleInconnu) as e:
        m.resoudre("@controleur", sans_controleur)
    assert "profils.controleur" in str(e.value)
    with pytest.raises(m.RoleInconnu) as e:
        m.resoudre("@intendant", reglages())
    assert "profils.intendant" in str(e.value)
    assert issubclass(m.RoleInconnu, ValueError)


def test_v28_13_valider_resout_les_roles(base):
    pb = avec_roles(base)
    assert valider(pb, {"general", "chef", "juge"}, reglages()) == []
    autre = reglages({"profils": {"orchestrateur": "patron", "controleur": "arbitre"}})
    assert valider(pb, {"general", "patron", "arbitre"}, autre) == []
    manques = valider(pb, {"general", "chef", "juge"}, autre)
    assert any("arbitre" in m for m in manques), (
        "le rôle résolu doit être un profil existant"
    )


def test_v28_13_valider_nomme_la_cle_d_un_role_inconnu(base):
    pb = modifie(base, "revue", assignee="@controleur")
    manques = valider(pb, {"general", "default", "controleur"}, config.charger())
    assert any("profils.controleur" in m for m in manques)


def test_v28_13_le_pilote_et_les_generaux_se_resolvent(base):
    pb = dict(
        avec_roles(base),
        pilote="@orchestrateur",
        generaux=["@orchestrateur", "general"],
    )
    assert valider(pb, {"general", "chef", "juge"}, reglages()) == []


# ---------------------------------------------------------------- les jetons à la validation


def test_v28_13_appel_et_nom_ne_sont_pas_des_parametres(base):
    pb = modifie(
        base, "remise", titre="Remettre à {{appel}} le dossier {periode}",
        criteres=["Le go de {{appel}} est recopié.", "Le nom {{nom}} figure en tête."],
    )  # fmt: skip
    assert valider(pb, {"general", "controleur"}, reglages()) == []


def test_v28_13_un_jeton_inconnu_est_refuse(base):
    pb = modifie(base, "remise", criteres=["Demander à {{intendant}}."])
    manques = valider(pb, {"general", "controleur"}, reglages())
    assert "jeton inconnu : {{intendant}}" in "\n".join(manques)


# ---------------------------------------------------------------- l'instanciation


def test_v28_13_planifier_rend_l_assignee_resolu(base):
    pb = avec_roles(base)
    for orch, ctrl in (("chef", "juge"), ("patron", "arbitre")):
        r = reglages({"profils": {"orchestrateur": orch, "controleur": ctrl}})
        a = argv_de(plan(pb, r, frozenset({"general", orch, ctrl})))
        assert a["revue"][a["revue"].index("--assignee") + 1] == ctrl
        assert a["cadrage"][a["cadrage"].index("--assignee") + 1] == orch


def test_v28_13_planifier_rend_l_appel_de_l_assignee(base):
    pb = modifie(
        base, "remise", titre="Remettre à {{appel}} le dossier {periode}",
        criteres=["Le go de {{appel}} est recopié mot pour mot."],
    )  # fmt: skip
    patronne = reglages({"principal": {"titre": "la Patronne", "nom": "Ada Martin"}})
    a = argv_de(plan(pb, patronne))
    joint = " ".join(a["remise"])
    assert "la Patronne" in joint and "mars" in joint and "{{" not in joint
    grace = config.fusionner(
        patronne, {"generaux": {"general": {"appel": "Votre Grâce"}}}
    )
    joint = " ".join(argv_de(plan(pb, grace))["remise"])
    assert "Votre Grâce" in joint and "Patronne" not in joint
    assert all("{{" not in x for c in plan(pb, grace).commandes for x in c.argv)


def test_v28_13_un_appel_absent_est_un_refus(base):
    pb = modifie(base, "remise", criteres=["Le go de {{appel}} est recopié."])
    with pytest.raises(Refus) as e:
        plan(pb, reglages())
    assert any("principal.titre" in m for m in e.value.manques)


def test_v28_13_un_playbook_sans_jeton_ne_change_pas(base):
    """Garde de non-régression : sans rôle ni jeton, le plan reste celui d'aujourd'hui."""
    r = reglages()
    p = plan(base, r, frozenset({"general", "controleur"}))
    assert [c.carte for c in p.commandes] == ["cadrage", "faire", "revue", "remise"]

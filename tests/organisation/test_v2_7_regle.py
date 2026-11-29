"""Paquet V2-7, V27-4 à V27-6 : la règle de la Maréchale (EX-147). L'événement `coordination`
d'une carte que l'orchestrateur a traitée lui-même, le compte par domaine au seuil de
`organisation.marechale_seuil`, la carte de recrutement ou de playbook à ouvrir.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Le module s'importe dans les
tests : tant qu'il manque, chaque test échoue seul.
"""

from __future__ import annotations

import importlib
import json

import pytest

ORCH = "chef-essai"


@pytest.fixture(autouse=True)
def _isole(monkeypatch, tmp_path):
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def org():
    return importlib.import_module("empire_harnais.organisation")


def reglages(tmp_path=None, orchestrateur=ORCH, seuil=2):
    r = {
        "profils": {"orchestrateur": orchestrateur},
        "organisation": {"marechale_seuil": seuil},
        "chemins": {"personnel": "/nulle/part/Prive"},
    }
    if tmp_path is not None:
        r["chemins"]["flux"] = str(tmp_path / "flux")
    return r


def ev(carte, domaine="impots", statut="main", profil=ORCH, type_="coordination"):
    return {
        "type": type_,
        "source": "marechale",
        "profil": profil,
        "carte": carte,
        "etape": domaine,
        "statut": statut,
    }


# ---------------------------------------------------------------- V27-4 : l'événement


def test_v27_4_l_evenement_d_une_carte_traitee_a_la_main():
    e = org().evenement_coordination(
        "[domaine:impots] Préparer", "t_1", ORCH, reglages()
    )
    assert e == ev("t_1")


def test_v27_4_avec_ses_outils():
    corps = "[domaine:impots]\nIl a fallu [outils] le tableur."
    e = org().evenement_coordination(corps, "t_1", ORCH, reglages())
    assert e == ev("t_1", statut="outils")


def test_v27_4_l_evenement_passe_le_flux():
    from empire_harnais import flux

    e = org().evenement_coordination(
        "[domaine:impots] [outils]", "t_1", ORCH, reglages()
    )
    assert flux.valider(e, reglages()) == []


def test_v27_4_n01_un_autre_profil_ne_donne_rien():
    r = reglages()
    assert org().evenement_coordination("[domaine:impots]", "t_1", "default", r) is None
    r = reglages(orchestrateur="default")
    assert org().evenement_coordination("[domaine:impots]", "t_1", "default", r) == ev(
        "t_1", profil="default"
    )


def test_v27_4_sans_marqueur_rien():
    assert org().evenement_coordination("Préparer", "t_1", ORCH, reglages()) is None


def test_v27_4_le_marqueur_compte_dans_les_2000_premiers_caracteres():
    marqueur = "[domaine:impots]"
    dedans = "x" * (2000 - len(marqueur)) + marqueur
    dehors = "x" * 2000 + marqueur
    assert org().evenement_coordination(dedans, "t_1", ORCH, reglages()) == ev("t_1")
    assert org().evenement_coordination(dehors, "t_1", ORCH, reglages()) is None


def test_v27_4_outils_au_dela_de_2000_ne_compte_pas():
    corps = "[domaine:impots]" + "x" * 2000 + "[outils]"
    e = org().evenement_coordination(corps, "t_1", ORCH, reglages())
    assert e == ev("t_1", statut="main")


@pytest.mark.parametrize("marqueur", ["[domaine:Impôts]", "[domaine:-x]", "[domaine:]"])
def test_v27_4_un_domaine_mal_forme_ne_compte_pas(marqueur):
    assert org().evenement_coordination(marqueur, "t_1", ORCH, reglages()) is None


# ---------------------------------------------------------------- V27-5 : le compte


def test_v27_5_lire_coordinations_dans_le_flux(tmp_path):
    dossier = tmp_path / "flux"
    dossier.mkdir()
    lignes_a = [
        json.dumps(ev("t1")),
        json.dumps({"type": "outil", "source": "plugin", "profil": ORCH}),
        "pas du json",
        "",
    ]
    (dossier / "2026-11-17.jsonl").write_text(
        "\n".join(lignes_a) + "\n", encoding="utf-8"
    )
    (dossier / "2026-11-18.jsonl").write_text(
        json.dumps(ev("t2")) + "\n", encoding="utf-8"
    )
    (dossier / "notes.txt").write_text(json.dumps(ev("t9")) + "\n", encoding="utf-8")
    assert org().lire_coordinations(reglages(tmp_path)) == [ev("t1"), ev("t2")]


def test_v27_5_sans_dossier_de_flux_rien(tmp_path):
    assert org().lire_coordinations(reglages(tmp_path)) == []


def test_v27_5_deux_cartes_a_la_main_donnent_un_playbook():
    props = org().propositions([ev("t1"), ev("t2")], reglages())
    assert len(props) == 1
    p = props[0]
    assert (p["domaine"], p["compte"], p["sorte"], p["cle"]) == (
        "impots",
        2,
        "playbook",
        "marechale-playbook-impots",
    )
    assert "impots" in p["titre"] and "2" in p["titre"]


def test_v27_5_le_domaine_revenu_avec_ses_outils_donne_un_general():
    props = org().propositions([ev("t1"), ev("t2", statut="outils")], reglages())
    assert [(p["sorte"], p["cle"]) for p in props] == [
        ("general", "marechale-general-impots")
    ]


def test_v27_5_essai_marechale_seuil_deux_et_trois():
    """R39, `organisation.marechale_seuil` : deux cartes, une proposition sous 2, aucune sous 3."""
    evs = [ev("t1"), ev("t2")]
    assert len(org().propositions(evs, reglages(seuil=2))) == 1
    assert org().propositions(evs, reglages(seuil=3)) == []


def test_v27_5_la_meme_carte_compte_une_fois():
    assert org().propositions([ev("t1"), ev("t1")], reglages()) == []


def test_v27_5_n01_seul_l_orchestrateur_compte():
    evs = [ev("t1", profil="default"), ev("t2", profil="default")]
    assert org().propositions(evs, reglages()) == []
    assert len(org().propositions(evs, reglages(orchestrateur="default"))) == 1


def test_v27_5_un_autre_type_ne_compte_pas():
    evs = [ev("t1", type_="outil"), ev("t2", type_="outil")]
    assert org().propositions(evs, reglages()) == []


def test_v27_5_triees_par_domaine():
    evs = [
        ev("t1", "voyage"),
        ev("t2", "voyage"),
        ev("t3", "banque"),
        ev("t4", "banque"),
    ]
    assert [p["domaine"] for p in org().propositions(evs, reglages())] == [
        "banque",
        "voyage",
    ]


def test_v27_5_sans_cle_le_seuil_vaut_deux():
    r = reglages()
    del r["organisation"]
    assert org().DEFAUTS["marechale_seuil"] == 2
    assert len(org().propositions([ev("t1"), ev("t2")], r)) == 1


@pytest.mark.parametrize("valeur", ["deux", 0, False])
def test_v27_5_seuil_mal_forme_leve_refus(valeur):
    with pytest.raises(org().Refus) as e:
        org().propositions([ev("t1")], reglages(seuil=valeur))
    assert "organisation.marechale_seuil" in str(e.value)


# ---------------------------------------------------------------- V27-6 : la carte


def test_v27_6_l_argv_de_la_carte_a_ouvrir():
    r = reglages()
    r["commandes"] = {"hermes": ["/opt/hermes-essai", "--x"]}
    r["boards"] = {"production": ["prod-essai", "autre"]}
    p = org().propositions([ev("t1"), ev("t2")], r)[0]
    assert org().commande_carte(p, r) == [
        "/opt/hermes-essai",
        "--x",
        "kanban",
        "--board",
        "prod-essai",
        "create",
        p["titre"],
        "--assignee",
        ORCH,
        "--idempotency-key",
        "marechale-playbook-impots",
    ]


def test_v27_6_sans_cle_la_commande_et_le_board_du_socle():
    from empire_harnais import config

    r = reglages()
    p = org().propositions([ev("t1"), ev("t2")], r)[0]
    argv = org().commande_carte(p, r)
    hermes = config.du_socle("commandes.hermes")
    assert argv[: len(hermes)] == hermes
    assert argv[len(hermes) : len(hermes) + 3] == [
        "kanban",
        "--board",
        config.du_socle("boards.production")[0],
    ]

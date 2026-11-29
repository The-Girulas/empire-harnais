"""V2-6 : la pile d'arrêt, deux règles d'arrêt qui se bloquent (EX-452).

Critère V26-12 de [source privée]. Fait F3 :
`BLOCK_RECURRENCE_LIMIT = 2` (/home/exemple/.hermes/hermes-agent/hermes_cli/kanban_db.py:114).
"""

from __future__ import annotations

import pytest

from .test_v2_6_montage import (
    Doublure,
    actes_de,
    avec,
    charger,
    compactions,
    interdit,
    lus_de,
    refus_porte,
)


@pytest.fixture
def arr():
    return charger("empire_harnais.routines.arrets")


def memoire(**sections):
    return {k: v for k, v in sections.items()}


# ---------------------------------------------------------------- tenue_par


def test_v26_12_rien_ne_tient_une_carte_sans_memoire(arr):
    assert arr.tenue_par("default", "t_a", {}) is None
    assert arr.tenue_par("default", "t_a", {"enlisement": {}, "contexte": {}}) is None


@pytest.mark.parametrize(
    "sections,attendu",
    [
        ({"remontees": {"default:t_a": "N2"}}, "alerte_general"),
        ({"remontees": {"default:t_a": "N1"}}, "alerte_general"),
        ({"enlisement": {"faits": ["enlisement-arret:default:t_a"]}}, "enlisement_arret"),
        ({"enlisement": {"faits": ["enlisement-releve:default:t_a"]}}, "enlisement_releve"),
        (
            {"enlisement": {"faits": ["enlisement-reconception:default:t_a"]}},
            "enlisement_reconception",
        ),
        ({"contexte": {"faits": ["contexte-releve:default:t_a"]}}, "contexte_releve"),
        ({"relance": {"faites": {"default:t_a": {"refus": 1, "alerte": False}}}}, "relance"),
    ],
)  # fmt: skip
def test_v26_12_chaque_regle_tient_sa_carte(arr, sections, attendu):
    assert arr.tenue_par("default", "t_a", sections) == attendu


def test_v26_12_une_autre_carte_ou_un_autre_board_n_est_pas_tenu(arr):
    m = {"enlisement": {"faits": ["enlisement-arret:default:t_a"]}}
    assert arr.tenue_par("default", "t_b", m) is None
    assert arr.tenue_par("autre", "t_a", m) is None


def test_v26_12_la_reconception_tient_par_le_lieu(arr):
    m = {
        "enlisement": {
            "faits": ["enlisement-reconception:default:t_lieu"],
            "releves": {"default:t_neuve": "t_lieu"},
        }
    }
    assert arr.tenue_par("default", "t_neuve", m) == "enlisement_reconception"
    assert arr.tenue_par("default", "t_lieu", m) == "enlisement_reconception"


def test_v26_12_le_premier_de_la_pile_l_emporte(arr):
    m = {
        "remontees": {"default:t_a": "N2"},
        "enlisement": {"faits": ["enlisement-arret:default:t_a"]},
        "relance": {"faites": {"default:t_a": {"refus": 1, "alerte": False}}},
    }
    assert arr.tenue_par("default", "t_a", m) == "alerte_general"
    del m["remontees"]
    assert arr.tenue_par("default", "t_a", m) == "enlisement_arret"


# ---------------------------------------------------------------- la pile appliquée


@pytest.mark.parametrize(
    "sections",
    [
        {"remontees": {"default:t_a": "N2"}},
        {"enlisement": {"faits": ["enlisement-arret:default:t_a"]}},
        {"enlisement": {"faits": ["enlisement-releve:default:t_a"]}},
        {"enlisement": {"faits": ["enlisement-reconception:default:t_a"]}},
    ],
)
def test_v26_12_la_releve_de_contexte_cede_aux_regles_d_avant(scene, sections):
    ctx = charger("empire_harnais.routines.contexte")
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 3)
    p = ctx.agir(
        scene.reglages,
        lus_de(scene.reglages),
        {},
        memoire_suivi=sections,
        executer=interdit,
    )
    assert actes_de(p) == []


def test_v26_12_la_releve_de_contexte_passe_devant_la_relance(scene):
    ctx = charger("empire_harnais.routines.contexte")
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    sections = {"relance": {"faites": {"default:t_a": {"refus": 1, "alerte": False}}}}
    p = ctx.agir(
        scene.reglages,
        lus_de(scene.reglages),
        {},
        memoire_suivi=sections,
        executer=Doublure(),
    )
    assert [a.sorte for a in actes_de(p)] == ["releve_contexte"]


@pytest.mark.parametrize(
    "sections",
    [
        {"remontees": {"default:t_a": "N2"}},
        {"enlisement": {"faits": ["enlisement-arret:default:t_a"]}},
        {"enlisement": {"faits": ["enlisement-releve:default:t_a"]}},
        {"enlisement": {"faits": ["enlisement-reconception:default:t_a"]}},
        {"contexte": {"faits": ["contexte-releve:default:t_a"]}},
    ],
)
def test_v26_12_la_relance_ne_debloque_jamais_une_carte_tenue(scene, sections):
    rel = charger("empire_harnais.routines.relance")
    t = scene.tableau()
    t.carte("t_a", statut="blocked")
    refus_porte(scene, "t_a", "P6")
    p = rel.agir(
        scene.reglages,
        lus_de(scene.reglages),
        {},
        memoire_suivi=sections,
        executer=interdit,
    )
    assert actes_de(p) == []


# ---------------------------------------------------------------- les conflits des réglages


def test_v26_12_les_reglages_de_l_exemple_ont_le_conflit_de_hermes(arr, scene):
    """F3 : `enlisement.repetitions: 3` face à la boucle de blocage de Hermes, 2."""
    lignes = arr.conflits(scene.reglages)
    assert len(lignes) == 1
    assert "enlisement.repetitions" in lignes[0]
    assert "hermes.constats.boucle_blocage" in lignes[0]


def test_v26_12_la_boucle_de_blocage_a_deux_valeurs(arr, scene):
    trois = avec(scene, {"hermes": {"constats": {"boucle_blocage": 3}}})
    assert arr.conflits(trois) == []
    deux = avec(scene, {"enlisement": {"repetitions": 2}})
    assert arr.conflits(deux) == []


def sans_hermes(scene, dessus):
    return avec(scene, {"enlisement": {"repetitions": 2}, **dessus})


def test_v26_12_une_releve_qui_ne_part_jamais(arr, scene):
    reg = sans_hermes(
        scene,
        {"enlisement": {"repetitions": 2, "echecs_avant_releve": 3}},
    )
    (ligne,) = arr.conflits(reg)
    assert "enlisement.echecs_avant_releve" in ligne
    assert "enlisement.corrections_avant_reconception" in ligne
    ok = sans_hermes(
        scene, {"enlisement": {"repetitions": 2, "echecs_avant_releve": 2}}
    )
    assert arr.conflits(ok) == []


def test_v26_12_des_refus_de_suite_au_dela_du_total(arr, scene):
    reg = sans_hermes(
        scene,
        {"enlisement": {"repetitions": 2, "refus": {"consecutifs": 30, "total": 20}}},
    )
    (ligne,) = arr.conflits(reg)
    assert "enlisement.refus.consecutifs" in ligne and "enlisement.refus.total" in ligne
    ok = sans_hermes(
        scene,
        {"enlisement": {"repetitions": 2, "refus": {"consecutifs": 3, "total": 20}}},
    )
    assert arr.conflits(ok) == []


def test_v26_12_sans_compaction_pas_de_releve_de_contexte(arr, scene):
    reg = sans_hermes(scene, {"hermes": {"compression": {"enabled": False}}})
    (ligne,) = arr.conflits(reg)
    assert "hermes.compression.enabled" in ligne
    assert "long_cours.contexte.compactions_avant_releve" in ligne
    ok = sans_hermes(scene, {"hermes": {"compression": {"enabled": True}}})
    assert arr.conflits(ok) == []


ENLISEMENT_YAML = """enlisement:
  repetitions: {rep}
  echecs_avant_releve: 2
  corrections_avant_reconception: 3
  refus: {{consecutifs: 3, total: 20}}
  pilote: {{gestes: 3, corrections_ratees: 2}}
"""


def lancer_verifier(fichier):
    import argparse

    cli = charger("empire_harnais.routines.cli")
    assert hasattr(cli, "register_arrets"), "routines.cli.register_arrets absent"
    parseur = argparse.ArgumentParser(prog="empire")
    sous = parseur.add_subparsers(dest="commande", required=True)
    cli.register_arrets(sous)
    args = parseur.parse_args(["arrets", "verifier", "--config", str(fichier)])
    return int(args.func(args) or 0)


def test_v26_12_la_sous_commande_verifier(tmp_path, capsys):
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(ENLISEMENT_YAML.format(rep=3), encoding="utf-8")
    assert lancer_verifier(fichier) == 1
    sortie = capsys.readouterr().out
    assert "enlisement.repetitions" in sortie
    assert "hermes.constats.boucle_blocage" in sortie
    fichier.write_text(ENLISEMENT_YAML.format(rep=2), encoding="utf-8")
    assert lancer_verifier(fichier) == 0

"""instancier-playbook : le plan des commandes `hermes kanban create`, sans rien exécuter."""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.playbooks.instancier import Refus, planifier

from .conftest import PROFILS, modifie


def plan(pb, **options):
    reglages = {
        "instance": "i1",
        "board": "chantier",
        "parametres": {"periode": "T1"},
        "profils": PROFILS,
        "reglages": {},
    }
    reglages.update(options)
    return planifier(pb, **reglages)


def par_carte(p):
    return {c.carte: c for c in p.commandes}


# Le test de sortie : mêmes clés pour la même instance, d'autres pour une autre.
def test_deux_instanciations_donnent_exactement_les_memes_cles(base):
    premier, second = plan(base), plan(base)
    assert [c.cle for c in premier.commandes] == [c.cle for c in second.commandes]
    assert premier == second


def test_une_autre_instance_donne_d_autres_cles(base):
    a = {c.cle for c in plan(base, instance="i1").commandes}
    b = {c.cle for c in plan(base, instance="i2").commandes}
    assert len(a) == len(b) == 4
    assert a.isdisjoint(b)


def test_la_cle_est_faite_du_playbook_de_l_instance_et_de_la_carte(base):
    assert [c.cle for c in plan(base).commandes] == [
        "playbook:essai:i1:cadrage",
        "playbook:essai:i1:faire",
        "playbook:essai:i1:revue",
        "playbook:essai:i1:remise",
    ]


def test_un_patch_de_version_garde_les_cles(base):
    v2 = {**base, "version": 2}
    assert [c.cle for c in plan(base).commandes] == [c.cle for c in plan(v2).commandes]


def test_le_prefixe_de_cle_est_un_reglage(base):
    p = plan(base, reglages={"playbooks": {"prefixe_cle": "pb"}})
    assert p.commandes[0].cle == "pb:essai:i1:cadrage"


def test_l_ordre_des_parties_de_la_cle_est_un_reglage(base):
    ordre = {"cle_idempotence": ["instance", "playbook", "carte"]}
    p = plan(base, reglages={"playbooks": ordre})
    assert p.commandes[0].cle == "playbook:i1:essai:cadrage"


def test_une_cle_qui_perd_une_partie_est_refusee(base):
    with pytest.raises(Refus) as e:
        plan(base, reglages={"playbooks": {"cle_idempotence": ["playbook", "carte"]}})
    assert e.value.manques == [
        "réglage playbooks.cle_idempotence : playbook, instance et carte attendus, une fois chacun"
    ]


# Le board de production.
def test_board_de_production_refuse_sans_drapeau(base):
    with pytest.raises(Refus) as e:
        plan(base, board="default")
    assert e.value.manques == [
        "board « default » : board de production, --production requis"
    ]


def test_board_de_production_ecrit_autrement_reste_refuse(base):
    with pytest.raises(Refus):
        plan(base, board=" Default ")


def test_board_de_production_accepte_avec_le_drapeau(base):
    p = plan(base, board="default", production=True)
    assert p.board == "default"


def test_le_reglage_des_boards_de_production_change_le_comportement(base):
    with pytest.raises(Refus):
        plan(base, reglages={"boards": {"production": ["chantier"]}})
    # La clé du socle, partagée avec le garde : `default` n'est plus protégé ici.
    assert plan(base, board="default", reglages={"boards": {"production": ["chantier"]}})


def test_board_mal_forme_refuse(base):
    with pytest.raises(Refus) as e:
        plan(base, board="mon board")
    assert e.value.manques == [
        "board « mon board » : slug invalide (minuscules, chiffres, - et _)"
    ]


# La forme exacte des commandes.
def test_forme_d_une_commande(base):
    c = par_carte(plan(base))["faire"]
    assert c.argv[:8] == (
        "hermes",
        "-p",
        "default",
        "kanban",
        "--board",
        "chantier",
        "create",
        "essai · faire · i1",
    )
    assert ("--assignee", "general") == c.argv[8:10]
    assert (
        "--idempotency-key" in c.argv
        and c.argv[c.argv.index("--idempotency-key") + 1] == c.cle
    )
    assert c.argv[c.argv.index("--created-by") + 1] == "instancier-playbook"
    assert c.argv[-1] == "--json"
    assert c.parents == ("cadrage",)


def test_jamais_de_carte_de_triage(base):
    for c in plan(base, bloquees=True).commandes:
        assert "--triage" not in c.argv


def test_les_parents_sont_resolus_par_les_vrais_identifiants(base):
    c = par_carte(plan(base))["faire"]
    argv = c.resoudre({"cadrage": "t_abc"})
    assert argv[-2:] == ["--parent", "t_abc"]
    assert argv[: len(c.argv)] == list(c.argv)


def test_l_ordre_suit_les_dependances(base):
    pb = {**base, "cartes": list(reversed(base["cartes"]))}
    ordre = [c.carte for c in plan(pb).commandes]
    assert ordre == ["cadrage", "faire", "revue", "remise"]


def test_la_carte_du_monarque_est_creee_bloquee(base):
    cartes = par_carte(plan(base))
    assert cartes["remise"].argv[-3:-1] == ("--initial-status", "blocked")
    assert "--initial-status" not in cartes["faire"].argv


def test_le_drapeau_bloquees_bloque_toutes_les_cartes(base):
    for c in plan(base, bloquees=True).commandes:
        assert c.argv[-3:-1] == ("--initial-status", "blocked")


def test_options_hermes_de_la_carte(base):
    pb = modifie(
        base,
        "faire",
        skills=["un-skill"],
        goal_mode=True,
        goal_max_turns=8,
        modele="un-modele",
        provider="un-fournisseur",
        duree_max="2h",
        dossier="/tmp/travail",
    )
    argv = par_carte(plan(pb))["faire"].argv
    texte = " ".join(argv)
    for attendu in (
        "--skill un-skill",
        "--goal --goal-max-turns 8",
        "--model un-modele",
        "--provider un-fournisseur",
        "--max-runtime 2h",
        "--workspace dir:/tmp/travail",
    ):
        assert attendu in texte


def test_le_dossier_recoit_les_parametres(base):
    pb = modifie(base, "faire", dossier="/base/{periode}")
    argv = par_carte(plan(pb))["faire"].argv
    assert argv[argv.index("--workspace") + 1] == "dir:/base/T1"


@pytest.mark.parametrize("valeur", ["../../etc", "a/../../etc", ".."])
def test_un_parametre_ne_fait_pas_sortir_le_dossier_de_sa_base(base, valeur):
    pb = modifie(base, "faire", dossier="/base/{periode}")
    with pytest.raises(Refus) as e:
        plan(pb, parametres={"periode": valeur})
    assert e.value.manques == [
        f"carte « faire » : dossier « /base/{valeur} » remonte (« .. ») après remplissage"
    ]


def test_le_profil_et_la_commande_hermes_sont_des_reglages(base):
    """Clés du socle (docs/INTERFACES.md, § 2) : profils.orchestrateur, commandes.hermes."""
    reglages = {
        "profils": {"orchestrateur": "chef"},
        "commandes": {"hermes": ["/opt/hermes", "--verbeux"]},
    }
    p = plan(base, reglages=reglages)
    assert p.commandes[0].argv[:4] == ("/opt/hermes", "--verbeux", "-p", "chef")
    assert plan(base, reglages={}).commandes[0].argv[:3] == ("hermes", "-p", "default")


# Les paramètres : seuls les déclarés varient.
def test_le_titre_recoit_les_parametres(base):
    assert par_carte(plan(base))["cadrage"].argv[7] == "Cadrer T1"


def test_parametre_requis_manquant(base):
    with pytest.raises(Refus) as e:
        plan(base, parametres={})
    assert e.value.manques == ["paramètre « periode » requis"]


def test_parametre_non_declare_refuse(base):
    with pytest.raises(Refus) as e:
        plan(base, parametres={"periode": "T1", "autre": "x"})
    assert e.value.manques == ["paramètre « autre » non déclaré"]


def test_parametre_par_defaut(base):
    pb = {**base, "parametres": {"periode": {"requis": False, "defaut": "T4"}}}
    assert par_carte(plan(pb, parametres={}))["cadrage"].argv[7] == "Cadrer T4"


def test_titre_qui_commencerait_par_un_tiret(base):
    pb = modifie(base, "cadrage", titre="{periode}")
    with pytest.raises(Refus):
        plan(pb, parametres={"periode": "-p"})


# Le corps porte le playbook et l'étape (architecture, section XX).
def test_le_corps_porte_les_metadonnees(base):
    argv = par_carte(plan(base))["remise"].argv
    corps = next(a for a in argv if a.startswith("--body=")).removeprefix("--body=")
    meta = yaml.safe_load(corps.split("---")[1])
    assert meta == {
        "playbook": "essai",
        "version": 1,
        "instance": "i1",
        "carte": "remise",
        "etape": 11,
        "porte": "P8",
        "monarque": True,
        "emergente": False,
        "cle": "playbook:essai:i1:remise",
        "parametres": {"periode": "T1"},
    }


# Les branches ne s'ajoutent que sur décision.
def test_une_branche_n_est_pas_instanciee_par_defaut(base):
    pb = modifie(base, "remise", monarque=True)
    pb = {
        **pb,
        "cartes": [
            *pb["cartes"],
            {
                "id": "reprise",
                "etape": 9,
                "assignee": "general",
                "parents": ["remise"],
                "porte": "P6",
            },
        ],
        "branches": [{"si": "un refus", "ajouter": ["reprise"]}],
    }
    assert [c.carte for c in plan(pb).commandes] == [
        "cadrage",
        "faire",
        "revue",
        "remise",
    ]
    avec = plan(pb, branches=["reprise"])
    assert [c.carte for c in avec.commandes][-1] == "reprise"
    assert [c.cle for c in avec.commandes][:4] == [c.cle for c in plan(pb).commandes]


def test_branche_inconnue_refusee(base):
    with pytest.raises(Refus) as e:
        plan(base, branches=["nulle-part"])
    assert e.value.manques == [
        "branche « nulle-part » : aucune branche n'ajoute cette carte"
    ]


# Un playbook invalide n'est jamais instancié.
def test_un_playbook_invalide_est_refuse(base):
    with pytest.raises(Refus) as e:
        plan(modifie(base, "revue", assignee="inconnu"))
    assert e.value.manques == [
        "carte « revue » : assignee « inconnu » n'est pas un profil existant"
    ]


def test_instance_mal_formee(base):
    with pytest.raises(Refus) as e:
        plan(base, instance="a:b")
    assert e.value.manques == [
        "instance « a:b » invalide (minuscules, chiffres, ., - et _)"
    ]

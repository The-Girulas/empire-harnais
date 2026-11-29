"""L3, l'enlisement qui agit (R34, R80) : redirection, arrêt, relève, reconception.

Critères : `[source privée]` de la campagne, L3-1 à L3-11 et L3-14. Le module
`empire_harnais.routines.enlisement` est importé à l'appel, par le montage `enl` : tant qu'il
manque, chaque test le dit, un par un. Les boards sont des bases bâties sous tmp_path par le
montage `scene` des routines (`tests/routines/tableau.py`), lues par `tableau.lire_board`.
L'exécutant des commandes est une doublure : aucune commande Hermes ne part.
"""

from __future__ import annotations

import copy
import importlib
import json
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

from empire_harnais.config import ReglagesInvalides
from empire_harnais.routines import etat as E
from empire_harnais.routines.tableau import lire_board

PREFIXE = ["hermes", "-p", "default", "kanban", "--board", "default"]


@pytest.fixture
def enl():
    """Le module de L3, importé à l'appel."""
    return importlib.import_module("empire_harnais.routines.enlisement")


class Doublure:
    """L'exécutant : note chaque argv ; `create` rend une carte neuve en JSON, à `id`."""

    def __init__(self, echecs: dict[str, int] | None = None, sortie_create=None):
        self.appels: list[list[str]] = []
        self.echecs = dict(echecs or {})
        self.sortie_create = sortie_create
        self.neuves = 0

    def __call__(self, argv):
        self.appels.append(list(argv))
        verbe = verbe_de(argv)
        code = self.echecs.get(verbe, 0)
        if code:
            return code, ""
        if verbe == "create":
            if self.sortie_create is not None:
                return 0, self.sortie_create
            self.neuves += 1
            return 0, json.dumps({"id": f"t_neuve{self.neuves}", "status": "ready"})
        return 0, "ok"

    def verbes(self) -> list[str]:
        return [verbe_de(a) for a in self.appels]


def verbe_de(argv) -> str:
    argv = list(argv)
    return argv[argv.index("--board") + 2]


def apres(argv, option: str) -> str:
    argv = list(argv)
    return argv[argv.index(option) + 1]


def bloquer(t, carte: str, n: int) -> None:
    for _ in range(n):
        t.evenement(carte, "blocked", {"reason": "essai"})


def rater(t, carte: str, n: int) -> None:
    for _ in range(n):
        t.evenement(carte, "changes_requested", {"reason": "essai"})


def poser_statut(t, carte: str, nouveau: str) -> None:
    """Ce que Hermes aurait fait de la carte (un `block` passé) : son statut changé."""
    with closing(sqlite3.connect(t.chemin)) as con:
        con.execute("UPDATE tasks SET status = ? WHERE id = ?", (nouveau, carte))
        con.commit()


def passer(
    enl,
    scene,
    memoire=None,
    refus=None,
    executer=None,
    reglages=None,
    campagne=False,
    board="default",
):
    reg = scene.reglages if reglages is None else reglages
    b = lire_board(reg, board, depuis=None)
    assert b is not None, f"la base du board {board} manque"
    return enl.agir(reg, [(b, campagne)], refus or {}, memoire or {}, executer)


def actes(passage) -> list:
    return list(passage.actes)


def alertes(passage) -> list[dict]:
    return list(passage.alertes)


# ---------------------------------------------------------------- L3-1, le passage


def test_l3_1_les_noms_du_module(enl):
    """L3-1 : la source, les sortes, la sorte d'échec."""
    assert enl.SOURCE == "empire_enlisement"
    assert tuple(enl.SORTES) == ("redirection", "arret", "releve", "reconception")
    assert enl.ECHEC == "acte_echoue"


def test_l3_1_un_board_sans_enlisement_ne_donne_rien(enl, scene):
    """L3-1 : ni acte, ni alerte, ni appel."""
    t = scene.tableau()
    t.carte("t_calme")
    bloquer(t, "t_calme", 1)
    rater(t, "t_calme", 1)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert actes(p) == [] and alertes(p) == [] and d.appels == []


def test_l3_1_la_memoire_recue_reste_et_la_rendue_est_du_json(enl, scene):
    """L3-1 : `agir` ne change pas la mémoire reçue ; la rendue passe `json.dumps`."""
    t = scene.tableau()
    t.carte("t_a")
    bloquer(t, "t_a", 3)
    recue = {"faits": [], "autre": {"x": 1}}
    gardee = copy.deepcopy(recue)
    p = passer(enl, scene, memoire=recue, executer=Doublure())
    assert recue == gardee
    json.dumps(p.memoire)


# ---------------------------------------------------------------- L3-2, la redirection


def test_l3_2_repetitions_blocages_donnent_la_redirection(enl, scene):
    """L3-2 : un commentaire qui demande de changer d'approche, une alerte N3."""
    t = scene.tableau()
    t.carte("t_a")
    bloquer(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    (acte,) = actes(p)
    assert acte.sorte == "redirection" and acte.carte == "t_a" and acte.fait is True
    assert acte.cle == "enlisement-redirection:default:t_a"
    assert len(d.appels) == 1
    argv = d.appels[0]
    assert argv[:8] == [*PREFIXE, "comment", "t_a"]
    assert len(argv) == 9 and "approche" in argv[8]
    (alerte,) = alertes(p)
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N3" and alerte["sorte"] == "redirection"
    assert alerte["source"] == "empire_enlisement"
    assert alerte["carte"] == "t_a" and alerte["board"] == "default"


# ---------------------------------------------------------------- L3-3, l'arrêt


def test_l3_3_au_dela_du_seuil_la_carte_active_est_bloquee(enl, scene):
    """L3-3 : `block` de la carte, une alerte N2, et pas de redirection."""
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 4)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert [a.sorte for a in actes(p)] == ["arret"]
    assert actes(p)[0].cle == "enlisement-arret:default:t_a"
    assert d.verbes() == ["block"]
    assert d.appels[0][:8] == [*PREFIXE, "block", "t_a"]
    assert len(d.appels[0]) == 9 and d.appels[0][8].strip()
    (alerte,) = alertes(p)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "arret"
    assert alerte["carte"] == "t_a" and E.alerte_valide(alerte) == alerte


@pytest.mark.parametrize("statut", ["blocked", "triage", "todo"])
def test_l3_3_une_carte_non_active_n_a_aucune_commande_mais_l_alerte(
    enl, scene, statut
):
    """L3-3 : Hermes refuse `block` hors de `running` et `ready` ; l'alerte N2 part."""
    t = scene.tableau()
    t.carte("t_a", statut=statut)
    bloquer(t, "t_a", 4)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    (acte,) = actes(p)
    assert acte.sorte == "arret" and list(acte.commandes) == []
    assert d.appels == []
    assert [(a["niveau"], a["sorte"]) for a in alertes(p)] == [("N2", "arret")]


@pytest.mark.parametrize(
    "refus, arret",
    [((3, 3), True), ((2, 20), True), ((2, 19), False)],
    ids=["trois-de-suite", "vingt-au-total", "sous-les-seuils"],
)
def test_l3_3_les_refus_du_flux_donnent_l_arret(enl, scene, refus, arret):
    """L3-3 : `enlisement.refus.consecutifs` de suite ou `total` au total."""
    t = scene.tableau()
    t.carte("t_a", statut="running")
    d = Doublure()
    p = passer(enl, scene, refus={"t_a": refus}, executer=d)
    assert [a.sorte for a in actes(p)] == (["arret"] if arret else [])
    assert d.verbes() == (["block"] if arret else [])


# ---------------------------------------------------------------- L3-4, la boucle provoquée


def test_l3_4_la_boucle_provoquee_redirection_puis_arret_et_alerte(enl, scene):
    """L3-4, R34 : trois blocages, la redirection ; un de plus, l'arrêt et l'alerte N2."""
    t = scene.tableau()
    t.carte("t_boucle", statut="running")
    bloquer(t, "t_boucle", 3)
    d = Doublure()
    p1 = passer(enl, scene, executer=d)
    assert [a.sorte for a in actes(p1)] == ["redirection"]
    bloquer(t, "t_boucle", 1)
    p2 = passer(enl, scene, memoire=p1.memoire, executer=d)
    assert [a.sorte for a in actes(p2)] == ["arret"]
    assert d.verbes() == ["comment", "block"]
    vues = [(a["niveau"], a["sorte"]) for a in alertes(p1) + alertes(p2)]
    assert vues == [("N3", "redirection"), ("N2", "arret")]


# ---------------------------------------------------------------- L3-5, la relève


def test_l3_5_deux_corrections_ratees_donnent_une_carte_de_releve(enl, scene):
    """L3-5, R80 : `create` pour le même assigné, puis `block` de la carte relevée."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    (acte,) = actes(p)
    assert acte.sorte == "releve" and acte.carte == "t_a" and acte.lieu == "t_a"
    assert acte.cle == "enlisement-releve:default:t_a"
    assert acte.fait is True and acte.carte_neuve == "t_neuve1"
    assert d.verbes() == ["create", "block"]
    creation = d.appels[0]
    assert creation[:8] == [*PREFIXE, "create", "Relève de t_a"]
    assert apres(creation, "--assignee") == "profil_x"
    assert "--triage" not in creation
    assert apres(creation, "--idempotency-key") == "enlisement-releve:default:t_a"
    assert creation[-1] == "--json"
    assert d.appels[1][:8] == [*PREFIXE, "block", "t_a"]
    (alerte,) = alertes(p)
    assert alerte["niveau"] == "N3" and alerte["sorte"] == "releve"
    assert "t_a" in alerte["texte"] and "t_neuve1" in alerte["texte"]


def test_l3_5_le_corps_de_la_releve_but_etat_consigne_en_tete(enl, scene):
    """L3-5 : en 2000 caractères, `But :` d'abord, puis `État :` et `Consigne :`."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure()
    passer(enl, scene, executer=d)
    corps = apres(d.appels[0], "--body")
    assert len(corps) <= 2000
    assert corps.startswith("But :")
    assert "État :" in corps and "Consigne :" in corps and "t_a" in corps


def test_l3_5_sans_assigne_la_releve_part_au_triage(enl, scene):
    """L3-5 : une carte sans assigné donne `--triage`, sans `--assignee`."""
    t = scene.tableau()
    t.carte("t_a", statut="ready", assigne=None)
    rater(t, "t_a", 2)
    d = Doublure()
    passer(enl, scene, executer=d)
    assert "--triage" in d.appels[0] and "--assignee" not in d.appels[0]


def test_l3_5_une_carte_relevee_non_active_n_est_pas_bloquee(enl, scene):
    """L3-5 : `block` seulement pour une carte active."""
    t = scene.tableau()
    t.carte("t_a", statut="blocked", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert d.verbes() == ["create"]
    assert actes(p)[0].fait is True


# ---------------------------------------------------------------- L3-6, la reconception


def test_l3_6_trois_au_meme_endroit_a_travers_la_releve(enl, scene):
    """L3-6, R80 : deux ratées sur la carte, une sur sa relève : la reconception."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure()
    p1 = passer(enl, scene, executer=d)
    assert actes(p1)[0].carte_neuve == "t_neuve1"
    # Hermes a bloqué t_a et créé la carte de relève ; elle tourne, et rate une fois.
    poser_statut(t, "t_a", "blocked")
    t.carte("t_neuve1", statut="running", assigne="profil_x")
    rater(t, "t_neuve1", 1)
    d.appels.clear()
    p2 = passer(enl, scene, memoire=p1.memoire, executer=d)
    (acte,) = actes(p2)
    assert acte.sorte == "reconception" and acte.lieu == "t_a" and acte.carte == "t_a"
    assert acte.cle == "enlisement-reconception:default:t_a"
    assert acte.carte_neuve == "t_neuve2"
    assert d.verbes() == ["create", "block"]
    creation = d.appels[0]
    assert creation[:8] == [*PREFIXE, "create", "Reconception de t_a"]
    assert "--triage" in creation and "--assignee" not in creation
    assert apres(creation, "--idempotency-key") == "enlisement-reconception:default:t_a"
    assert creation[-1] == "--json"
    assert apres(creation, "--body").startswith("But :")
    assert d.appels[1][:8] == [*PREFIXE, "block", "t_neuve1"]
    (alerte,) = alertes(p2)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "reconception"
    assert alerte["carte"] == "t_a" and "t_neuve2" in alerte["texte"]


def test_l3_6_trois_ratees_d_un_coup_donnent_la_reconception_sans_releve(enl, scene):
    """L3-6 : au passage où la reconception vaut, la relève ne part pas."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert [a.sorte for a in actes(p)] == ["reconception"]
    assert d.verbes() == ["create", "block"]
    assert d.appels[0][7] == "Reconception de t_a"


def test_l3_6_une_carte_bloquee_une_seule_fois_par_passage(enl, scene):
    """L3-7 : l'arrêt et la reconception au même passage ne bloquent la carte qu'une fois."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    bloquer(t, "t_a", 4)
    rater(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert sorted(a.sorte for a in actes(p)) == ["arret", "reconception"]
    assert d.verbes().count("block") == 1
    assert all(a.fait for a in actes(p))


# ---------------------------------------------------------------- L3-7, l'idempotence


def test_l3_7_un_second_passage_avec_la_memoire_ne_refait_rien(enl, scene):
    """L3-7 : ni acte, ni appel, ni alerte au second passage."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    t.carte("t_b", statut="running")
    bloquer(t, "t_b", 3)
    d = Doublure()
    p1 = passer(enl, scene, executer=d)
    assert sorted(a.sorte for a in actes(p1)) == ["redirection", "releve"]
    d2 = Doublure()
    p2 = passer(enl, scene, memoire=p1.memoire, executer=d2)
    assert actes(p2) == [] and alertes(p2) == [] and d2.appels == []


def test_l3_7_deux_passages_a_memoire_vide_rendent_les_memes_commandes(enl, scene):
    """L3-7 : les commandes, clés d'idempotence comprises, sont les mêmes."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d1, d2 = Doublure(), Doublure()
    passer(enl, scene, executer=d1)
    passer(enl, scene, executer=d2)
    assert d1.appels == d2.appels


def test_l3_7_un_echec_ne_compte_pas_pour_fait_et_se_refait(enl, scene):
    """L3-7 : code non nul, `fait` faux, une alerte `acte_echoue` par clé, puis l'acte se
    refait sous la même clé."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure(echecs={"block": 1})
    p1 = passer(enl, scene, executer=d)
    (acte,) = actes(p1)
    assert acte.sorte == "releve" and acte.fait is False
    (alerte,) = alertes(p1)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "acte_echoue"
    assert E.alerte_valide(alerte) == alerte
    d.appels.clear()
    p2 = passer(enl, scene, memoire=p1.memoire, executer=d)
    assert d.verbes() == ["create", "block"]
    assert apres(d.appels[0], "--idempotency-key") == "enlisement-releve:default:t_a"
    assert alertes(p2) == []
    d.echecs.clear()
    d.appels.clear()
    p3 = passer(enl, scene, memoire=p2.memoire, executer=d)
    assert [a.fait for a in actes(p3)] == [True]
    assert [a["sorte"] for a in alertes(p3)] == ["releve"]


@pytest.mark.parametrize("sortie", ["Created t_x", "{}", '{"id": "a b"}'])
def test_l3_7_un_create_sans_json_a_id_est_un_echec(enl, scene, sortie):
    """L3-7 : la sortie de `create --json` doit porter un `id` d'identifiant court."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    d = Doublure(sortie_create=sortie)
    p = passer(enl, scene, executer=d)
    (acte,) = actes(p)
    assert acte.fait is False and acte.carte_neuve is None
    assert [a["sorte"] for a in alertes(p)] == ["acte_echoue"]
    assert "block" not in d.verbes()


# ---------------------------------------------------------------- L3-8, le périmètre


def test_l3_8_un_board_de_campagne_ne_donne_aucun_acte(enl, scene):
    """L3-8 : les règles du pilote restent des alertes du suivi."""
    t = scene.tableau("chantier")
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 4)
    rater(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d, campagne=True, board="chantier")
    assert actes(p) == [] and alertes(p) == [] and d.appels == []


@pytest.mark.parametrize("statut", ["done", "archived"])
def test_l3_8_une_carte_fermee_ne_donne_aucun_acte(enl, scene, statut):
    t = scene.tableau()
    t.carte("t_a", statut=statut)
    bloquer(t, "t_a", 4)
    rater(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d)
    assert actes(p) == [] and d.appels == []


def test_l3_8_un_board_de_production_nomme_est_agi_sous_son_nom(enl, scene):
    """L3-8 : le préfixe porte le board lu."""
    t = scene.tableau("atelier")
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 3)
    d = Doublure()
    p = passer(enl, scene, executer=d, board="atelier")
    assert d.appels[0][:6] == [
        "hermes",
        "-p",
        "default",
        "kanban",
        "--board",
        "atelier",
    ]
    assert actes(p)[0].cle == "enlisement-redirection:atelier:t_a"


# ---------------------------------------------------------------- L3-9, à blanc


def test_l3_9_a_blanc_rien_ne_part_puis_l_acte_se_fait(enl, scene):
    """L3-9 : `enlisement.agir: false`, aucun appel, une alerte « À blanc » par clé."""
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 3)
    blanc = scene.avec({"enlisement": {"agir": False}})
    d = Doublure()
    p1 = passer(enl, scene, executer=d, reglages=blanc)
    (acte,) = actes(p1)
    assert d.appels == [] and acte.fait is False
    assert [list(c[:8]) for c in acte.commandes] == [[*PREFIXE, "comment", "t_a"]]
    (alerte,) = alertes(p1)
    assert alerte["texte"].startswith("À blanc")
    p2 = passer(enl, scene, memoire=p1.memoire, executer=d, reglages=blanc)
    assert alertes(p2) == [] and d.appels == []
    vrai = scene.avec({"enlisement": {"agir": True}})
    p3 = passer(enl, scene, memoire=p2.memoire, executer=d, reglages=vrai)
    assert [a.fait for a in actes(p3)] == [True] and d.verbes() == ["comment"]


# ---------------------------------------------------------------- L3-10, les réglages


@pytest.mark.parametrize("repetitions, sorte", [(3, "arret"), (4, "redirection")])
def test_l3_10_enlisement_repetitions(enl, scene, repetitions, sorte):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 4)
    reg = scene.avec({"enlisement": {"repetitions": repetitions}})
    p = passer(enl, scene, executer=Doublure(), reglages=reg)
    assert [a.sorte for a in actes(p)] == [sorte]


@pytest.mark.parametrize("echecs, sortes", [(2, ["releve"]), (3, [])])
def test_l3_10_enlisement_echecs_avant_releve(enl, scene, echecs, sortes):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    rater(t, "t_a", 2)
    reg = scene.avec({"enlisement": {"echecs_avant_releve": echecs}})
    p = passer(enl, scene, executer=Doublure(), reglages=reg)
    assert [a.sorte for a in actes(p)] == sortes


@pytest.mark.parametrize("seuil, sorte", [(3, "reconception"), (4, "releve")])
def test_l3_10_enlisement_corrections_avant_reconception(enl, scene, seuil, sorte):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    rater(t, "t_a", 3)
    reg = scene.avec({"enlisement": {"corrections_avant_reconception": seuil}})
    p = passer(enl, scene, executer=Doublure(), reglages=reg)
    assert [a.sorte for a in actes(p)] == [sorte]


@pytest.mark.parametrize(
    "refus, sortes",
    [
        ({"consecutifs": 3, "total": 20}, ["arret"]),
        ({"consecutifs": 4, "total": 20}, []),
    ],
)
def test_l3_10_enlisement_refus(enl, scene, refus, sortes):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    reg = scene.avec({"enlisement": {"refus": refus}})
    p = passer(enl, scene, refus={"t_a": (3, 3)}, executer=Doublure(), reglages=reg)
    assert [a.sorte for a in actes(p)] == sortes


@pytest.mark.parametrize(
    "hermes, orchestrateur",
    [(["hermes"], "default"), (["/opt/outils/hermes", "--calme"], "chef")],
)
def test_l3_10_commandes_hermes_et_profils_orchestrateur(
    enl, scene, hermes, orchestrateur
):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 3)
    reg = scene.avec(
        {"commandes": {"hermes": hermes}, "profils": {"orchestrateur": orchestrateur}}
    )
    d = Doublure()
    passer(enl, scene, executer=d, reglages=reg)
    n = len(hermes)
    assert d.appels[0][: n + 4] == [*hermes, "-p", orchestrateur, "kanban", "--board"]


@pytest.mark.parametrize(
    "dessus, cle",
    [
        ({"agir": "oui"}, "enlisement.agir"),
        ({"agir": 1}, "enlisement.agir"),
        ({"delai_commande_s": 0}, "enlisement.delai_commande_s"),
        ({"delai_commande_s": "120"}, "enlisement.delai_commande_s"),
        ({"delai_commande_s": True}, "enlisement.delai_commande_s"),
    ],
)
def test_l3_10_un_reglage_invalide_est_refuse_a_sa_cle(enl, scene, dessus, cle):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    reg = scene.avec({"enlisement": dessus})
    with pytest.raises(ReglagesInvalides) as refus:
        passer(enl, scene, executer=Doublure(), reglages=reg)
    assert cle in str(refus.value)


class FauxRun:
    """`subprocess.run` remplacé : note l'argv et les arguments nommés."""

    def __init__(self, leve=None):
        self.appels: list[tuple[list[str], dict]] = []
        self.leve = leve

    def __call__(self, argv, **nommes):
        self.appels.append((list(argv), nommes))
        if self.leve is not None:
            raise self.leve
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")


@pytest.mark.parametrize("delai, attendu", [(None, 120), (7, 7)])
def test_l3_10_l_executant_par_defaut_et_son_delai(
    enl, scene, monkeypatch, delai, attendu
):
    """L3-10 : sans exécutant, `subprocess.run` du module, `timeout` réglé."""
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 3)
    faux = FauxRun()
    monkeypatch.setattr(enl.subprocess, "run", faux)
    reg = scene.reglages
    if delai is not None:
        reg = scene.avec({"enlisement": {"delai_commande_s": delai}})
    p = passer(enl, scene, reglages=reg)
    assert len(faux.appels) == 1
    argv, nommes = faux.appels[0]
    assert argv[:8] == [*PREFIXE, "comment", "t_a"]
    assert nommes.get("timeout") == attendu
    assert nommes.get("check") is False
    assert [a.fait for a in actes(p)] == [True]


def test_l3_10_un_delai_depasse_est_un_echec_de_l_acte(enl, scene, monkeypatch):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    bloquer(t, "t_a", 3)
    monkeypatch.setattr(
        enl.subprocess, "run", FauxRun(leve=subprocess.TimeoutExpired(["hermes"], 1))
    )
    p = passer(enl, scene)
    assert [a.fait for a in actes(p)] == [False]
    assert [a["sorte"] for a in alertes(p)] == ["acte_echoue"]


# ---------------------------------------------------------------- L3-11, la lecture seule


def test_l3_11_la_base_du_board_n_est_pas_ecrite(enl, scene):
    """L3-11 : les octets de la base sont les mêmes après un passage qui lit l'assigné."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="profil_x")
    rater(t, "t_a", 2)
    avant = Path(t.chemin).read_bytes()
    passer(enl, scene, executer=Doublure())
    assert Path(t.chemin).read_bytes() == avant


# ---------------------------------------------------------------- L3-14, le code


def test_l3_14_le_module_est_court_sans_tiret_long_ni_nom_d_instance(enl):
    assert enl.__name__ == "empire_harnais.routines.enlisement"
    texte = Path(enl.__file__).read_text(encoding="utf-8")
    assert len(texte.splitlines()) <= 400
    assert chr(0x2014) not in texte and chr(0x2013) not in texte
    bas = texte.lower()
    for nom in ("dupont", "amadeus", "juriste", "chasseur"):
        assert nom not in bas, nom

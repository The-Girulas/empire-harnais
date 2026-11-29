"""R39, part de J5 · l'essai à deux valeurs des clés `portes.*`, `long_cours.socle_*` et
`chemins.banc_cache` (lot L2).

Les portes sont jugées par le vrai `Portes` sur l'espace d'essai de conftest.py ; une clé se
pose dans `espace.reglages`, comme le fait le fichier d'instance.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from empire_harnais.portes import longcours, zones

from . import kanban_hermes as kh
from .conftest import publier_dorsale
from .test_cloture import ENTETE_9

MOMENT = datetime(2026, 11, 18, 10, 15, 30, tzinfo=timezone.utc)
JETON = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
ECRIT_TABLEAU = "hermes kanban complete t_w1 --summary fini"
NOMME_BASE = "echo kanban_db"


def _bloque(verdict) -> bool:
    return verdict is not None and verdict["action"] == "block"


def _portes(espace, **portes) -> None:
    espace.reglages["portes"] = portes


def test_r39_chemins__banc_cache(tmp_path):
    # zones.py:72 : la partie cachée du banc est une zone interdite aux généraux.
    a, b = tmp_path / "banc-a", tmp_path / "banc-b"
    reglages_a = {
        "chemins": {"personnel": str(tmp_path / "pers"), "banc_cache": str(a)}
    }
    reglages_b = copy.deepcopy(reglages_a)
    reglages_b["chemins"]["banc_cache"] = str(b)
    args = {"path": str(a / "controleur" / "cas.md")}
    refus = zones.juger("read_file", args, zones=zones.zones(reglages_a))
    assert refus is not None and "la partie cachée du banc" in refus["message"]
    assert zones.juger("read_file", args, zones=zones.zones(reglages_b)) is None


def test_r39_long_cours__socle_instabilite_max():
    # longcours.py:35 : la part de contrôles instables tolérée dans un socle vert.
    controles = [
        {"nom": f"c{i}", "statut": "instable" if i < 30 else "vert"} for i in range(100)
    ]
    verts = []
    for seuil in (0.01, 0.5):
        reglages = {"long_cours": {"socle_instabilite_max": seuil}}
        rapport = longcours.rapport_socle(
            jalon="J4",
            controles=controles,
            acquis=[],
            maintenant=MOMENT,
            reglages=reglages,
        )
        verts.append(rapport["vert"])
    assert verts == [False, True]


def test_r39_long_cours__socle_niveau_min():
    # longcours.py:34 : le niveau de carte à partir duquel le socle juge la clôture.
    rouge = {"controles": [{"nom": "a", "statut": "rouge"}], "acquis": []}
    retenues = []
    for seuil in ("operation", "quete"):
        reglages = {"long_cours": {"socle_niveau_min": seuil}}
        manques = longcours.juger_socle(rouge, niveau="quete", reglages=reglages)
        retenues.append(bool(manques))
    assert retenues == [False, True]


def test_r39_long_cours__socle_rapports(tmp_path):
    # longcours.py:134 : le dossier où s'écrit le rapport du socle.
    dossiers = []
    for nom in ("rapports-a", "rapports-b"):
        reglages = {
            "chemins": {"empire": str(tmp_path / "empire")},
            "long_cours": {"socle_rapports": str(tmp_path / nom)},
        }
        rapport = longcours.rapport_socle(
            jalon="J4",
            controles=[{"nom": "a", "statut": "vert"}],
            acquis=[],
            maintenant=MOMENT,
            reglages=reglages,
        )
        dossiers.append(longcours.ecrire_rapport_socle(rapport, reglages).parent)
    assert dossiers == [tmp_path / "rapports-a", tmp_path / "rapports-b"]


def test_r39_portes__assignation(espace):
    # crochet.py:47 : les outils dont l'assignation est jugée.
    args = {"title": "t", "assignee": "chasseur-essai", "board": "default"}
    _portes(espace, assignation=["kanban_create"])
    assert _bloque(espace.appeler("kanban_create", args))
    _portes(espace, assignation=[])
    assert espace.appeler("kanban_create", args) is None


def test_r39_portes__carte(worker):
    # crochet.py:204 : le refus s'inscrit, ou non, en commentaire sur la carte du worker.
    _portes(worker, carte={"inscrire": False, "auteur": "Porte", "lignes_max": 10})
    assert _bloque(worker.appeler("terminal", {"command": ECRIT_TABLEAU}))
    assert worker.hermes.inscriptions == []
    _portes(worker, carte={"inscrire": True, "auteur": "Porte", "lignes_max": 10})
    assert _bloque(worker.appeler("terminal", {"command": ECRIT_TABLEAU}))
    assert worker.hermes.inscriptions == [("t_w1", "Porte")]


def test_r39_portes__cloture(espace):
    # crochet.py:46 : les outils dont la clôture est jugée.
    kh.carte(espace.db, "t_p9", ENTETE_9)
    args = {"task_id": "t_p9", "summary": "fait"}
    _portes(espace, cloture=["kanban_complete"])
    assert _bloque(espace.appeler("kanban_complete", args))
    _portes(espace, cloture=[])
    assert espace.appeler("kanban_complete", args) is None


def test_r39_portes__commandes(worker):
    # crochet.py:48 : les outils de commande jugés en séance de worker.
    _portes(worker, commandes=["terminal"])
    assert _bloque(worker.appeler("terminal", {"command": ECRIT_TABLEAU}))
    _portes(worker, commandes=[])
    assert worker.appeler("terminal", {"command": ECRIT_TABLEAU}) is None


def test_r39_portes__fichiers(espace):
    # crochet.py:51 : les outils d'écriture jugés contre le rédacteur d'un registre.
    registre = espace.racine / "travail" / "decisions.md"
    registre.write_text(
        "---\nregistre: decisions\nredacteur: default\nrelecture: hebdomadaire\n"
        "lecteurs: [tous]\n---\n\nLignes.\n",
        encoding="utf-8",
    )
    args = {"path": str(registre), "content": "x"}
    _portes(espace, fichiers=["write_file"])
    assert _bloque(espace.appeler("write_file", args))
    _portes(espace, fichiers=[])
    assert espace.appeler("write_file", args) is None


def test_r39_portes__lectures(worker):
    # crochet.py:50 : les outils de lecture jugés en worker sur leur chemin.
    jeton = publier_dorsale(worker, 58062, JETON)
    args = {"path": str(jeton)}
    _portes(worker, lectures=["read_file"])
    assert _bloque(worker.appeler("read_file", args))
    _portes(worker, lectures=[])
    assert worker.appeler("read_file", args) is None


def test_r39_portes__navigateur(worker):
    # crochet.py:49 : les outils du navigateur jugés en worker.
    publier_dorsale(worker, 58062, JETON)
    args = {"url": "http://127.0.0.1:58062/"}
    _portes(worker, navigateur=["browser_navigate"])
    assert _bloque(worker.appeler("browser_navigate", args))
    _portes(worker, navigateur=[])
    assert worker.appeler("browser_navigate", args) is None


def test_r39_portes__tableau(worker):
    # tableau.py:162 : les marqueurs de la base du Tableau ; un texte qui en nomme un est refusé.
    _portes(worker, tableau={"marqueurs": ["kanban_db"]})
    assert _bloque(worker.appeler("terminal", {"command": NOMME_BASE}))
    _portes(worker, tableau={"marqueurs": ["autre.db"]})
    assert worker.appeler("terminal", {"command": NOMME_BASE}) is None

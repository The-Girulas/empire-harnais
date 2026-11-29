"""Intégration de J3, vague 2 : la panne de la porte se reconnaît par une marque que l'agent
n'écrit pas (controleur-c2.json, mineure 1 ; spécification de C2, section 3 et C2-11).

Un refus de travail de la porte recopie des chemins que l'agent choisit (les manques de
portes/cloture.py). Un chemin qui porte le texte de la panne ne doit pas faire passer ce refus
pour une panne : il est compté, comme tout refus de clôture. Les vrais refus de panne des
portes, eux, ne comptent jamais. Ils sont produits ici par le vrai code des portes
(`Portes.pre_tool_call`), réglages illisibles ou juge qui lève, et non recopiés à la main.
"""

from __future__ import annotations

import pytest

from empire_harnais.irreversible import relance
from empire_harnais.portes import crochet
from empire_harnais.portes.refus import Refus

from .conftest import charge, ecrire_empire

CARTE = "t_integ_c2"
ENV = {"HERMES_KANBAN_TASK": CARTE, "HERMES_KANBAN_BOARD": "default"}


class Hermes:
    """L'adaptateur des portes, sans Hermes : aucune base ne se lit, rien ne part."""

    def __init__(self):
        self.inscrits: list[str] = []

    def chemin_db(self, board):
        raise OSError("aucune base dans cet essai")

    def board_courant(self):
        return "default"

    def inscrire(self, board, carte, auteur, texte):
        self.inscrits.append(carte)

    def profil(self):
        return "default"

    def dossier(self):
        return None


class Tableau:
    """Le Tableau de la relance, en mémoire : le compte se lit dans ses commentaires."""

    def __init__(self):
        self.commentaires_ecrits: list[tuple[str, str]] = []
        self.blocages: list[str] = []

    def commentaires(self, board, carte):
        return list(self.commentaires_ecrits)

    def commenter(self, board, carte, auteur, corps):
        self.commentaires_ecrits.append((auteur, corps))

    def bloquer(self, board, carte, raison, kind):
        self.blocages.append(kind)
        return True


def _relance(fichier, portes) -> tuple[relance.Crochet, Tableau]:
    tableau = Tableau()
    return relance.Crochet(portes, str(fichier), tableau=tableau, environ=ENV), tableau


def _portes_qui_refusent(monkeypatch, fichier, manques: tuple[str, ...]):
    """Les vraies portes, dont la porte de clôture rend un refus de travail aux `manques`."""

    def juge(appel):
        return [Refus("P4", manques, carte=CARTE, etape=4)]

    monkeypatch.setattr(crochet, "JUGES", (("cloture", juge),))
    return crochet.Portes(Hermes(), crochet.SourceReglages(str(fichier)), environ=ENV)


@pytest.mark.parametrize(
    "manque",
    [
        f"fichiers à joindre de même nom : /a/{crochet.FERMEE}.md et /b/{crochet.FERMEE}.md",
        f"sortie absente : /travail/{crochet.FERMEE} : le harnais/sortie.md",
        "sortie absente : /travail/Porte panne : kanban_complete refusé/sortie.md",
    ],
)
def test_un_chemin_qui_porte_le_texte_de_la_panne_est_compte(
    racine, monkeypatch, manque
):
    fichier = ecrire_empire(racine)
    portes = _portes_qui_refusent(monkeypatch, fichier, (manque,))
    garde, tableau = _relance(fichier, portes.pre_tool_call)

    premier = garde.pre_tool_call(**charge("kanban_complete", {}))
    assert premier["action"] == "block"
    assert manque in premier["message"]
    assert relance.SUITE_PREMIER[relance.PORTE] in premier["message"]
    assert len(relance.refus_inscrits(tableau.commentaires_ecrits)) == 1

    second = garde.pre_tool_call(**charge("kanban_complete", {}))
    assert second["action"] == "block"
    assert len(relance.refus_inscrits(tableau.commentaires_ecrits)) == 2
    assert tableau.blocages == [relance.KIND]


def test_les_reglages_illisibles_des_portes_ne_comptent_pas(racine):
    fichier = ecrire_empire(racine)

    def source():
        raise OSError("disque illisible")

    portes = crochet.Portes(Hermes(), source, environ=ENV)
    garde, tableau = _relance(fichier, portes.pre_tool_call)
    for _ in range(3):
        directive = garde.pre_tool_call(**charge("kanban_complete", {}))
        assert directive["message"].startswith(crochet.FERMEE)
    assert tableau.commentaires_ecrits == [] and tableau.blocages == []


def test_un_juge_des_portes_qui_leve_ne_compte_pas(racine, monkeypatch):
    fichier = ecrire_empire(racine)

    def juge(appel):
        raise RuntimeError(f"base verrouillée sous /x/{crochet.FERMEE}")

    monkeypatch.setattr(crochet, "JUGES", (("cloture", juge),))
    portes = crochet.Portes(Hermes(), crochet.SourceReglages(str(fichier)), environ=ENV)
    garde, tableau = _relance(fichier, portes.pre_tool_call)
    for _ in range(3):
        directive = garde.pre_tool_call(**charge("kanban_complete", {}))
        assert directive["action"] == "block"
        assert relance.SUITE_PREMIER[relance.PORTE] not in directive["message"]
    assert tableau.commentaires_ecrits == [] and tableau.blocages == []


def test_la_panne_se_reconnait_a_la_tete_du_message():
    """La marque est la tête du message, que le harnais pose : le titre de la porte `panne`, ou
    `FERMEE` en tête. Le même texte plus loin dans le message n'en est pas une."""
    tete = Refus("panne", ("x",), carte=CARTE).titre()
    assert relance.panne_de_porte(
        f"{crochet.FERMEE} : réglages illisibles (OSError : x)."
    )
    assert relance.panne_de_porte(f"{tete} : kanban_complete refusé (carte {CARTE}).")
    assert not relance.panne_de_porte(
        f"Porte P4 (étape 4) : kanban_complete refusé.\n- /a/{crochet.FERMEE}.md"
    )
    assert not relance.panne_de_porte(
        f"Porte P4 (étape 4) : kanban_complete refusé.\n- /a/{tete} : x.md"
    )

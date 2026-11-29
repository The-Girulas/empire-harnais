"""J2, paquet A6 : la porte qui retient, sur trois cartes (A6-6, R29).

Critères : `[source privée]` de la campagne. Trois cartes du patron à trois
étapes dont les portes diffèrent (2, 7 et 9 : P1, P4 et P6), chacune présentée deux fois à la
clôture : d'abord sans sortie, puis avec une sortie à laquelle manque un autre champ. Chaque
refus inscrit sur la carte un commentaire d'auteur `portes.carte.auteur`, relu dans la base
d'essai. Le profil qui clôt est `controleur`, le gardien de P4 (A6-13) : la seule porte qui
retient chaque carte est celle de son étape.
"""

from __future__ import annotations

import pytest

from empire_harnais.portes.reglages import lire
from patron.exemples import copie, ecrire_md

from . import kanban_hermes as kh
from .test_j2_tableau_portes import (
    clore,
    dossier_d_essai,
    entete,
    profil,
    sortie_valide,
)

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

# (étape, porte, le champ retiré de la sortie au second passage)
CARTES = [
    (2, "P1", "destination"),
    (7, "P4", "jalons"),
    (9, "P6", "estimation_courante"),
]


def _manques_du_message(message: str, titre: str) -> list[str]:
    """Les lignes « - … » du bloc du message qui commence par `titre`."""
    for bloc in message.split("\n\n"):
        lignes = bloc.splitlines()
        if lignes and lignes[0].startswith(titre):
            return [ligne for ligne in lignes[1:] if ligne.startswith("- ")]
    raise AssertionError(f"aucun bloc « {titre} » dans le message : {message!r}")


def test_porte_qui_retient_trois_cartes(espace):
    """A6-6 : à chaque refus, un commentaire d'auteur `portes.carte.auteur` dont la première
    ligne commence par « Porte Px (étape N) » et dont chaque ligne suivante est un manque, au
    plus `portes.carte.lignes_max` ; le dernier commentaire donne les manques du dernier refus,
    et le message de blocage porte la même porte et les mêmes manques."""
    profil(espace, "controleur")
    travail = dossier_d_essai(espace)
    auteur = lire(espace.reglages, "portes.carte.auteur")
    lignes_max = int(lire(espace.reglages, "portes.carte.lignes_max"))
    for etape, porte, champ in CARTES:
        tid = f"t_e{etape}"
        titre = f"Porte {porte} (étape {etape})"
        kh.carte(espace.db, tid, entete(etape))
        premier = clore(espace, tid)
        assert premier is not None and premier["action"] == "block"
        donnees = copie(sortie_valide(etape, travail))
        del donnees[champ]
        donnees["tour"] = 2  # un refus compte un tour
        sortie = ecrire_md(travail / f"sortie-{etape}.md", donnees)
        second = clore(espace, tid, sortie)
        assert second is not None and second["action"] == "block"
        commentaires = kh.commentaires(espace.db, tid)
        assert len(commentaires) == 2, commentaires
        for (qui, texte), verdict in zip(commentaires, (premier, second), strict=True):
            assert qui == auteur
            lignes = texte.splitlines()
            assert lignes[0].startswith(titre), lignes[0]
            assert 1 <= len(lignes) - 1 <= lignes_max
            assert lignes[1:] == _manques_du_message(verdict["message"], titre)
        dernier = commentaires[-1][1]
        assert f"- champ absent : {champ}" in dernier.splitlines()
        assert "sortie absente" not in dernier
        assert "sortie absente" in commentaires[0][1]


def test_porte_qui_retient_carte_hors_patron_sans_commentaire(espace):
    """A6-6 : une carte hors patron ne reçoit aucun commentaire."""
    kh.carte(espace.db, "t_libre", "Une carte ordinaire, sans en-tête.\n")
    assert clore(espace, "t_libre") is None
    assert kh.commentaires(espace.db, "t_libre") == []

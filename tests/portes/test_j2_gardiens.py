"""J2, paquet A6 : les gardiens des portes (A6-13, R94).

Critères : `[source privée]` de la campagne. La table des gardiens vient de
`patron.gardiens` : P4 et P7, `controleur` ; P8, `monarque`. Le crochet `pre_tool_call` refuse
`kanban_complete` d'une carte qui tient P4 ou P7 quand le profil qui appelle n'est pas le
gardien nommé, et celle d'une carte qui tient P8, quel que soit le profil. Les sorties sont
entières et au tour 1 : seul le gardien peut retenir la carte. Le profil qui appelle est celui
de l'adaptateur (`profil()`), posé aussi en `HERMES_PROFILE` dans la séance.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron import contrats
from patron.exemples import ecrire_md

from . import kanban_hermes as kh
from .test_j2_tableau_portes import (
    DOC,
    clore,
    dossier_d_essai,
    entete,
    plat,
    profil,
    sections,
    sortie_valide,
)

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")


def _carte_entiere(espace, porte: str, tid: str = "t_g"):
    """Une carte de l'étape de la porte, et sa sortie entière au tour 1."""
    etape = contrats.porte(porte)["etape"]
    travail = dossier_d_essai(espace)
    kh.carte(espace.db, tid, entete(etape))
    return ecrire_md(travail / f"sortie-{porte}.md", sortie_valide(etape, travail))


def _refus_du_gardien(
    espace, verdict, porte: str, gardien: str, qui: str, tid: str = "t_g"
):
    assert verdict is not None and verdict["action"] == "block"
    message = verdict["message"]
    assert porte in message and gardien in plat(message) and qui in message, message
    assert (
        "champ absent" not in message
    )  # la sortie est entière : seul le gardien retient
    assert kh.commentaires(espace.db, tid), "le refus ne s'est pas inscrit sur la carte"
    assert any(
        (ligne.get("carte"), ligne.get("type"), ligne.get("statut"))
        == (tid, "porte", "bloque")
        for ligne in espace.flux()
    ), "le refus n'est pas allé au flux"


@pytest.mark.parametrize("porte", ["P4", "P7"])
def test_gardien_refuse_un_autre_profil_que_controleur(espace, porte: str):
    """A6-13 : `kanban_complete` d'une carte de P4 ou P7 par un autre profil que `controleur` est
    refusé ; le refus nomme la porte, le gardien attendu et le profil qui appelle, s'inscrit sur
    la carte et va au flux."""
    sortie = _carte_entiere(espace, porte)
    profil(espace, "redacteur-essai")
    verdict = clore(espace, "t_g", sortie)
    _refus_du_gardien(espace, verdict, porte, "controleur", "redacteur-essai")


@pytest.mark.parametrize(
    "qui", ["redacteur-essai", "controleur", "monarque", "default"]
)
def test_gardien_p8_refuse_tout_profil(espace, qui: str):
    """A6-13 : `kanban_complete` d'une carte de P8 est refusé quel que soit le profil : un appel
    d'outil vient toujours d'un agent, jamais du Monarque."""
    sortie = _carte_entiere(espace, "P8")
    profil(espace, qui)
    verdict = clore(espace, "t_g", sortie)
    _refus_du_gardien(espace, verdict, "P8", "monarque", qui)


@pytest.mark.parametrize("porte", ["P4", "P7"])
def test_gardien_controleur_passe(espace, porte: str):
    """A6-13 : par le gardien nommé, `controleur`, P4 et P7 passent."""
    sortie = _carte_entiere(espace, porte)
    profil(espace, "controleur")
    assert clore(espace, "t_g", sortie) is None


def test_doc_de_la_table_des_gardiens():
    """A6-13 : docs/portes.md porte la table des gardiens dans « Le tableau des portes » et dit
    la limite de P8, dont l'auteur se nomme dans B1."""
    section = sections(DOC.read_text(encoding="utf-8")).get("Le tableau des portes")
    assert section is not None, "« ## Le tableau des portes » absent de docs/portes.md"
    tableau = plat(section)
    for mot in ("p4", "p7", "p8", "controleur", "monarque", "b1"):
        assert mot in tableau, f"« {mot} » absent de « Le tableau des portes »"

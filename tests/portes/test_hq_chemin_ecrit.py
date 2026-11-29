"""A13 (HQ-2, HQ-11, HQ-12) : le bloquant du Contrôleur neuf de HQ, devenu test d'acceptation.

Écrit par le pilote de la campagne le 14/11/2026, d'après la preuve exécutable du rapport
`[source privée]` (bloquant 1). Une source durable, hors de l'espace
jetable, citée par un chemin écrit au travers de cet espace (« .. » ou un lien posé dans
l'espace) : la porte juge le chemin résolu, l'observateur relit le chemin écrit après
l'effacement. HQ-2 et HQ-12 veulent, pour toute clôture que la porte accepte, zéro manque après
la clôture. Deux issues sont donc permises : la porte refuse, en nommant le chemin cité ; ou elle
accepte, et l'observateur ne relève aucun manque. La source citée par son chemin réel reste
acceptée sans être jointe (le témoin).
"""

from __future__ import annotations

import os
import shutil

import pytest

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.cloture import juger
from patron.exemples import ecrire_md
from portes.conftest import espace  # noqa: F401
from portes.test_hq_sortie_jointe import carte_avec_espace, entete, impossible

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

TID = "t_hq"
FORMES = ["absolue-reelle", "relative-par-dot-dot", "par-lien"]


def _cloture(espace, forme):  # noqa: F811
    dossier = carte_avec_espace(espace, TID, "scratch")
    durable = espace.racine / "durable"
    durable.mkdir()
    (durable / "releve.md").write_text("# Les faits\n", encoding="utf-8")
    if forme == "absolue-reelle":
        cite = str(durable / "releve.md")
    elif forme == "relative-par-dot-dot":
        cite = os.path.relpath(durable / "releve.md", dossier)
    else:
        (dossier / "depot").symlink_to(durable)
        cite = "depot/releve.md"
    donnees = impossible()
    donnees["sources"] = ["carte de la demande", cite]
    sortie = ecrire_md(dossier / "impossible.md", donnees)
    args = {
        "task_id": TID,
        "summary": "impossible, voici pourquoi",
        "artifacts": [str(sortie)],
        "metadata": {"patron": {"sortie": str(sortie)}},
    }
    return dossier, sortie, cite, espace.appeler("kanban_complete", args)


def _apres_cloture(espace, dossier, sortie):  # noqa: F811
    """L'état d'après la clôture, comme A5 : la sortie copiée parmi les pièces jointes, l'espace
    effacé, `metadata.artifacts` réécrit ; le jugement de l'observateur."""
    pieces = espace.hermes.racine / "kanban" / "attachments" / TID
    pieces.mkdir(parents=True)
    copie = pieces / sortie.name
    shutil.copyfile(sortie, copie)
    shutil.rmtree(dossier)
    meta = {"patron": {"sortie": str(sortie)}, "artifacts": [str(copie.resolve())]}
    carte = K.Carte(id=TID, titre="x", corps=entete(), assigne="default", statut="done")
    run = K.Run(
        id=1,
        carte=TID,
        profil="default",
        outcome="completed",
        fin=1,
        metadata=meta,
        pris=True,
    )
    return juger(carte, run, {}, espace.reglages).manques


@pytest.mark.parametrize("forme", FORMES)
def test_a13_cloture_acceptee_donne_zero_manque_ou_refus_qui_nomme(espace, forme):  # noqa: F811
    dossier, sortie, cite, verdict = _cloture(espace, forme)
    if verdict is not None:
        assert verdict["action"] == "block", verdict
        assert os.path.basename(cite) in verdict["message"], verdict["message"]
        return
    assert _apres_cloture(espace, dossier, sortie) == ()


def test_a13_la_source_citee_par_son_chemin_reel_reste_acceptee(espace):  # noqa: F811
    """Le témoin : une source durable citée par son chemin réel n'a pas à être jointe."""
    dossier, sortie, _, verdict = _cloture(espace, "absolue-reelle")
    assert verdict is None, verdict
    assert _apres_cloture(espace, dossier, sortie) == ()

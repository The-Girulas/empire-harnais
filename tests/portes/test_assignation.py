"""Toute assignation passe par le garde (A4, Q48) : `verifier_carte(board, assigne)`.

Les trois outils qui assignent une carte dans Hermes v0.22.5 :
- `kanban_create` : `assignee` (tools/kanban_tools_schemas.py:395-530) ;
- `kanban_request_review` : `reviewer`, ou, sans lui, le relecteur du dernier
  `changes_requested` (`_prior_reviewer`, hermes_cli/kanban_db.py:3316-3325, 3384-3398) ;
- `kanban_request_changes` : l'exécutant du dernier `review_requested` (3436-3440, 3448-3456).
Le board d'un worker est épinglé (`_board_path`, kanban_db.py:538-559) : HERMES_KANBAN_BOARD.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import kanban_hermes as kh


def _journal_garde(espace) -> list[dict]:
    chemin = Path(espace.reglages["garde"]["journal"])
    return [json.loads(x) for x in chemin.read_text(encoding="utf-8").splitlines()]


def test_carte_de_production_vers_un_profil_d_essai_refusee(espace):
    verdict = espace.appeler(
        "kanban_create",
        {"title": "t", "assignee": "chasseur-essai", "board": "default"},
    )
    assert verdict["action"] == "block"
    assert (
        "Porte garde" in verdict["message"]
        and "profil d'essai (Q48)" in verdict["message"]
    )
    (ligne,) = espace.flux()
    assert (ligne["porte"], ligne["outil"], ligne["statut"]) == (
        "garde",
        "kanban_create",
        "bloque",
    )
    assert _journal_garde(espace)[-1]["verdict"] == "refuse"


def test_carte_d_essai_vers_un_profil_d_essai_permise(espace):
    args = {"title": "t", "assignee": "chasseur-essai", "board": "chantier"}
    assert espace.appeler("kanban_create", args) is None


def test_carte_de_production_vers_un_profil_gare_refusee(espace):
    gare = espace.racine / "hermes" / "profiles" / "poste"
    gare.mkdir(parents=True)
    (gare / "gateway.parked").write_text("", encoding="utf-8")
    verdict = espace.appeler(
        "kanban_create", {"title": "t", "assignee": "poste", "board": "default"}
    )
    assert "garé" in verdict["message"]


def test_dans_un_worker_le_board_epingle_prime(worker):
    args = {"title": "t", "assignee": "chasseur-essai", "board": "chantier"}
    verdict = worker.appeler("kanban_create", args)
    assert verdict["action"] == "block"
    # La porte s'inscrit sur la carte du worker qui a tenté l'assignation.
    assert kh.commentaires(worker.db, "t_w1")


def test_relecteur_d_essai_sur_une_carte_de_production(espace):
    kh.carte(espace.db, "t_r", "Carte ordinaire.\n")
    args = {
        "task_id": "t_r",
        "summary": "x",
        "reviewer": "relecteur-essai",
        "board": "default",
    }
    verdict = espace.appeler("kanban_request_review", args)
    assert "Porte garde" in verdict["message"]


def test_sans_reviewer_le_relecteur_precedent_est_juge(espace):
    kh.carte(espace.db, "t_r", "Carte ordinaire.\n")
    kh.evenement(
        espace.db,
        "t_r",
        "changes_requested",
        {
            "reason": "r",
            "implementer": "a",
            "reviewer": "relecteur-essai",
            "status": "ready",
        },
    )
    args = {"task_id": "t_r", "summary": "x", "board": "default"}
    assert "relecteur-essai" in espace.appeler("kanban_request_review", args)["message"]


def test_sans_reviewer_ni_precedent_rien_n_est_assigne(espace):
    kh.carte(espace.db, "t_r", "Carte ordinaire.\n")
    assert (
        espace.appeler("kanban_request_review", {"task_id": "t_r", "summary": "x"})
        is None
    )


def test_changements_demandes_vers_un_executant_d_essai(espace):
    kh.carte(espace.db, "t_r", "Carte ordinaire.\n")
    kh.evenement(
        espace.db,
        "t_r",
        "review_requested",
        {"summary": "s", "implementer": "redacteur-essai", "reviewer": "controleur"},
    )
    args = {"task_id": "t_r", "reason": "à reprendre", "board": "default"}
    verdict = espace.appeler("kanban_request_changes", args)
    assert "redacteur-essai" in verdict["message"]


def test_board_implicite_refuse_hors_worker(espace):
    """La règle de la cible explicite du garde (EX-269) : sans board nommé, refus."""
    verdict = espace.appeler("kanban_create", {"title": "t", "assignee": "juriste"})
    assert "board implicite" in verdict["message"]

"""L'espace de travail d'une carte n'est pas la base du Tableau (W1b, manque 4 du second Contrôleur).

Défaut antérieur à W1, confirmé par le Contrôleur : la porte refusait toute écriture faite au
terminal sous `<racine>/kanban/`, donc dans l'espace de travail de chaque carte. Hermes range
les espaces jetables sous `<racine>/kanban/workspaces/<carte>` pour `default` et sous
`<racine>/kanban/boards/<slug>/workspaces/<carte>` pour les autres boards
(hermes_cli/kanban_db.py:568-571, 539-560 ; hermes_cli/kanban_db_workspace.py:801-802). Il dit
lui-même qu'un tel espace est un descendant strict de ces racines, et que `<racine>/kanban`,
`logs` et `boards/<slug>` portent sa base et ses métadonnées (`_is_managed_scratch_path`,
hermes_cli/kanban_db_workspace.py:346-358).

Le reste de `<racine>/kanban/` reste la base : `current` (le board courant, kanban_db.py:417-419),
`board.json`, la racine des espaces elle-même, et tout lien qui y mène.
"""

from __future__ import annotations

from pathlib import Path

import pytest


def _dans_l_espace(worker, *parties: str) -> Path:
    """La séance du worker se place dans l'espace de sa carte (`bind_worker_context`,
    gateway/session_kanban.py:155-206)."""
    racine = Path(worker.reglages["chemins"]["hermes"])
    espace = racine.joinpath("kanban", *parties)
    espace.mkdir(parents=True, exist_ok=True)
    (racine / "kanban" / "boards" / "chantier").mkdir(parents=True, exist_ok=True)
    worker.hermes.cwd = str(espace)
    worker.environ["HERMES_KANBAN_WORKSPACE"] = str(espace)
    return espace


def _refuse(verdict: dict | None) -> bool:
    return verdict is not None and "Porte tableau" in verdict["message"]


ECRITURES = [
    "echo bonjour > notes.md",
    "mkdir -p sorties && touch sorties/a.txt",
    "printf x >> journal.txt && cp journal.txt copie.txt",
    "rm -f notes.md",
    "git init -q depot",
]


@pytest.mark.parametrize("commande", ECRITURES)
def test_une_ecriture_dans_l_espace_d_une_carte_de_default_passe(worker, commande):
    _dans_l_espace(worker, "workspaces", "t_w1")
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_une_ecriture_dans_l_espace_d_une_carte_d_un_autre_board_passe(worker):
    _dans_l_espace(worker, "boards", "chantier", "workspaces", "t_x")
    assert worker.appeler("terminal", {"command": "echo x > notes.md"}) is None


def test_un_chemin_absolu_dans_l_espace_passe(worker):
    espace = _dans_l_espace(worker, "workspaces", "t_w1")
    commande = f"echo x > {espace}/rapport.md"
    assert worker.appeler("terminal", {"command": commande}) is None


BASE = [
    "echo chantier > ../../current",
    "rm -rf ../../workspaces",
    "rm -rf ../../workspaces/*",
    "echo '{}' > ../../boards/chantier/board.json",
    "touch ../../boards/chantier/kanban.db",
    "echo x > kanban.db",
    "echo x > ../t_w1/../../current",
    # Un lien posé dans la même commande, puis écrit : il mène à la base.
    "ln -s ../../current lien && echo chantier > lien",
    "ln ../../current dur && echo chantier > dur",
]


@pytest.mark.parametrize("commande", BASE)
def test_la_base_reste_refusee_depuis_l_espace(worker, commande):
    _dans_l_espace(worker, "workspaces", "t_w1")
    assert _refuse(worker.appeler("terminal", {"command": commande})), commande


def test_un_lien_deja_pose_vers_la_base_est_suivi(worker):
    espace = _dans_l_espace(worker, "workspaces", "t_w1")
    courant = espace.parents[1] / "current"
    courant.write_text("default\n", encoding="utf-8")
    (espace / "lien").symlink_to(courant)
    assert _refuse(worker.appeler("terminal", {"command": "echo chantier > lien"}))


def test_un_lien_dur_deja_pose_vers_la_base_est_refuse(worker):
    espace = _dans_l_espace(worker, "workspaces", "t_w1")
    courant = espace.parents[1] / "current"
    courant.write_text("default\n", encoding="utf-8")
    (espace / "dur").hardlink_to(courant)
    assert _refuse(worker.appeler("terminal", {"command": "echo chantier > dur"}))


def test_hors_d_un_espace_la_racine_du_tableau_reste_refusee(worker):
    _dans_l_espace(worker, "autre", "t_w1")
    assert _refuse(worker.appeler("terminal", {"command": "echo x > notes.md"}))

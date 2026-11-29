"""La fin d'un board archivé : les événements écrits entre le dernier passage et l'archivage
arrivent au flux (R23 ; la démonstration du 29/10 a perdu l'archivage de t_d7039dec, le board
`chantier` étant retiré deux secondes après).

`hermes kanban boards rm <slug>` déplace le dossier du board sous
`kanban/boards/_archived/<slug>-<horodatage>/` et laisse au chemin d'origine une pierre tombale
`board.json` sans base (hermes_cli/kanban_db_boards.py:146-192). Les essais refont ce geste sur
un board synthétique au schéma de Hermes ; le vrai geste est joué par le vrai Hermes dans
tests/observateur/test_tic_reel.py."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from empire_harnais.flux.kanban import synchroniser

from .conftest import lignes_du_flux
from .kanban_synthetique import T0, base_synthetique


def board_refonte(reglages) -> Path:
    dossier = Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / "chantier"
    dossier.mkdir(parents=True)
    base_synthetique(dossier / "kanban.db")
    return dossier


def ajouter(db: Path, carte: str, sorte: str, quand: int) -> None:
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES (?, ?, ?)",
        (carte, sorte, quand),
    )
    con.commit()
    con.close()


def archiver(dossier: Path, horodatage: int = 1793268713) -> Path:
    """Le geste de remove_board(archive=True) : déplacer, puis la pierre tombale."""
    cible = dossier.parent / "_archived" / f"{dossier.name}-{horodatage}"
    cible.parent.mkdir(parents=True, exist_ok=True)
    dossier.rename(cible)
    dossier.mkdir()
    (dossier / "board.json").write_text(
        json.dumps({"slug": dossier.name, "archived": True}), encoding="utf-8"
    )
    return cible


def statuts(reglages, board="chantier") -> list[str]:
    return [x["statut"] for x in lignes_du_flux(reglages) if x["board"] == board]


def test_l_archivage_d_une_carte_juste_avant_le_board_arrive_au_flux(reglages):
    dossier = board_refonte(reglages)
    synchroniser(reglages, board="chantier")
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archive = archiver(dossier)
    (rapport,) = synchroniser(reglages, board="chantier")
    assert statuts(reglages)[-1] == "archivee"
    assert rapport.anomalie is None and rapport.archive == str(archive / "kanban.db")


def test_le_board_archive_est_fini_sans_etre_nomme(reglages, board_synthetique):
    """Sans board nommé, la lecture finit aussi les boards dont le curseur vise une base partie."""
    dossier = board_refonte(reglages)
    synchroniser(reglages)
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archiver(dossier)
    rapports = synchroniser(reglages)
    assert [r.board for r in rapports] == ["default", "chantier"]
    assert statuts(reglages)[-1] == "archivee"


def test_une_fin_d_archive_ne_se_lit_qu_une_fois(reglages):
    dossier = board_refonte(reglages)
    synchroniser(reglages, board="chantier")
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archiver(dossier)
    synchroniser(reglages, board="chantier")
    avant = len(lignes_du_flux(reglages))
    for _ in range(2):
        (rapport,) = synchroniser(reglages, board="chantier")
        assert rapport.ecrits == 0 and rapport.anomalie is None
    synchroniser(reglages)
    assert len(lignes_du_flux(reglages)) == avant


def test_un_board_recree_au_meme_nom_est_lu_depuis_le_debut(reglages):
    """L'ancien board est fini dans son archive, puis le nouveau est lu en entier."""
    dossier = board_refonte(reglages)
    synchroniser(reglages, board="chantier")
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archiver(dossier)
    (dossier / "board.json").unlink()
    base_synthetique(dossier / "kanban.db")
    con = sqlite3.connect(dossier / "kanban.db")  # un board neuf : d'autres dates
    con.execute("UPDATE task_events SET created_at = created_at + 86400")
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages, board="chantier")
    vus = statuts(reglages)
    assert vus.count("archivee") == 1 and vus.count("creee") == 4
    assert rapport.anomalie is None and rapport.curseur == 10


def test_sans_archive_qui_corresponde_l_anomalie_reste_dite(reglages):
    dossier = board_refonte(reglages)
    synchroniser(reglages, board="chantier")
    (dossier / "kanban.db").unlink()
    (rapport,) = synchroniser(reglages, board="chantier")
    assert rapport.anomalie and "absente" in rapport.anomalie


def test_l_archive_d_un_autre_board_au_prefixe_commun_n_est_pas_prise(reglages):
    """`chantier` et `chantier-2` : le témoin du curseur départage les archives."""
    dossier = board_refonte(reglages)
    synchroniser(reglages, board="chantier")
    autre = dossier.parent / "_archived" / "chantier-2-1793268700"
    autre.mkdir(parents=True)
    con = sqlite3.connect(autre / "kanban.db")
    con.executescript(
        "CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, assignee TEXT,"
        " status TEXT NOT NULL, created_at INTEGER NOT NULL);"
        "CREATE TABLE task_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,"
        " profile TEXT, status TEXT NOT NULL, started_at INTEGER NOT NULL, ended_at INTEGER);"
        "CREATE TABLE task_events (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,"
        " run_id INTEGER, kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL);"
    )
    con.commit()
    con.close()
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archiver(dossier, horodatage=1793268799)
    (rapport,) = synchroniser(reglages, board="chantier")
    assert rapport.archive and "chantier-1793268799" in rapport.archive
    assert statuts(reglages)[-1] == "archivee"


def test_initialiser_place_le_curseur_sans_rien_ecrire(reglages, board_synthetique):
    """Première mise en service sur un board qui a déjà une histoire : rien n'est rejoué."""
    (rapport,) = synchroniser(reglages, initialiser=True)
    assert rapport.ecrits == 0 and rapport.curseur == 10
    assert lignes_du_flux(reglages) == []
    ajouter(board_synthetique, "t_b2", "unblocked", T0 + 700)
    (rapport,) = synchroniser(reglages)
    assert rapport.ecrits == 1 and lignes_du_flux(reglages)[-1]["statut"] == "debloquee"

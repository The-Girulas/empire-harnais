"""Limite (a) du rattrapage des archives, vue au contrôle de W2 : un board archivé avant que son
curseur ait un témoin (jamais lu, ou lu seulement vide) n'était jamais fini, car `boards_a_finir`
exige un témoin. Ses derniers états manquaient au flux.

Le correctif : un registre des archives connues, dans le dossier des curseurs. Une archive qui n'y
est pas, et que le témoin du curseur de son board ne désigne pas, n'a jamais été lue : elle est lue
en entier, une fois. Les archives présentes à la mise en service (registre absent, ou
`--initialiser`) sont connues d'office : rien d'ancien n'est rejoué.

Le nom du board se lit dans le nom du dossier d'archive, `<slug>-<horodatage>` ou
`<slug>-<horodatage>-<n>` pour un double archivage dans la même seconde
(hermes_cli/kanban_db_boards.py:169-177)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from empire_harnais.flux.kanban import finir_les_archives, synchroniser

from .conftest import lignes_du_flux
from .kanban_synthetique import SCHEMA_KANBAN, T0, base_synthetique
from .test_archives import ajouter, archiver, board_refonte, statuts


def board_vide(reglages, nom: str = "chantier") -> Path:
    """Un board au schéma de Hermes, sans aucun événement (un board neuf, sans carte)."""
    dossier = Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / nom
    dossier.mkdir(parents=True)
    con = sqlite3.connect(dossier / "kanban.db")
    con.executescript(SCHEMA_KANBAN)
    con.commit()
    con.close()
    return dossier


def board_nomme(reglages, nom: str) -> Path:
    dossier = Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / nom
    dossier.mkdir(parents=True)
    base_synthetique(dossier / "kanban.db")
    return dossier


def test_un_board_jamais_lu_puis_archive_arrive_au_flux(reglages, board_synthetique):
    """Créé, vécu et archivé entre deux tics : aucun curseur, et pourtant tout arrive."""
    synchroniser(
        reglages
    )  # mise en service : le registre est posé, chantier n'existe pas
    archiver(board_refonte(reglages))
    rapports = finir_les_archives(reglages)
    assert [r.board for r in rapports] == ["chantier"]
    assert rapports[0].archive and "chantier-1793268713" in rapports[0].archive
    vus = statuts(reglages)
    assert vus.count("creee") == 2 and "terminee" in vus


def test_un_board_lu_seulement_vide_puis_archive_arrive_au_flux(reglages):
    """Tiqué quand il était vide (curseur sans témoin), rempli puis archivé avant le tic suivant."""
    dossier = board_vide(reglages)
    synchroniser(reglages)
    ajouter(dossier / "kanban.db", "t_c3", "created", T0 + 600)
    ajouter(dossier / "kanban.db", "t_c3", "archived", T0 + 660)
    archiver(dossier)
    (rapport,) = finir_les_archives(reglages)
    assert rapport.anomalie is None and rapport.ecrits == 2
    assert statuts(reglages) == ["creee", "archivee"]


def test_les_archives_d_avant_la_mise_en_service_ne_sont_pas_rejouees(
    reglages, board_synthetique
):
    archiver(board_refonte(reglages), horodatage=1793185972)  # une archive ancienne
    synchroniser(reglages, initialiser=True)
    assert finir_les_archives(reglages) == []
    assert lignes_du_flux(reglages) == []


def test_sans_registre_le_premier_passage_ne_rejoue_rien(reglages, board_synthetique):
    """Le premier passage sans `--initialiser` pose le registre avec les archives présentes."""
    archiver(board_refonte(reglages), horodatage=1793185972)
    assert finir_les_archives(reglages) == []
    assert statuts(reglages) == []
    archiver(board_nomme(reglages, "essai"), horodatage=1793268800)  # après : lue
    assert [r.board for r in finir_les_archives(reglages)] == ["essai"]


def test_une_archive_inconnue_ne_se_lit_qu_une_fois(reglages, board_synthetique):
    synchroniser(reglages)
    archiver(board_refonte(reglages))
    finir_les_archives(reglages)
    avant = len(lignes_du_flux(reglages))
    assert finir_les_archives(reglages) == []
    synchroniser(reglages)
    assert len(lignes_du_flux(reglages)) == avant


def test_le_nom_du_board_se_lit_dans_le_nom_de_l_archive(reglages, board_synthetique):
    """`chantier-2` n'est pas `chantier` ; un double archivage dans la même seconde porte `-1`."""
    synchroniser(reglages)
    archiver(board_nomme(reglages, "chantier-2"), horodatage=1793268700)
    dossier = board_refonte(reglages)
    cible = dossier.parent / "_archived" / "chantier-1793268700-1"
    dossier.rename(cible)
    rapports = finir_les_archives(reglages)
    assert sorted(r.board for r in rapports) == ["chantier", "chantier-2"]
    boards = {x["board"] for x in lignes_du_flux(reglages) if x["board"] != "default"}
    assert boards == {"chantier", "chantier-2"}


def test_une_archive_d_un_board_hors_liste_n_est_pas_lue(reglages, board_synthetique):
    reglages["flux"]["kanban"]["boards"] = ["default"]
    synchroniser(reglages)
    archiver(board_refonte(reglages))
    assert finir_les_archives(reglages) == []
    assert statuts(reglages) == []


def test_un_board_fini_par_son_temoin_n_est_pas_relu_comme_inconnu(reglages):
    """Le chemin du témoin (curseur tenu) et celui des inconnues ne lisent pas deux fois."""
    dossier = board_refonte(reglages)
    synchroniser(reglages)
    ajouter(dossier / "kanban.db", "t_a1", "archived", T0 + 600)
    archiver(dossier)
    rapports = finir_les_archives(reglages)
    assert len(rapports) == 1
    assert statuts(reglages).count("archivee") == 1
    assert finir_les_archives(reglages) == []


def test_l_ancienne_vie_d_un_board_recree_est_lue_si_elle_ne_l_a_jamais_ete(reglages):
    """Première vie archivée sans jamais être lue, seconde vie lue au même nom : le témoin du
    curseur est dans la seconde, la première est donc inconnue et lue en entier."""
    board_vide(reglages, "autre")
    synchroniser(reglages)  # registre posé
    dossier = board_refonte(reglages)
    archiver(dossier)
    (dossier / "board.json").unlink()
    base_synthetique(dossier / "kanban.db")
    con = sqlite3.connect(dossier / "kanban.db")  # une autre vie : d'autres dates
    con.execute("UPDATE task_events SET created_at = created_at + 86400")
    con.commit()
    con.close()
    synchroniser(reglages, board="chantier")
    (rapport,) = finir_les_archives(reglages)
    assert rapport.board == "chantier" and rapport.archive
    assert statuts(reglages).count("creee") == 4

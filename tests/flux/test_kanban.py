"""Lecture de task_events : un événement par changement d'état, sans doublon à la relecture."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

import pytest

from empire_harnais.flux.kanban import synchroniser

from . import sortes_hermes
from .conftest import lignes_du_flux, octets_du_flux
from .kanban_synthetique import T0, base_synthetique

def test_un_evenement_par_changement_d_etat(reglages, board_synthetique):
    (rapport,) = synchroniser(reglages)
    lignes = lignes_du_flux(reglages)
    assert [(ligne["carte"], ligne["statut"]) for ligne in lignes] == [
        ("t_a1", "creee"),
        ("t_a1", "en_attente"),
        ("t_a1", "prete"),
        ("t_a1", "prise"),
        ("t_a1", "terminee"),
        ("t_b2", "creee"),
        ("t_b2", "bloquee"),
        ("t_b2", "sorte_future"),
    ]
    assert all(
        ligne["type"] == "carte" and ligne["source"] == "task_events"
        for ligne in lignes
    )
    assert all(ligne["board"] == "default" for ligne in lignes)
    assert rapport.ecrits == 8 and rapport.ignores == {"spawned": 1, "heartbeat": 1}
    assert rapport.inconnus == {"sorte_future": 1} and rapport.curseur == 10


def test_une_prise_refusee_est_un_changement_d_etat(reglages, board_synthetique):
    """claim_task remet la carte de ready à todo avant d'écrire claim_rejected
    (hermes_cli/kanban_db.py:2187-2191) : une ligne, sans run, profil de l'assigné."""
    synchroniser(reglages)
    lignes = lignes_du_flux(reglages)
    refus = lignes[1]
    assert refus["statut"] == "en_attente" and refus["carte"] == "t_a1"
    assert refus["profil"] == "juriste" and "duree_ms" not in refus
    assert [ligne["statut"] for ligne in lignes].count("en_attente") == 1


def test_profil_duree_et_horodatage(reglages, board_synthetique):
    synchroniser(reglages)
    lignes = lignes_du_flux(reglages)
    termine = next(ligne for ligne in lignes if ligne["statut"] == "terminee")
    assert termine["profil"] == "juriste" and termine["duree_ms"] == 60000
    assert "duree_ms" not in next(
        ligne for ligne in lignes if ligne["statut"] == "prise"
    )
    assert lignes[-1]["profil"] == "chasseur"
    assert lignes[0]["ts"].startswith("2026-10-2")


def test_aucun_contenu_de_charge_utile_ne_passe(reglages, board_synthetique):
    synchroniser(reglages)
    brut = octets_du_flux(reglages).decode("utf-8")
    for interdit in (
        "CONTENU",
        "titre secret",
        "needs_input",
        "summary",
        "parents_not_done",
    ):
        assert interdit not in brut


def test_la_relecture_n_ecrit_rien_de_plus(reglages, board_synthetique):
    synchroniser(reglages)
    avant = octets_du_flux(reglages)
    (rapport,) = synchroniser(reglages)
    assert rapport.ecrits == 0 and octets_du_flux(reglages) == avant


def test_un_nouvel_evenement_seul_est_lu(reglages, board_synthetique):
    synchroniser(reglages)
    con = sqlite3.connect(board_synthetique)
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES ('t_b2', 'unblocked', ?)",
        (T0 + 200,),
    )
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages)
    assert rapport.ecrits == 1 and lignes_du_flux(reglages)[-1]["statut"] == "debloquee"


@pytest.mark.parametrize(
    "sorte",
    [
        # kanban_db.py:2758-2768 (cartes fantômes) et 2799-2807 (résultat vide) : Hermes refuse
        # la clôture sans toucher l'état de la carte. Décision du pilote : au flux (R02, R60).
        "completion_blocked_empty_result",
        "completion_blocked_hallucination",
    ],
)
def test_un_refus_de_cloture_va_au_flux(reglages, board_synthetique, sorte):
    synchroniser(reglages)
    con = sqlite3.connect(board_synthetique)
    con.execute(
        "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?, 1, ?, ?, ?)",
        ("t_a1", sorte, json.dumps({"summary_preview": "CONTENU-APERCU"}), T0 + 65),
    )
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages)
    derniere = lignes_du_flux(reglages)[-1]
    assert rapport.ecrits == 1 and rapport.inconnus == {}
    assert (derniere["carte"], derniere["statut"]) == ("t_a1", "cloture_refusee")
    assert "CONTENU" not in octets_du_flux(reglages).decode("utf-8")


def test_le_reglage_des_etats_change_le_comportement(reglages, board_synthetique):
    reglages["flux"]["kanban"]["ignores"].append("sorte_future")
    reglages["flux"]["kanban"]["etats"]["heartbeat"] = "battement"
    reglages["flux"]["kanban"]["ignores"].remove("heartbeat")
    synchroniser(reglages)
    statuts = [ligne["statut"] for ligne in lignes_du_flux(reglages)]
    assert "battement" in statuts and "sorte_future" not in statuts


def test_les_boards_nommes_sont_trouves(reglages, board_synthetique):
    autre = Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / "chantier"
    autre.mkdir(parents=True)
    base_synthetique(autre / "kanban.db")
    (Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / "_archived").mkdir()
    rapports = synchroniser(reglages)
    assert [r.board for r in rapports] == ["default", "chantier"]
    assert {ligne["board"] for ligne in lignes_du_flux(reglages)} == {
        "default",
        "chantier",
    }


def copie_lecture_seule(source: Path, dossier: Path) -> Path:
    """Copie des fichiers dans /tmp avant toute ouverture par sqlite : l'original n'est
    jamais ouvert par sqlite, pas même en `ro` (qui peut toucher son -shm). Le -wal est
    copié avec la base ; le -shm ne l'est pas, sqlite le reconstruit depuis le -wal."""
    cible = dossier / "kanban.db"
    shutil.copyfile(source, cible)
    wal = source.with_name(source.name + "-wal")
    if wal.is_file():
        shutil.copyfile(wal, cible.with_name(cible.name + "-wal"))
    con = sqlite3.connect(cible)
    try:
        assert con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    finally:
        con.close()
    return cible


KANBAN_REEL = Path(os.path.expanduser("~/.hermes/kanban.db"))


@pytest.mark.skipif(
    not KANBAN_REEL.is_file(), reason="pas de kanban.db de production sur cette machine"
)
def test_sur_une_copie_du_vrai_kanban_dans_tmp(reglages):
    dossier = Path(tempfile.mkdtemp(prefix="empire-flux-", dir="/tmp"))
    try:
        copie = copie_lecture_seule(KANBAN_REEL, dossier)
        empreinte = hashlib.sha256(copie.read_bytes()).hexdigest()
        con = sqlite3.connect(f"file:{copie}?mode=ro", uri=True)
        sortes = dict(
            con.execute(
                "SELECT kind, count(*) FROM task_events GROUP BY kind"
            ).fetchall()
        )
        resumes = [
            r[0]
            for r in con.execute(
                "SELECT summary FROM task_runs WHERE summary IS NOT NULL"
            )
        ]
        con.close()
        etats = reglages["flux"]["kanban"]["etats"]
        attendus = sum(n for sorte, n in sortes.items() if sorte in etats)
        ignores = set(reglages["flux"]["kanban"]["ignores"])
        attendus += sum(
            n
            for sorte, n in sortes.items()
            if sorte not in etats and sorte not in ignores
        )

        (rapport,) = synchroniser(reglages, db=copie, board="default")
        lignes = lignes_du_flux(reglages)
        assert rapport.ecrits == attendus == len(lignes) > 0
        (rapport2,) = synchroniser(reglages, db=copie, board="default")
        assert rapport2.ecrits == 0 and len(lignes_du_flux(reglages)) == attendus
        assert hashlib.sha256(copie.read_bytes()).hexdigest() == empreinte
        brut = octets_du_flux(reglages).decode("utf-8")
        assert all(r[:40] not in brut for r in resumes if len(r) > 20)
    finally:
        shutil.rmtree(dossier)


def test_une_ligne_refusee_est_comptee_et_ne_bloque_pas_la_suite(
    reglages, board_synthetique
):
    con = sqlite3.connect(board_synthetique)
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES ('t avec espace', 'created', ?)",
        (T0 + 300,),
    )
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES ('t_c3', 'created', ?)",
        (T0 + 301,),
    )
    con.commit()
    con.close()
    (rapport,) = synchroniser(reglages)
    assert rapport.refuses == 1 and rapport.ecrits == 9 and rapport.curseur == 12
    assert lignes_du_flux(reglages)[-1]["carte"] == "t_c3"


RACINE_HERMES = Path.home() / ".hermes" / "hermes-agent"


@pytest.mark.skipif(
    not (RACINE_HERMES / "hermes_cli" / "kanban_db.py").is_file(),
    reason="Hermes installé absent sur cette machine",
)
def test_chaque_sorte_ecrite_par_hermes_est_classee(reglages):
    """Relevé par AST de toutes les écritures de task_events du code installé (sortes_hermes.py) :
    chaque sorte est dans etats ou dans ignores, et aucune sorte ignorée ne suit, dans sa
    transaction, un UPDATE tasks SET status que ne porte aucun événement d'état."""
    code = sortes_hermes.Code(RACINE_HERMES)
    ecritures, non_resolues = code.ecritures()
    assert non_resolues == []
    sortes = set().union(*(e.sortes for e in ecritures))
    assert {"claim_rejected", "created", "heartbeat", "imported"} <= sortes
    etats = set(reglages["flux"]["kanban"]["etats"])
    ignores = set(reglages["flux"]["kanban"]["ignores"])
    assert etats & ignores == set()
    assert sorted(sortes - etats - ignores) == []
    assert (
        sortes_hermes.ignorees_apres_un_changement(code, ecritures, etats, ignores)
        == []
    )

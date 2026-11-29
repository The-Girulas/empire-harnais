"""Le lecteur du Tableau tourne seul, au tic du dispatcher de Hermes (W2, R23, R60).

La voie native retenue est le crochet de plugin `on_kanban_dispatch_tick` : Hermes l'appelle une
fois par board et par tic de `dispatch_once`, après avoir rendu le verrou du dispatcher
(hermes_cli/kanban_db_dispatch.py:2020-2037 ; hermes_cli/kanban_db.py:242-273). Sa charge :
`board`, `profile_name`, `dry_run`, `outcome`, `result` (hermes_cli/plugins.py:162-187).
Ici, la charge a cette forme ; le vrai dispatcher l'émet dans tests/observateur/test_tic_reel.py.
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from empire_harnais.flux.crochets import Observateur
from empire_harnais.flux.tic import Tic

from .conftest import lignes_du_flux
from .kanban_synthetique import T0, base_synthetique


def charge_du_tic(board: str | None = "default", dry_run: bool = False) -> dict:
    """La charge de `_fire_dispatch_tick_hook` (hermes_cli/kanban_db.py:262-271) ; `result`
    est un DispatchResult, jamais lu par le tic (il porte des chemins d'espaces de travail)."""
    return {
        "board": board,
        "profile_name": "default",
        "dry_run": dry_run,
        "outcome": "idle",
        "result": object(),
    }


@pytest.fixture
def tic(reglages) -> Tic:
    reglages["flux"]["tic"] = {
        **reglages["flux"]["tic"],
        "fond": False,
        "observateur": False,
    }
    return Tic(reglages)


def test_un_tic_ecrit_les_changements_d_etat_du_board(tic, reglages, board_synthetique):
    tic(**charge_du_tic())
    statuts = [ligne["statut"] for ligne in lignes_du_flux(reglages)]
    assert statuts[:5] == ["creee", "en_attente", "prete", "prise", "terminee"]
    assert all(ligne["source"] == "task_events" for ligne in lignes_du_flux(reglages))


def test_un_second_tic_n_ecrit_que_le_neuf(tic, reglages, board_synthetique):
    tic(**charge_du_tic())
    avant = len(lignes_du_flux(reglages))
    tic(**charge_du_tic())
    assert len(lignes_du_flux(reglages)) == avant
    con = sqlite3.connect(board_synthetique)
    con.execute(
        "INSERT INTO task_events (task_id, kind, created_at) VALUES ('t_a1', 'archived', ?)",
        (T0 + 500,),
    )
    con.commit()
    con.close()
    tic(**charge_du_tic())
    assert lignes_du_flux(reglages)[-1]["statut"] == "archivee"
    assert len(lignes_du_flux(reglages)) == avant + 1


def test_un_tic_a_blanc_n_ecrit_rien(tic, reglages, board_synthetique):
    """`hermes kanban dispatch --dry-run` émet aussi le tic (dry_run vrai) : rien n'est écrit."""
    tic(**charge_du_tic(dry_run=True))
    assert lignes_du_flux(reglages) == []


def test_le_board_absent_de_la_charge_est_default(tic, reglages, board_synthetique):
    tic(**charge_du_tic(board=None))
    assert {ligne["board"] for ligne in lignes_du_flux(reglages)} == {"default"}


def test_seul_le_board_du_tic_est_lu(tic, reglages, board_synthetique):
    autre = Path(reglages["chemins"]["hermes"]) / "kanban" / "boards" / "chantier"
    autre.mkdir(parents=True)
    base_synthetique(autre / "kanban.db")
    tic(**charge_du_tic(board="chantier"))
    assert {ligne["board"] for ligne in lignes_du_flux(reglages)} == {"chantier"}


def test_un_board_hors_de_la_liste_reglee_n_est_pas_lu(
    tic, reglages, board_synthetique
):
    reglages["flux"]["kanban"]["boards"] = ["chantier"]
    tic(**charge_du_tic())
    assert lignes_du_flux(reglages) == []


@pytest.mark.parametrize("board", ["../x", "a b", "-x", 3])
def test_un_nom_de_board_hors_forme_est_ignore(tic, reglages, board_synthetique, board):
    tic(**charge_du_tic(board=board))
    assert lignes_du_flux(reglages) == []


def test_le_reglage_actif_eteint_le_tic(tic, reglages, board_synthetique):
    reglages["flux"]["tic"]["actif"] = False
    tic(**charge_du_tic())
    assert lignes_du_flux(reglages) == []


def test_un_passage_en_cours_fait_sauter_le_tic_suivant(
    tic, reglages, board_synthetique
):
    """Un seul passage par board à la fois : un tic qui arrive pendant un passage est sauté, le
    suivant rattrape tout (curseur)."""
    verrou = tic.verrou_du_board("default")
    with verrou:
        tic(**charge_du_tic())
    assert lignes_du_flux(reglages) == []
    tic(**charge_du_tic())
    assert len(lignes_du_flux(reglages)) == 8


def test_en_fond_le_dispatcher_n_attend_pas(reglages, board_synthetique):
    """`flux.tic.fond` : le passage tourne dans un fil à part ; le crochet rend la main tout de
    suite au dispatcher de Hermes (le crochet n'est pas borné en durée,
    hermes_cli/plugins_dispatch.py:42-52)."""
    reglages["flux"]["tic"] = {
        **reglages["flux"]["tic"],
        "fond": True,
        "observateur": False,
    }
    tic = Tic(reglages)
    retenu = threading.Event()
    tic.verrou_du_board("default")  # créé avant, tenu par le fil de l'essai
    with tic.verrou_du_board("default"):
        tic(**charge_du_tic())
        retenu.set()
    assert tic.attendre(5)
    assert lignes_du_flux(reglages) == []  # sauté : le verrou était tenu
    tic(**charge_du_tic())
    assert tic.attendre(5)
    assert len(lignes_du_flux(reglages)) == 8


def test_une_panne_ne_remonte_jamais_dans_hermes(reglages, board_synthetique, caplog):
    reglages["flux"]["tic"] = {
        **reglages["flux"]["tic"],
        "fond": False,
        "observateur": False,
    }
    reglages["flux"]["kanban"]["curseurs"] = str(
        board_synthetique
    )  # un fichier, pas un dossier
    tic = Tic(reglages)
    assert tic(**charge_du_tic()) is None
    assert tic(**charge_du_tic()) is None
    assert caplog.text.count("tic du Tableau") == 1  # dit une fois


def test_sans_reglages_le_tic_ne_fait_rien(board_synthetique):
    assert Tic(None)(**charge_du_tic()) is None


def test_l_observateur_du_flux_porte_le_crochet_du_tic(reglages, board_synthetique):
    reglages["flux"]["tic"] = {
        **reglages["flux"]["tic"],
        "fond": False,
        "observateur": False,
    }
    Observateur(reglages).on_kanban_dispatch_tick(**charge_du_tic())
    assert len(lignes_du_flux(reglages)) == 8


def test_l_observateur_absent_est_dit_sans_casser_le_flux(
    reglages, board_synthetique, caplog, monkeypatch
):
    """Le harnais réduit au flux (essai du plugin) : l'observateur ne s'importe pas ; le flux est
    écrit quand même et la panne est dite au journal."""
    import builtins

    vrai_import = builtins.__import__

    def sans_observateur(nom, *args, **kwargs):
        if nom.startswith("empire_harnais.observateur"):
            raise ImportError("module observateur absent")
        return vrai_import(nom, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", sans_observateur)
    reglages["flux"]["tic"] = {
        **reglages["flux"]["tic"],
        "fond": False,
        "observateur": True,
    }
    Tic(reglages)(**charge_du_tic())
    assert len(lignes_du_flux(reglages)) == 8
    assert "observateur" in caplog.text

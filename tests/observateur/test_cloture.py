"""La fin de carte : une clôture d'agent sans artefact donne une fiche, une carte fille et une
ligne au flux ; avec artefact, rien ; une clôture hors agent (Desktop, terminal) est journalisée,
rien d'autre. Le Tableau est écrit par le vrai Hermes (scenarios.py, scénario « clotures »)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.cloture import arguments_de_cloture, par_agent
from empire_harnais.observateur.traitement import traiter_cloture

from .conftest import charger, ecrire_reglages, lignes_du_flux, registre_de
from .hermes_reel import exige_hermes, lancer_scenario

pytestmark = exige_hermes
BOARD = "default"


def lire(reglages: dict, sql: str, *params) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{K.chemin_db(reglages, BOARD)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def filles(reglages: dict, parent: str) -> list[sqlite3.Row]:
    return lire(
        reglages,
        "SELECT t.* FROM tasks t JOIN task_links l ON l.child_id = t.id WHERE l.parent_id = ?",
        parent,
    )


def run_de(reglages: dict, carte: str) -> int:
    (ligne,) = lire(reglages, "SELECT id FROM task_runs WHERE task_id = ?", carte)
    return int(ligne["id"])


def traiter(reglages: dict, ids: dict, nom: str, environ=None):
    carte = ids[nom]
    return traiter_cloture(
        reglages, BOARD, carte, run_de(reglages, carte), environ or {}
    )


@pytest.fixture
def cas(tableau):
    reglages, rapport = tableau
    return reglages, rapport["clotures"]["ids"]


def test_agent_sans_artefact_fiche_fille_et_flux(cas):
    reglages, ids = cas
    res = traiter(reglages, ids, "agent_sans")
    assert res.action == "reprise"
    assert res.manques and res.manques[0].startswith("sortie absente : l'étape 3")

    (fille,) = filles(reglages, ids["agent_sans"])
    assert fille["id"] == res.fille
    assert fille["assignee"] == "default" and fille["status"] == "ready"
    assert fille["created_by"] == "empire-observateur"
    assert fille["body"].startswith(
        "---\npatron:\n  etape: 3\n  niveau: operation\n---"
    )
    assert ids["agent_sans"] in fille["body"] and "sortie absente" in fille["body"]
    assert (
        fille["idempotency_key"]
        == f"empire-observateur:reprise:{BOARD}:{ids['agent_sans']}"
    )

    registre = registre_de(reglages)
    assert f"## P-OBS-{BOARD}-{ids['agent_sans']} · " in registre
    assert f"kanban:{BOARD}/{res.fille}" in registre

    (ligne,) = lignes_du_flux(reglages)
    assert ligne["type"] == "cloture" and ligne["statut"] == "sans_artefact"
    assert ligne["source"] == "observateur" and ligne["carte"] == ids["agent_sans"]
    assert ligne["etape"] == 3 and ligne["profil"] == "default"


def test_agent_avec_artefact_rien(cas):
    """La sortie était dans l'espace de travail jetable : Hermes l'a copiée parmi les pièces
    jointes et a effacé l'espace avant le crochet (kanban_db.py:2991-2995, 2739-2742)."""
    reglages, ids = cas
    res = traiter(reglages, ids, "agent_avec")
    assert res.action == "conforme" and res.manques == ()
    assert filles(reglages, ids["agent_avec"]) == []
    assert lignes_du_flux(reglages) == []
    assert "P-OBS" not in registre_de(reglages)


def test_hors_patron_rien(cas):
    reglages, ids = cas
    assert traiter(reglages, ids, "hors_patron").action == "hors_patron"
    assert filles(reglages, ids["hors_patron"]) == []
    assert lignes_du_flux(reglages) == []


@pytest.mark.parametrize("voie", ["desktop", "cli"])
def test_cloture_hors_agent_journalisee_seulement(cas, voie):
    """Une carte close par le Monarque reste son droit : une ligne au flux, ni fiche ni fille."""
    reglages, ids = cas
    res = traiter(reglages, ids, voie)
    assert res.action == "journalisee"
    assert filles(reglages, ids[voie]) == []
    assert "P-OBS" not in registre_de(reglages)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "cloture_humaine_sans_artefact"
    assert ligne["carte"] == ids[voie] and ligne["etape"] == 3
    assert "profil" not in ligne


def test_une_seconde_cloture_ne_double_rien(cas):
    reglages, ids = cas
    premier = traiter(reglages, ids, "agent_sans")
    avant = (registre_de(reglages), lignes_du_flux(reglages))
    second = traiter(reglages, ids, "agent_sans")
    assert second.action == "deja_traitee" and second.fille == premier.fille
    assert (registre_de(reglages), lignes_du_flux(reglages)) == avant
    assert len(filles(reglages, ids["agent_sans"])) == 1
    assert traiter(reglages, ids, "desktop").action == "journalisee"
    assert traiter(reglages, ids, "desktop").action == "deja_journalisee"
    assert len(lignes_du_flux(reglages)) == 2


def test_etat_perdu_ni_seconde_fiche_ni_seconde_fille(cas):
    """Sans l'état local, la clé d'idempotence de Hermes et l'identifiant de la fiche tiennent."""
    reglages, ids = cas
    premier = traiter(reglages, ids, "agent_sans")
    for fichier in Path(reglages["observateur"]["etat"]).glob("etat-*.json"):
        fichier.unlink()
    second = traiter(reglages, ids, "agent_sans")
    assert second.fille == premier.fille
    assert registre_de(reglages).count(f"## P-OBS-{BOARD}-{ids['agent_sans']} ") == 1
    assert len(filles(reglages, ids["agent_sans"])) == 1


def test_la_reprise_est_bornee_par_la_boucle_du_patron(tableau, tmp_path):
    """Une fille close à son tour sans artefact a sa fille ; au-delà de la borne de boucle du
    patron (patron.boucle_max_tours, EX-058), plus de fille : la fiche le dit."""
    reglages, rapport = tableau
    reglages["patron"]["boucle_max_tours"] = 2
    home = tmp_path / "home"
    carte = rapport["clotures"]["ids"]["agent_sans"]
    lignee = [carte]
    for _ in range(2):
        res = traiter_cloture(
            reglages, BOARD, lignee[-1], run_de_dernier(reglages, lignee[-1]), {}
        )
        assert res.action == "reprise" and res.fille
        lignee.append(res.fille)
        lancer_scenario("reprendre", home, None, BOARD, res.fille)
    fin = traiter_cloture(
        reglages, BOARD, lignee[-1], run_de_dernier(reglages, lignee[-1]), {}
    )
    assert fin.action == "reprise" and fin.fille is None
    assert filles(reglages, lignee[-1]) == []
    assert "reprise déjà tentée 2 fois" in registre_de(reglages)


def run_de_dernier(reglages: dict, carte: str) -> int:
    lignes = lire(
        reglages, "SELECT max(id) AS id FROM task_runs WHERE task_id = ?", carte
    )
    return int(lignes[0]["id"])


def test_le_garde_refuse_la_fille(tableau, tmp_path, harnais):
    """Une fille vers un profil d'essai sur un board de production : refusée par le garde (A4),
    la fiche le dit, aucune carte n'est créée."""
    _, rapport = tableau
    ids = rapport["clotures"]["ids"]
    reglages = charger(ecrire_reglages(tmp_path), harnais)
    reglages["profils"] = {"suffixe_essai": "default"}  # « *default » : default est d'essai
    res = traiter(reglages, ids, "agent_sans")
    assert res.action == "reprise" and res.fille is None
    assert filles(reglages, ids["agent_sans"]) == []
    assert "Aucune carte fille" in registre_de(reglages)


def test_par_agent_lit_la_marque_de_l_outil():
    """Seul l'outil kanban_complete d'un worker marque sa clôture (tools/kanban_tools.py:244-247)."""
    run = K.Run(id=1, carte="t_1", profil="default", outcome="completed", fin=1,
                metadata={"worker_session_id": "seance"})  # fmt: skip
    nu = K.Run(
        id=2, carte="t_1", profil="default", outcome="completed", fin=1, metadata={}
    )
    assert par_agent(run, "t_1", {})
    assert not par_agent(nu, "t_1", {})
    assert par_agent(nu, "t_1", {"HERMES_KANBAN_TASK": "t_1"})
    assert not par_agent(nu, "t_1", {"HERMES_KANBAN_TASK": "t_2"})


def test_la_sortie_deplacee_par_hermes_est_retrouvee(tmp_path):
    copie = tmp_path / "attachments" / "inventaire.md"
    copie.parent.mkdir()
    copie.write_text("x", encoding="utf-8")
    meta = {
        "patron": {"sortie": str(tmp_path / "workspaces" / "inventaire.md")},
        "artifacts": [str(copie)],
    }
    args = arguments_de_cloture(meta)
    assert args["metadata"]["patron"]["sortie"] == str(copie)
    assert meta["patron"]["sortie"].endswith(
        "workspaces/inventaire.md"
    )  # entrée intacte
    sans_copie = {"patron": {"sortie": "/nulle/part.md"}, "artifacts": []}
    assert arguments_de_cloture(sans_copie)["metadata"] == sans_copie

"""Une clôture hors de l'outil d'une carte prise par un worker n'est pas humaine (W2, R60), et la
carte fille de l'observateur hérite des bornes de la mère (point ouvert de V3).

Ce qui distingue les voies (Hermes v0.22.5) :
- la prise ouvre un run qui porte `claim_lock` (hermes_cli/kanban_db.py:2148-2160), puis
  `worker_pid` au lancement (hermes_cli/kanban_db_dispatch.py:1512, 1535) ; la clôture garde
  l'un et l'autre sur le run clos (`_end_run`, kanban_db.py:1855-1886) ;
- une carte jamais prise reçoit à sa clôture un run fabriqué, de durée nulle, sans verrou ni
  processus (`_synthesize_ended_run`, kanban_db.py:1938-1972) ;
- seul l'outil kanban_complete d'un worker marque sa clôture (`worker_session_id`,
  tools/kanban_tools.py:231-247).
Le PATCH du tableau de bord clôt avec `force=True` (plugins/kanban/dashboard/plugin_api.py:594-596),
la voie HTTP d'un agent ou d'un script : sur une carte prise, il clôt le run du worker."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.cloture import (
    VOIE_HORS_OUTIL,
    VOIE_HUMAINE,
    VOIE_OUTIL,
    voie,
)
from empire_harnais.observateur.traitement import traiter_cloture

from .conftest import charger, ecrire_reglages, lignes_du_flux, registre_de
from .hermes_reel import DISPONIBLE, exige_hermes, lancer_scenario

pytestmark = exige_hermes
BOARD = "default"


@pytest.fixture(scope="module")
def modele(tmp_path_factory) -> tuple[Path, dict]:
    if not DISPONIBLE:
        pytest.skip("Hermes installé ou sandbox-exec absent sur cette machine")
    racine = tmp_path_factory.mktemp("hors_outil")
    (racine / "home").mkdir()
    return racine, lancer_scenario("hors_outil", racine / "home")


@pytest.fixture
def cas(tmp_path, modele, harnais) -> tuple[dict, dict]:
    racine, rapport = modele
    shutil.copytree(racine / "home", tmp_path / "home")
    return charger(ecrire_reglages(tmp_path), harnais), rapport["ids"]


def lire(reglages: dict, sql: str, *params) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{K.chemin_db(reglages, BOARD)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def traiter(reglages: dict, carte: str):
    (run,) = lire(reglages, "SELECT id FROM task_runs WHERE task_id = ?", carte)
    return traiter_cloture(reglages, BOARD, carte, int(run["id"]), {})


def fille_de(reglages: dict, parent: str) -> sqlite3.Row:
    (fille,) = lire(
        reglages,
        "SELECT t.* FROM tasks t JOIN task_links l ON l.child_id = t.id WHERE l.parent_id = ?",
        parent,
    )
    return fille


def test_une_cloture_hors_outil_d_une_carte_prise_est_rattrapee(cas):
    reglages, ids = cas
    res = traiter(reglages, ids["bornee"])
    assert res.action == "reprise" and res.fille
    assert f"## P-OBS-{BOARD}-{ids['bornee']} · " in registre_de(reglages)
    texte = " ".join(registre_de(reglages).split())  # YAML replié, apostrophes doublées
    assert "outil kanban_complete pendant le run" in texte
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"]) == ("cloture", "sans_artefact")


def test_la_fille_herite_des_bornes_de_la_mere(cas):
    reglages, ids = cas
    traiter(reglages, ids["bornee"])
    fille = fille_de(reglages, ids["bornee"])
    assert (fille["max_runtime_seconds"], fille["max_retries"]) == (300, 1)
    assert (fille["model_override"], fille["provider_override"]) == (
        "z-ai/glm-5.3-flash",
        "openrouter",
    )
    assert fille["assignee"] == "default" and fille["status"] == "ready"
    assert "max_runtime 300 s" in " ".join(registre_de(reglages).split())


def test_une_mere_sans_bornes_donne_une_fille_bornee_par_les_reglages(cas):
    reglages, ids = cas
    reglages["observateur"]["fille"] = {"max_runtime_s": 1200, "max_retries": 2}
    traiter(reglages, ids["nue"])
    fille = fille_de(reglages, ids["nue"])
    assert (fille["max_runtime_seconds"], fille["max_retries"]) == (1200, 2)
    assert fille["model_override"] is None and fille["provider_override"] is None


def test_une_cloture_sans_worker_en_cours_reste_humaine(cas):
    reglages, ids = cas
    res = traiter(reglages, ids["jamais_prise"])
    assert res.action == "journalisee"
    assert (
        lire(
            reglages,
            "SELECT * FROM task_links WHERE parent_id = ?",
            ids["jamais_prise"],
        )
        == []
    )
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["statut"] == "cloture_humaine_sans_artefact"


def test_la_voie_se_lit_sur_le_run_clos(cas):
    reglages, ids = cas
    con = K.ouvrir(K.chemin_db(reglages, BOARD), reglages)
    try:
        runs = {
            nom: K.lire_run(
                con,
                con.execute(
                    "SELECT id FROM task_runs WHERE task_id = ?", (ids[nom],)
                ).fetchone()[0],
            )
            for nom in ("bornee", "jamais_prise")
        }
    finally:
        con.close()
    assert runs["bornee"].pris and not runs["jamais_prise"].pris
    assert voie(runs["bornee"], ids["bornee"], {}) == VOIE_HORS_OUTIL
    assert voie(runs["jamais_prise"], ids["jamais_prise"], {}) == VOIE_HUMAINE


def test_la_marque_de_l_outil_l_emporte():
    marque = K.Run(id=1, carte="t_1", profil="default", outcome="completed", fin=1,
                   metadata={"worker_session_id": "seance"}, pris=True)  # fmt: skip
    pris = K.Run(
        id=2, carte="t_1", profil="default", outcome="completed", fin=1, pris=True
    )
    assert voie(marque, "t_1", {}) == VOIE_OUTIL
    assert voie(pris, "t_1", {"HERMES_KANBAN_TASK": "t_1"}) == VOIE_OUTIL
    assert voie(pris, "t_1", {}) == VOIE_HORS_OUTIL
    assert voie(None, "t_1", {}) == VOIE_HUMAINE

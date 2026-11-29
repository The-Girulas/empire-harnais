"""Le flux et l'observateur tournent seuls, dans le vrai Hermes (W2 ; R23, R60, R62).

Le plugin `empire-observateur` est chargé par le chargeur réel de Hermes, et chaque passage du
lecteur part du vrai crochet `on_kanban_dispatch_tick` que le vrai `dispatch_once` émet après
chaque tic (hermes_cli/kanban_db_dispatch.py:2020-2037 ; hermes_cli/kanban_db.py:242-273). Aucun
lancement à la main du lecteur ni de `empire observateur relire`. Sans passerelle (interdite),
les tics du dispatcher sont lancés à la main par le scénario, avec des workers `sleep`, comme
l'essai de liveness d'A7 et l'essai de B4 (scenarios.py, scénario « vie »)."""

from __future__ import annotations

import shutil
import sqlite3
from collections import Counter
from pathlib import Path

import pytest
import yaml

from .conftest import charger, ecrire_reglages, lignes_du_flux, registre_de
from .hermes_reel import DEPOT, exige_hermes, lancer_scenario

pytestmark = exige_hermes


@pytest.fixture(scope="module")
def vie(tmp_path_factory) -> tuple[dict, dict, Path]:
    from .hermes_reel import harnais_reduit

    racine = tmp_path_factory.mktemp("vie")
    harnais = harnais_reduit(racine / "harnais")
    home = racine / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(
        DEPOT / "plugins" / "empire-observateur",
        home / "plugins" / "empire-observateur",
    )
    chemin = ecrire_reglages(racine, dans_le_bac=True)
    reglages_plugin = {"harnais_src": str(harnais), "empire_config": str(chemin)}
    config = {
        "plugins": {
            "enabled": ["empire-observateur"],
            "entries": {"empire-observateur": {"settings": reglages_plugin}},
        }
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    extra = {
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
        "XDG_STATE_HOME": str(racine / "etat"),
    }
    rapport = lancer_scenario("vie", home, extra)
    return charger(chemin, harnais), rapport, home


def par_carte(reglages: dict, carte: str, source: str = "task_events") -> list[str]:
    return [
        x["statut"]
        for x in lignes_du_flux(reglages)
        if x.get("carte") == carte and x["source"] == source
    ]


def test_chaque_etat_d_une_carte_arrive_au_flux_sans_lancement_a_la_main(vie):
    reglages, rapport, _ = vie
    assert rapport["vu"]["fini"] and rapport["vu"]["fini_2"]
    assert par_carte(reglages, rapport["ids"]["vie"]) == [
        "creee",
        "prise",
        "terminee",
        "archivee",
    ]


def test_l_archivage_juste_avant_le_board_arrive_au_flux(vie):
    """La course de la démonstration du 29/10 : la carte archivée, puis son board retiré avant
    le tic suivant ; le tic d'un autre board finit l'archive du board retiré."""
    reglages, rapport, _ = vie
    assert rapport["vu"]["board_retire"] == "archived"
    # Prise par le tic qui a suivi sa création (worker sleep), puis archivée avec son run.
    assert par_carte(reglages, rapport["ids"]["course"]) == [
        "creee",
        "prise",
        "archivee",
    ]


def test_aucune_ligne_n_est_ecrite_deux_fois(vie):
    reglages, _, _ = vie
    lignes = [
        (x.get("carte"), x["statut"], x["source"])
        for x in lignes_du_flux(reglages)
        if x["source"] in ("task_events", "observateur")
    ]
    assert [k for k, n in Counter(lignes).items() if n > 1] == []


def test_la_cloture_hors_outil_est_rattrapee_par_le_tic(vie):
    reglages, rapport, home = vie
    patron = rapport["ids"]["patron"]
    assert par_carte(reglages, patron) == ["creee", "prise", "terminee"]
    assert par_carte(reglages, patron, "observateur") == ["sans_artefact"]
    assert f"## P-OBS-chantier-{patron} · " in registre_de(reglages)
    (archive,) = (home / "kanban" / "boards" / "_archived").glob("chantier-*/kanban.db")
    con = sqlite3.connect(f"file:{archive}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        (fille,) = con.execute(
            "SELECT t.* FROM tasks t JOIN task_links l ON l.child_id = t.id"
            " WHERE l.parent_id = ?",
            (patron,),
        ).fetchall()
    finally:
        con.close()
    assert (
        fille["created_by"] == "empire-observateur" and fille["assignee"] == "default"
    )
    assert (fille["max_runtime_seconds"], fille["max_retries"]) == (300, 1)
    assert (fille["model_override"], fille["provider_override"]) == (
        "z-ai/glm-5.3-flash",
        "openrouter",
    )


def test_le_plugin_ne_recopie_aucun_contenu(vie):
    reglages, _, _ = vie
    brut = "".join(
        f.read_text(encoding="utf-8")
        for f in Path(reglages["chemins"]["flux"]).glob("*.jsonl")
    )
    for interdit in ("Une carte ordinaire", "Inventaire", "fait", "Rien."):
        assert interdit not in brut

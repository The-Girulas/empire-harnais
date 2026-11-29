"""Le crochet `kanban_task_completed`, appelé par le gestionnaire de plugins du vrai Hermes.

Le plugin d'essai (plugin_essai/) le branche comme le fera le plugin `empire` (I2). Constat
du code installé : le crochet part dans le processus qui clôt la carte, quel qu'il soit, worker,
tableau de bord ou terminal (hermes_cli/plugins.py:157-160 ; kanban_db.py:2741-2742 ; la
découverte paresseuse des plugins, plugins.py:1817-1845) : la voie ne dit donc pas qui a clos,
seule la marque de l'outil le dit.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections import Counter
from pathlib import Path

import yaml

from empire_harnais.observateur import crochets
from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.lecteur import relire

from .conftest import charger, ecrire_reglages, lignes_du_flux, registre_de
from .hermes_reel import ICI, exige_hermes, lancer_scenario

CONTENUS = ("fait", "clos depuis le Desktop", "clos au terminal")


def preparer_home(tmp_path: Path, harnais: Path) -> tuple[Path, dict[str, str]]:
    home = tmp_path / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(ICI / "plugin_essai", home / "plugins" / "essai-observateur")
    config = {"plugins": {"enabled": ["essai-observateur"]}}
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    chemin = ecrire_reglages(tmp_path, dans_le_bac=True)
    extra = {
        "EMPIRE_CONFIG": str(chemin),
        "EMPIRE_HARNAIS_SRC": str(harnais),
        "XDG_STATE_HOME": str(tmp_path / "etat"),
    }
    return home, extra


@exige_hermes
def test_le_crochet_tient_chaque_voie(tmp_path, harnais):
    home, extra = preparer_home(tmp_path, harnais)
    rapport = lancer_scenario("clotures", home, extra)
    ids = rapport["ids"]
    reglages = charger(ecrire_reglages(tmp_path), harnais)

    lignes = lignes_du_flux(reglages)
    assert Counter((x["statut"], x["carte"]) for x in lignes) == Counter(
        {
            ("sans_artefact", ids["agent_sans"]): 1,
            ("cloture_humaine_sans_artefact", ids["desktop"]): 1,
            ("cloture_humaine_sans_artefact", ids["cli"]): 1,
        }
    )
    registre = registre_de(reglages)
    assert registre.count("## P-OBS-") == 1
    assert f"P-OBS-default-{ids['agent_sans']}" in registre

    con = sqlite3.connect(f"file:{K.chemin_db(reglages, 'default')}?mode=ro", uri=True)
    try:
        filles = con.execute(
            "SELECT l.parent_id FROM task_links l JOIN tasks t ON t.id = l.child_id "
            "WHERE t.created_by = 'empire-observateur'"
        ).fetchall()
    finally:
        con.close()
    assert filles == [(ids["agent_sans"],)]

    # Le résumé de clôture (du contenu) n'est lu nulle part.
    brut = "".join(str(x) for x in lignes) + registre
    assert not any(f"'{c}'" in brut or f": {c}\n" in brut for c in CONTENUS)

    # Le rattrapage voit les mêmes clôtures et ne double rien.
    avant = (registre_de(reglages), lignes_du_flux(reglages))
    rapports = relire(reglages, board="default")
    assert rapports[0].actions.get("deja_traitee") == 1
    assert rapports[0].actions.get("deja_journalisee") == 2
    assert (registre_de(reglages), lignes_du_flux(reglages)) == avant


def test_une_panne_ne_remonte_jamais_dans_hermes(
    tmp_path, harnais, monkeypatch, caplog
):
    """Un crochet observateur ne casse pas la clôture : la panne est journalisée et va au flux."""
    (tmp_path / "home").mkdir()
    chemin = ecrire_reglages(tmp_path)
    reglages = charger(chemin, harnais)
    monkeypatch.setenv("EMPIRE_CONFIG", str(chemin))
    crochets.configurer(None)
    assert crochets.kanban_task_completed() is None
    charge = {"task_id": "t_absent", "board": "default", "run_id": 1, "summary": "x"}
    assert crochets.kanban_task_completed(**charge) is None
    assert "observateur" in caplog.text
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["carte"]) == (
        "observateur",
        "erreur",
        "t_absent",
    )


@exige_hermes
def test_le_board_de_la_charge_peut_mentir(tableau, tmp_path, monkeypatch):
    """`_fire_task_hook` prend le board courant (kanban_db.py:165-170), pas celui de la base :
    un appel direct de `complete_task` sur un autre board l'annonce sur `default` (vu le 28/10
    dans le Hermes isolé). La carte est cherchée dans les autres boards."""
    reglages, rapport = tableau
    une = rapport["stale"]["ids"]["une"]
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "empire.yaml"))
    crochets.configurer(None)
    assert (
        crochets.kanban_task_completed(task_id=une, board="default", run_id=None)
        is None
    )
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["board"], ligne["carte"], ligne["statut"]) == (
        "chantier",
        une,
        "cloture_humaine",
    )


def test_une_carte_introuvable_est_laissee_au_lecteur(
    tmp_path, harnais, monkeypatch, caplog
):
    """Base présente, carte nulle part : un avertissement, pas de ligne d'erreur au flux ; le
    lecteur de task_events la reprendra s'il la trouve."""
    import sqlite3

    (tmp_path / "home").mkdir()
    sqlite3.connect(tmp_path / "home" / "kanban.db").executescript(
        "CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT, body TEXT, assignee TEXT,"
        " status TEXT, block_kind TEXT, block_recurrences INTEGER);"
    )
    chemin = ecrire_reglages(tmp_path)
    monkeypatch.setenv("EMPIRE_CONFIG", str(chemin))
    crochets.configurer(None)
    assert (
        crochets.kanban_task_completed(task_id="t_nulle_part", board="default") is None
    )
    assert "lecteur" in caplog.text
    assert lignes_du_flux(charger(chemin, harnais)) == []


def test_configurer_nomme_le_fichier_de_reglages(tmp_path, harnais, monkeypatch):
    (tmp_path / "home").mkdir()
    chemin = ecrire_reglages(tmp_path)
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    crochets.configurer(str(chemin))
    try:
        assert (
            crochets.kanban_task_completed(task_id="t_absent", board="default") is None
        )
        reglages = charger(chemin, harnais)
        assert lignes_du_flux(reglages)[0]["carte"] == "t_absent"
    finally:
        crochets.configurer(None)

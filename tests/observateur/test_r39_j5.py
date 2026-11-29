"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par l'observateur.

Ce fichier n'emploie que les montages `harnais` et `reglages` et les aides `ecrire_reglages` et
`charger` de `conftest.py` : jamais `tableau_modele`, `tableau`, `exige_hermes`,
`lancer_scenario` ni `sandbox-exec`. La commande `hermes` est un petit script posé sous
`tmp_path`, qui note ses arguments ; le Tableau est une base SQLite écrite sous `tmp_path`.
Seule la valeur de la clé change entre deux passages.
"""

from __future__ import annotations

import sqlite3
import stat
from pathlib import Path

import pytest

from empire_harnais.observateur import actions, etat, fiches, kanban
from empire_harnais.observateur.traitement import bornes_de_fille, traiter_stale

from .conftest import REGISTRE, charger, ecrire_reglages

BOARD = "chantier"


def _hermes(dossier: Path, corps: str = "echo ok") -> tuple[Path, Path]:
    """Un faux `hermes` : il note ses arguments au journal, puis exécute `corps`."""
    dossier.mkdir(parents=True, exist_ok=True)
    journal = dossier / "appels.txt"
    script = dossier / "hermes"
    script.write_text(f'#!/bin/sh\necho "$@" >> {journal}\n{corps}\n', encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script, journal


def _reglages(
    racine: Path, harnais: Path, script: Path | None = None, **observateur
) -> dict:
    (racine / "home").mkdir(parents=True, exist_ok=True)
    commande = [str(script)] if script else ["hermes"]
    chemin = ecrire_reglages(racine, commande=commande, **observateur)
    return charger(chemin, harnais)


def _base(reglages: dict, runs: list[str | None], statut: str = "running") -> None:
    """Le Tableau du board : une carte `t_x` et ses runs, par leur issue (None : run en cours)."""
    chemin = kanban.chemin_db(reglages, BOARD)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    try:
        con.executescript(
            "CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT, body TEXT, assignee TEXT,"
            " status TEXT, block_kind TEXT, block_recurrences INTEGER,"
            " max_runtime_seconds INTEGER, max_retries INTEGER,"
            " model_override TEXT, provider_override TEXT);"
            "CREATE TABLE task_runs (id INTEGER PRIMARY KEY, task_id TEXT, profile TEXT,"
            " outcome TEXT, ended_at INTEGER, metadata TEXT, claim_lock TEXT, worker_pid INTEGER);"
        )
        con.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, block_recurrences)"
            " VALUES ('t_x', 'Une carte', 'corps', 'forge', ?, 0)",
            (statut,),
        )
        for rang, issue in enumerate(runs, start=1):
            con.execute(
                "INSERT INTO task_runs (id, task_id, profile, outcome, ended_at)"
                " VALUES (?, 't_x', 'forge', ?, ?)",
                (rang, issue, None if issue is None else 100 + rang),
            )
        con.commit()
    finally:
        con.close()


def test_r39_observateur__stale_max(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:25 (`observateur.stale_max`), lu par
    # `traiter_stale` (src/empire_harnais/observateur/traitement.py:278).
    rendus = {}
    for seuil in (5, 2):
        racine = tmp_path / f"seuil-{seuil}"
        script, journal = _hermes(racine / "bin")
        reglages = _reglages(racine, harnais, script, stale_max=seuil)
        _base(reglages, ["stale", "stale", "stale"])
        rendus[seuil] = (
            traiter_stale(reglages, BOARD, "t_x"),
            journal.read_text(encoding="utf-8") if journal.exists() else "",
        )
    (haut, appels_haut), (bas, appels_bas) = rendus[5], rendus[2]
    assert haut.action == "sous_le_seuil" and haut.fiche is None
    assert appels_haut == ""
    assert bas.action == "bloquee"
    assert bas.fiche == "P-OBS-chantier-t_x-stale-1"
    assert "block" in appels_bas and "t_x" in appels_bas


def test_r39_observateur__delai_commande_s(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:40 (`observateur.delai_commande_s`), lu
    # par `actions.lancer` (src/empire_harnais/observateur/actions.py:69).
    script, _ = _hermes(tmp_path / "bin", "sleep 1.5\necho ok")
    court = _reglages(tmp_path / "court", harnais, script, delai_commande_s=1)
    long = _reglages(tmp_path / "long", harnais, script, delai_commande_s=30)
    argv = ["--board", BOARD, "block", "t_x", "raison"]
    with pytest.raises(actions.ErreurHermes, match="lancement impossible"):
        actions.lancer(court, argv)
    fini = actions.lancer(long, argv)
    assert fini.returncode == 0 and fini.stdout.strip() == "ok"


def test_r39_observateur__etat(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:53 (`observateur.etat`), lu par
    # `etat.tenir` (src/empire_harnais/observateur/etat.py:40).
    un, deux = tmp_path / "etat-un", tmp_path / "etat-deux"
    r_un = _reglages(tmp_path / "a", harnais, etat=str(un))
    r_deux = _reglages(tmp_path / "b", harnais, etat=str(deux))
    with etat.tenir(r_un, BOARD) as e:
        e.noter("t_x", "fiche", "P-1")
    with etat.tenir(r_deux, BOARD) as e:
        assert e.note("t_x", "fiche") is None
    with etat.tenir(r_un, BOARD) as e:
        assert e.note("t_x", "fiche") == "P-1"
    assert (un / f"etat-{BOARD}.json").is_file()
    assert (deux / f"etat-{BOARD}.json").exists() is False


def test_r39_observateur__fille(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:72 (`observateur.fille`), lu par
    # `bornes_de_fille` (src/empire_harnais/observateur/traitement.py:153).
    bornes = {}
    for nom, duree, reprises in (("a", 600, 2), ("b", 900, 4)):
        reglages = _reglages(
            tmp_path / nom,
            harnais,
            fille={"max_runtime_s": duree, "max_retries": reprises},
        )
        _base(reglages, [])
        bornes[nom] = bornes_de_fille(reglages, BOARD, "t_x")
    assert (bornes["a"].max_runtime, bornes["a"].max_retries) == (600, 2)
    assert (bornes["b"].max_runtime, bornes["b"].max_retries) == (900, 4)
    assert actions.options_de_bornes(bornes["a"]) == [
        "--max-runtime",
        "600",
        "--max-retries",
        "2",
    ]
    assert actions.options_de_bornes(bornes["b"]) == [
        "--max-runtime",
        "900",
        "--max-retries",
        "4",
    ]


def _fiche() -> fiches.Fiche:
    return fiches.Fiche(
        ident="P-OBS-chantier-t_x", titre="Une carte close", ecart="Un écart d'essai."
    )


def test_r39_observateur__redacteur(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:29 (`observateur.redacteur`), lu par
    # `fiches.inscrire` (src/empire_harnais/observateur/fiches.py:96).
    declare = _reglages(tmp_path / "a", harnais, redacteur="default")
    autre = _reglages(tmp_path / "b", harnais, redacteur="chasseur")
    assert fiches.inscrire(declare, _fiche()) is True
    registre = Path(declare["chemins"]["empire"]) / "Registres" / "problemes.md"
    assert "## P-OBS-chantier-t_x · Une carte close" in registre.read_text(
        encoding="utf-8"
    )
    with pytest.raises(fiches.FicheImpossible, match="chasseur"):
        fiches.inscrire(autre, _fiche())
    refuse = Path(autre["chemins"]["empire"]) / "Registres" / "problemes.md"
    assert "P-OBS-chantier-t_x" not in refuse.read_text(encoding="utf-8")


def test_r39_observateur__registre_problemes(tmp_path, harnais):
    # Lecteur : src/empire_harnais/observateur/reglages.py:45 (`observateur.registre_problemes`),
    # lu par `fiches.inscrire` (src/empire_harnais/observateur/fiches.py:86).
    ailleurs = tmp_path / "ailleurs.md"
    ailleurs.write_text(REGISTRE, encoding="utf-8")
    defaut = _reglages(tmp_path / "a", harnais)
    pose = _reglages(tmp_path / "b", harnais, registre_problemes=str(ailleurs))
    assert fiches.inscrire(defaut, _fiche()) is True
    assert "P-OBS-chantier-t_x" not in ailleurs.read_text(encoding="utf-8")
    assert fiches.inscrire(pose, _fiche()) is True
    assert "P-OBS-chantier-t_x" in ailleurs.read_text(encoding="utf-8")
    par_defaut = Path(pose["chemins"]["empire"]) / "Registres" / "problemes.md"
    assert "P-OBS-chantier-t_x" not in par_defaut.read_text(encoding="utf-8")

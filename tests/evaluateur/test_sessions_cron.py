"""J2, A4-9 : le coût des sessions de cron.

Critères : `[source privée]` du dépôt de la campagne, A4-9, lu avec l'arbitrage
d'A4 (la table des prix du module, qu'une option `--prix <fichier>` remplace). Une fonction de
l'évaluateur et la commande `empire flux couts-cron` ouvrent une `state.db` en lecture seule, ne
lisent dans `sessions` que `id`, `source`, `model`, `input_tokens`, `output_tokens`,
`cache_read_tokens` et `cache_write_tokens`, pour les lignes `source = 'cron'`, et rendent par
session l'identifiant, le modèle, les quatre comptes et le coût par la formule d'A4-8.

La `state.db` est synthétique, sous `tmp_path`, au schéma de `sessions` réduit
(hermes_state_common.py:461-499 du Hermes installé). Une colonne générée lève à toute lecture :
une requête qui lirait une autre colonne (`SELECT *`) échoue. Aucun test ne lit une base de
production.

C4 (J3, R50) élargit la lecture à dix colonnes de `sessions` et trois de `session_admissions`
(`[source privée]`, C4-3) : le schéma réduit porte donc `ended_at` et `end_reason`
(hermes_state_common.py:481-482), sans table `session_admissions` (C4-2, la voie ancienne seule).

L'interface tirée des critères : `evaluateur.sessions_cron(state_db, table=)`, une liste de
dictionnaires aux clés `id`, `modele`, `input_tokens`, `output_tokens`, `cache_read_tokens`,
`cache_write_tokens` et `cout_usd` (absent si inconnu) ; `empire flux couts-cron --db <state.db>
[--prix <fichier>] [--json]`, dont la sortie `--json` est `{"sessions": [...]}`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from empire_harnais import evaluateur
from empire_harnais.cli import main

SCHEMA = """
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    model TEXT,
    system_prompt TEXT,
    started_at REAL NOT NULL,
    ended_at REAL,
    end_reason TEXT,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    cache_write_tokens INTEGER DEFAULT 0,
    reasoning_tokens INTEGER DEFAULT 0,
    estimated_cost_usd REAL,
    actual_cost_usd REAL,
    title TEXT,
    graine INTEGER
);
CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT, content TEXT);
"""
# abs(-9223372036854775808) lève « integer overflow » : la colonne lève à toute lecture.
POISON = (
    "ALTER TABLE sessions ADD COLUMN lecture_interdite INTEGER "
    "GENERATED ALWAYS AS (abs(graine - 1)) VIRTUAL"
)
GRAINE = -9223372036854775807
CONTENU = "CONTENU-SESSION-k9m2 le prompt et le titre ne sortent jamais"

PRIX = {
    "z-ai/glm-5.3-flash": {"entree": 0.10, "cache_lu": 0.01, "sortie": 0.50},
    "x-ai/autre": {"entree": 1.0, "sortie": 2.0, "cache_lu": 0.5, "cache_ecrit": 1.25},
}
VEILLE = "cron_veille_20261110_080000"
SUIVI = "cron_suivi_20261110_081500"
CLI = "20261110_090000_ab12cd"
SESSIONS = (
    # id, source, modèle, entrée, sortie, cache lu, cache écrit
    (VEILLE, "cron", "z-ai/glm-5.3-flash", 1200, 340, 800, 0),
    (SUIVI, "cron", "x-ai/autre", 1000, 500, 0, 400),
    (CLI, "cli", "z-ai/glm-5.3-flash", 5000, 900, 0, 0),
)
COUTS = {VEILLE: 0.000298, SUIVI: 0.0025}  # la formule d'A4-8, à la main


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    """Aucun empire.yaml du poste ni du dépôt ne pèse sur la commande."""
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))
    monkeypatch.chdir(tmp_path)


def base_synthetique(chemin: Path, sessions=SESSIONS) -> Path:
    con = sqlite3.connect(chemin)
    try:
        con.executescript(SCHEMA)
        for ident, source, modele, entree, sortie, lu, ecrit in sessions:
            con.execute(
                "INSERT INTO sessions (id, source, model, system_prompt, started_at, "
                "input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, "
                "reasoning_tokens, estimated_cost_usd, actual_cost_usd, title, graine) "
                "VALUES (?, ?, ?, ?, 1793170000.0, ?, ?, ?, ?, 77, 99.0, 98.0, ?, ?)",
                (
                    ident,
                    source,
                    modele,
                    CONTENU,
                    entree,
                    sortie,
                    lu,
                    ecrit,
                    CONTENU,
                    GRAINE,
                ),
            )
            con.execute(
                "INSERT INTO messages (session_id, content) VALUES (?, ?)",
                (ident, CONTENU),
            )
        con.execute(POISON)
        con.commit()
    finally:
        con.close()
    return chemin


def table(dossier: Path, prix=PRIX) -> Path:
    fichier = dossier / "prix.yaml"
    fichier.write_text(yaml.safe_dump({"prix": prix}), encoding="utf-8")
    return fichier


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def test_a4_9_la_colonne_poison_leve_bien_a_la_lecture(tmp_path):
    """Le montage : `SELECT *` lève sur la base synthétique, la lecture des sept colonnes non."""
    db = base_synthetique(tmp_path / "state.db")
    con = sqlite3.connect(db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            con.execute("SELECT * FROM sessions").fetchall()
        assert (
            len(
                con.execute(
                    "SELECT id, source, model, input_tokens, output_tokens, cache_read_tokens, "
                    "cache_write_tokens FROM sessions WHERE source = 'cron'"
                ).fetchall()
            )
            == 2
        )
    finally:
        con.close()


def test_a4_9_deux_sessions_cron_rendues_a_la_formule(tmp_path):
    """A4-9 : deux sessions `cron` et une `cli` : deux sessions rendues, leurs coûts égaux à la
    formule (jamais `estimated_cost_usd` ni `actual_cost_usd`), aucune autre colonne lue."""
    db = base_synthetique(tmp_path / "state.db")
    lignes = evaluateur.sessions_cron(
        db, table=evaluateur.charger_table(table(tmp_path))
    )
    par_id = {ligne["id"]: ligne for ligne in lignes}
    assert set(par_id) == {VEILLE, SUIVI}
    veille = par_id[VEILLE]
    assert veille["modele"] == "z-ai/glm-5.3-flash"
    assert (
        veille["input_tokens"],
        veille["output_tokens"],
        veille["cache_read_tokens"],
        veille["cache_write_tokens"],
    ) == (1200, 340, 800, 0)
    for ident, attendu in COUTS.items():
        assert float(par_id[ident]["cout_usd"]) == attendu
    assert CONTENU not in json.dumps(lignes, default=str)


def test_a4_9_la_base_n_est_jamais_ecrite(tmp_path):
    """A4-9 : l'empreinte SHA-256 de la base est identique avant et après."""
    db = base_synthetique(tmp_path / "state.db")
    avant = empreinte(db)
    evaluateur.sessions_cron(db, table=evaluateur.charger_table(table(tmp_path)))
    assert empreinte(db) == avant


def test_a4_9_un_cout_inconnu_est_absent_jamais_zero(tmp_path):
    """A4-9 : un modèle sans prix : la session est rendue, sans `cout_usd`."""
    db = base_synthetique(
        tmp_path / "state.db",
        ((VEILLE, "cron", "inconnu/modele", 10, 10, 0, 0),),
    )
    (ligne,) = evaluateur.sessions_cron(
        db, table=evaluateur.charger_table(table(tmp_path))
    )
    assert ligne["id"] == VEILLE and "cout_usd" not in ligne


def test_a4_9_la_commande_rend_les_sessions_et_une_base_absente_rend_2(
    tmp_path, capsys
):
    """A4-9 : la commande `empire flux couts-cron` rend les sessions de cron ; une base absente
    donne une erreur nommée, code 2."""
    db = base_synthetique(tmp_path / "state.db")
    prix = table(tmp_path)
    rc = main(["flux", "couts-cron", "--db", str(db), "--prix", str(prix), "--json"])
    sortie = capsys.readouterr()
    assert rc == 0, sortie.out + sortie.err
    par_id = {s["id"]: s for s in json.loads(sortie.out)["sessions"]}
    assert set(par_id) == {VEILLE, SUIVI}
    assert float(par_id[SUIVI]["cout_usd"]) == COUTS[SUIVI]
    absente = tmp_path / "absente" / "state.db"
    rc = main(["flux", "couts-cron", "--db", str(absente), "--prix", str(prix)])
    sortie = capsys.readouterr()
    assert rc == 2
    assert str(absente) in sortie.out + sortie.err
    assert not absente.exists()


def test_a4_9_l_option_prix_remplace_la_table_du_module(tmp_path, capsys):
    """Arbitrage A4 : sans `--prix`, la table du module (`meta/muse-ember` à 0,10 $ et 0,50 $) ;
    avec `--prix`, la table donnée, qui ne la porte pas ici."""
    db = base_synthetique(
        tmp_path / "state.db",
        ((VEILLE, "cron", "meta/muse-ember", 1000, 100, 0, 0),),
    )
    rc = main(["flux", "couts-cron", "--db", str(db), "--json"])
    sortie = capsys.readouterr()
    assert rc == 0, sortie.out + sortie.err
    (session,) = json.loads(sortie.out)["sessions"]
    assert float(session["cout_usd"]) == 0.00015
    rc = main(
        [
            "flux",
            "couts-cron",
            "--db",
            str(db),
            "--prix",
            str(table(tmp_path)),
            "--json",
        ]
    )
    sortie = capsys.readouterr()
    assert rc == 0, sortie.out + sortie.err
    (session,) = json.loads(sortie.out)["sessions"]
    assert "cout_usd" not in session

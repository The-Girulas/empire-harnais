"""V2-4 · les bords que le soldat a tenus en plus des essais de l'auteur."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3

import pytest

from .aides import avec

MAINTENANT = dt.datetime(2026, 11, 20, 12, 0, tzinfo=dt.timezone.utc)


def test_soldat_une_relece_future_n_ouvre_pas_la_fenetre(controle, reglages):
    futur = (MAINTENANT + dt.timedelta(days=1)).isoformat()
    releves = [{"profil": "poste", "reprise_le": futur}]
    rendu = controle.intensite_observee(
        "poste", "normal", releves, reglages, MAINTENANT
    )
    assert rendu == ("normal", None)


def test_soldat_une_reprise_sans_decalage_est_refusee(controle, reglages, tmp_path):
    dossier = tmp_path / "releves" / "poste"
    dossier.mkdir(parents=True)
    (dossier / "etat.json").write_text(
        json.dumps({"reprise_le": "2026-11-18T10:00:00"}), encoding="utf-8"
    )
    with pytest.raises(controle.RefusControle, match="etat.json"):
        controle.lire_releves(tmp_path / "releves", reglages)


def test_soldat_tool_calls_illisible_est_refuse_nomme(controle, reglages, tmp_path):
    base = tmp_path / "state.db"
    con = sqlite3.connect(base)
    con.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT, role TEXT, "
        "tool_calls TEXT, timestamp REAL)"
    )
    con.execute("INSERT INTO messages VALUES (7, 's', 'assistant', '{pas', 1.0)")
    con.commit()
    con.close()
    with pytest.raises(controle.RefusControle, match="message 7"):
        controle.lire_trace(base, "s", reglages)


def test_soldat_trancher_garde_le_statut_humain_requis_du_juge(controle, reglages):
    paquet = {
        "harnais": {"harnais_commit": "a" * 40, "modele_juge": "non choisi"},
        "rejeux": [],
        "audit": [],
    }
    rendu = controle.trancher(
        {"statut": "humain_requis", "constats": []}, paquet, reglages
    )
    assert (rendu["statut"], rendu["lot"]) == ("humain_requis", None)


def test_soldat_skills_sans_general(controle, reglages):
    r = avec(reglages, "profils.controleur_skills", ["grille-poste", "x"])
    assert controle.skills_de_la_revue(r, None) == [controle.GRILLE, "x"]

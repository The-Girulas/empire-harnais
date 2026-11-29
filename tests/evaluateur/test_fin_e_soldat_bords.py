"""Paquet E, essais du soldat : des bords que les tests de l'auteur ne couvrent pas.

Les réglages passent par des dictionnaires ; la ligne de commande reçoit les siens par un
remplacement de `config.charger`, pour ne dépendre d'aucun autre module du harnais.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.evaluateur import cli, selection, usage

PARIS = timezone(timedelta(hours=1))
DEBUT = datetime(2026, 11, 10, 12, tzinfo=PARIS)
FIN = datetime(2026, 11, 17, 12, tzinfo=PARIS)


def reglages(tmp_path: Path) -> dict:
    return {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "hermes": str(tmp_path / "hermes"),
            "flux": str(tmp_path / "flux"),
        },
        "banc": {"armes": ["juriste"]},
    }


def test_une_ligne_du_flux_qui_n_est_pas_un_objet_est_nommee(tmp_path):
    flux = tmp_path / "flux"
    flux.mkdir()
    (flux / "a.jsonl").write_text("[1, 2]\n", encoding="utf-8")
    with pytest.raises(ValueError) as erreur:
        usage.lire_appels(reglages(tmp_path), debut=DEBUT, fin=FIN)
    assert f"{flux / 'a.jsonl'}:1" in str(erreur.value)


def test_un_cout_booleen_ou_negatif_compte_sans_cout(tmp_path):
    appels = [
        {"type": "appel_modele", "cout_usd": True},
        {"type": "appel_modele", "cout_usd": -1},
        {"type": "appel_modele", "cout_usd": 0.25},
    ]
    total = usage.usage_reel(appels, reglages(tmp_path))["total"]
    assert total["appels_sans_cout"] == 2
    assert total["cout_usd"] == 0.25


def test_un_journal_sans_releve_dans_la_fenetre(tmp_path):
    journal = tmp_path / "cost.jsonl"
    journal.write_text("\n", encoding="utf-8")
    r = reglages(tmp_path)
    r["evaluateur"] = {"usage": {"costtrack": str(journal)}}
    ct = usage.lire_costtrack(r, debut=DEBUT, fin=FIN)
    assert ct["releves"] == 0
    assert ct["premier"] is None
    assert ct["depense_usd"] is None


def test_un_ecart_au_dessus_du_seuil_est_faux_et_un_ecart_egal_au_seuil_vrai(tmp_path):
    ct = {"depense_usd": 1.0}
    r = reglages(tmp_path)
    assert usage.recouper({"total": {"cout_usd": 1.1}}, ct, r)["concorde"] is True
    assert usage.recouper({"total": {"cout_usd": 1.2}}, ct, r)["concorde"] is False


def test_les_poids_sans_type_sont_vides(tmp_path):
    rapport = {"usage": {"par_type": {}}}
    assert selection.poids(rapport, reglages(tmp_path)) == {}


def test_un_prix_non_numerique_est_refuse_et_nomme(tmp_path):
    fichier = tmp_path / "index.json"
    fichier.write_text(
        json.dumps({"releve": "x", "modeles": {"z/z": {"prix": {"entree": "cher"}}}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as erreur:
        selection.charger_index({}, fichier)
    assert "z/z" in str(erreur.value)
    assert str(fichier) in str(erreur.value)


def test_un_profil_de_hermes_sans_config_yaml_n_est_pas_releve(tmp_path):
    racine = tmp_path / "hermes"
    (racine / "profiles" / "vide").mkdir(parents=True)
    (racine / "profiles" / "ici").mkdir()
    (racine / "profiles" / "ici" / "config.yaml").write_text("a: 1\n", encoding="utf-8")
    (racine / "profiles" / "fichier.txt").write_text("x", encoding="utf-8")
    assert list(selection.empreintes_config(reglages(tmp_path))) == [
        "profiles/ici/config.yaml"
    ]


def test_evaluer_ne_change_aucune_config(tmp_path):
    racine = tmp_path / "hermes"
    racine.mkdir()
    fichier = racine / "config.yaml"
    fichier.write_text("model: m\n", encoding="utf-8")
    index = {
        "releve": "x",
        "modeles": {
            "a/b": {
                "signaux": {"artificial_analysis_intelligence_index": 1},
                "prix": {"entree": 1, "sortie": 1},
                "contexte": 1000,
                "origine": None,
            }
        },
    }
    rapport_usage = {
        "semaine_complete": False,
        "usage": {
            "par_type": {
                "t": {
                    "appels": 1,
                    "tokens_entree": 10,
                    "tokens_sortie": 1,
                    "cout_usd": 0.1,
                    "entree_max": 10,
                    "modeles": {"a/b": 1},
                }
            }
        },
    }
    rapport = selection.evaluer(
        sortie="a/b",
        index=index,
        rapport=rapport_usage,
        reglages=reglages(tmp_path),
        maintenant=datetime(2026, 11, 18, 12, tzinfo=PARIS),
    )
    assert rapport["configs"]["inchangees"] is True
    assert rapport["semaine_complete"] is False
    assert rapport["recommandations"]["t"]["recommande"] == "a/b"
    assert fichier.read_text(encoding="utf-8") == "model: m\n"


def _lancer(monkeypatch, tmp_path, *argv):
    monkeypatch.setattr(cli.config, "charger", lambda chemin=None: reglages(tmp_path))
    parseur = argparse.ArgumentParser()
    cli.register(parseur.add_subparsers(dest="module"))
    args = parseur.parse_args(["evaluateur", *argv])
    return args.func(args)


def test_cli_evaluer_rend_1_si_une_config_change(monkeypatch, tmp_path, capsys):
    index = tmp_path / "index.json"
    index.write_text(
        json.dumps({"releve": "x", "modeles": {"a/b": {"signaux": {}}}}),
        encoding="utf-8",
    )
    usage_json = tmp_path / "usage.json"
    usage_json.write_text(
        json.dumps({"semaine_complete": True, "usage": {"par_type": {}}}),
        encoding="utf-8",
    )
    releves = iter([{"config.yaml": "1"}, {"config.yaml": "2"}])
    monkeypatch.setattr(selection, "empreintes_config", lambda r: next(releves))
    code = _lancer(
        monkeypatch, tmp_path, "evaluer", "--sortie", "a/b", "--usage", str(usage_json),
        "--index", str(index), "--json",
    )  # fmt: skip
    assert code == 1
    assert json.loads(capsys.readouterr().out)["configs"]["inchangees"] is False


def test_cli_sorties_en_json(monkeypatch, tmp_path, capsys):
    avant, apres = tmp_path / "avant.json", tmp_path / "apres.json"
    avant.write_text(
        json.dumps({"releve": "x", "modeles": {"a/b": {}}}), encoding="utf-8"
    )
    apres.write_text(
        json.dumps({"releve": "y", "modeles": {"a/b": {}, "c/d": {}}}), encoding="utf-8"
    )
    code = _lancer(
        monkeypatch,
        tmp_path,
        "sorties",
        "--avant",
        str(avant),
        "--apres",
        str(apres),
        "--json",
    )
    assert code == 0
    assert json.loads(capsys.readouterr().out) == ["c/d"]

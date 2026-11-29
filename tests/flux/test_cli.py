"""`empire flux …` : codes de sortie (0 accepté, 1 refusé, 2 usage) et sorties courtes.

Les réglages sont des réglages réels du module (défauts et chemins temporaires) passés à la
commande ; la lecture d'empire.yaml par le chargeur du harnais est testée dans test_reglages.py.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from empire_harnais.flux import cli as flux_cli

from .conftest import lignes_du_flux
from .kanban_synthetique import base_synthetique


def lancer(argv: list[str], reglages: dict | None = None) -> int:
    analyseur = argparse.ArgumentParser(prog="empire")
    sous = analyseur.add_subparsers(dest="commande", required=True)
    flux_cli.register(sous)
    args = analyseur.parse_args(argv)
    args.reglages = reglages
    return int(args.func(args) or 0)


def test_ecrire_accepte_puis_refuse(reglages, capsys):
    bon = json.dumps({"type": "essai", "source": "pulse", "statut": "ok"})
    assert lancer(["flux", "ecrire", "--evenement", bon], reglages) == 0
    mauvais = json.dumps({"type": "essai", "source": "pulse", "message": "bonjour"})
    assert lancer(["flux", "ecrire", "--evenement", mauvais], reglages) == 1
    assert "message : champ hors de la liste du flux" in capsys.readouterr().out
    assert len(lignes_du_flux(reglages)) == 1


def test_ecrire_avec_un_json_illisible_est_une_erreur_d_usage(reglages):
    assert lancer(["flux", "ecrire", "--evenement", "{pas du json"], reglages) == 2


def test_verifier_un_fichier_sain_et_un_fichier_fautif(tmp_path, reglages, capsys):
    sain = tmp_path / "sain.jsonl"
    ligne = {
        "ts": "2026-10-28T10:00:00+01:00",
        "type": "carte",
        "source": "task_events",
    }
    sain.write_text(json.dumps(ligne) + "\n", encoding="utf-8")
    assert lancer(["flux", "verifier", str(sain)], reglages) == 0
    fautif = tmp_path / "fautif.jsonl"
    fautif.write_text(
        json.dumps({**ligne, "args": "rm"}) + "\npas du json\n", encoding="utf-8"
    )
    assert lancer(["flux", "verifier", "--json", str(fautif)], reglages) == 1
    rapport = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert [m["ligne"] for m in rapport["manques"]] == [1, 2]


def test_verifier_un_fichier_absent_est_une_erreur_d_usage(tmp_path, reglages):
    assert lancer(["flux", "verifier", str(tmp_path / "absent.jsonl")], reglages) == 2


def test_kanban_par_la_ligne_de_commande(reglages, capsys):
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True)
    base_synthetique(hermes / "kanban.db")
    assert lancer(["flux", "kanban"], reglages) == 0
    assert "default : 8 écrits" in capsys.readouterr().out
    assert lancer(["flux", "kanban", "--json"], reglages) == 0
    (rapport,) = json.loads(capsys.readouterr().out)
    assert rapport["ecrits"] == 0 and rapport["curseur"] == 10


def test_kanban_refuse_un_curseur_tenu_pour_une_autre_base(tmp_path, reglages, capsys):
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True)
    base_synthetique(hermes / "kanban.db")
    assert lancer(["flux", "kanban"], reglages) == 0
    autre = tmp_path / "autre.db"
    base_synthetique(autre)
    assert lancer(["flux", "kanban", "--db", str(autre)], reglages) == 1
    assert "ANOMALIE" in capsys.readouterr().out


def test_kanban_initialiser_met_en_service_sans_rejouer_l_histoire(reglages, capsys):
    """W2 : `empire flux kanban --initialiser`, le geste de mise en service d'une instance
    dont le Tableau a déjà une histoire ; rien n'est écrit, le prochain passage ne lit que le
    neuf. Sans effet sur un board dont le curseur est déjà tenu."""
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True)
    base_synthetique(hermes / "kanban.db")
    assert lancer(["flux", "kanban", "--initialiser", "--json"], reglages) == 0
    (rapport,) = json.loads(capsys.readouterr().out)
    assert (rapport["ecrits"], rapport["curseur"]) == (0, 10)
    assert lignes_du_flux(reglages) == []
    assert lancer(["flux", "kanban", "--json"], reglages) == 0
    assert json.loads(capsys.readouterr().out)[0]["ecrits"] == 0


def test_une_config_nommee_mais_absente_est_une_erreur_d_usage(tmp_path):
    assert lancer(["flux", "kanban", "--config", str(tmp_path / "absente.yaml")]) == 2

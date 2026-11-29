"""`empire observateur relire` : le rattrapage en ligne de commande (docs/INTERFACES.md, § 3)."""

from __future__ import annotations

import argparse
import json

from empire_harnais.observateur import cli

from .conftest import ecrire_reglages, lignes_du_flux
from .hermes_reel import exige_hermes


def lancer(*argv: str) -> int:
    analyseur = argparse.ArgumentParser(prog="empire")
    cli.register(analyseur.add_subparsers(dest="commande", required=True))
    args = analyseur.parse_args(["observateur", *argv])
    return args.func(args)


@exige_hermes
def test_relire_en_json(tableau, tmp_path, capsys):
    reglages, _ = tableau
    code = lancer("relire", "--config", str(tmp_path / "empire.yaml"), "--json")
    assert code == 0
    sortie = json.loads(capsys.readouterr().out)
    assert {r["board"] for r in sortie} == {"default", "chantier"}
    assert sum(r["actions"].get("reprise", 0) for r in sortie) == 1
    # W2 : la carte « une » du scénario stale, close par `complete_task` pendant le run de son
    # worker (un script, pas l'outil), n'est plus une clôture humaine : hors patron, rien ne
    # s'écrit (avant W2 : une ligne cloture_humaine, la sixième).
    assert len(lignes_du_flux(reglages)) == 5


@exige_hermes
def test_relire_un_board_en_texte(tableau, tmp_path, capsys):
    code = lancer(
        "relire", "--config", str(tmp_path / "empire.yaml"), "--board", "chantier"
    )
    assert code == 0
    sortie = capsys.readouterr().out
    assert "chantier" in sortie and "bloquee" in sortie


def test_un_fichier_de_reglages_absent_rend_2(tmp_path, capsys):
    assert lancer("relire", "--config", str(tmp_path / "absent.yaml")) == 2
    assert "introuvable" in capsys.readouterr().err


def test_une_commande_hermes_vide_rend_2(tmp_path, capsys):
    (tmp_path / "home").mkdir()
    chemin = ecrire_reglages(tmp_path, commande=[])
    assert lancer("relire", "--config", str(chemin)) == 2
    assert (
        "commandes.hermes : [] ; attendu : au moins un élément"
        in capsys.readouterr().err
    )


def test_une_anomalie_rend_1(tmp_path, capsys):
    (tmp_path / "home").mkdir()
    chemin = ecrire_reglages(tmp_path)
    vide = tmp_path / "vide.db"
    vide.write_bytes(b"")
    code = lancer(
        "relire", "--config", str(chemin), "--board", "default", "--db", str(vide)
    )
    assert code == 1
    assert "default" in capsys.readouterr().out

"""La ligne de commande `empire playbooks …` (codes 0, 1, 2 ; --json ; réglages lus dans empire.yaml)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

from empire_harnais.playbooks import cli

from .conftest import EXEMPLE, RACINE_HERMES, modifie

DOUBLURE = Path(__file__).with_name("doublure_hermes.py")
PROFILS = ["default", "general", "controleur"]


def lancer(*argv: str) -> int:
    parser = argparse.ArgumentParser(prog="empire")
    sous = parser.add_subparsers(dest="commande", required=True)
    cli.register(sous)
    args = parser.parse_args(["playbooks", *argv])
    return args.func(args)


def regler(
    fichier: Path, boards: list[str] | None = None, hermes: str | None = None, **playbooks
) -> None:
    # Les verrous de --executer restent dans le dossier du test.
    playbooks.setdefault("dossier_verrous", str(fichier.parent / "verrous"))
    reglages: dict = {"playbooks": playbooks}
    if hermes is not None:  # commandes.hermes, la clé du socle (INTERFACES § 2)
        reglages["commandes"] = {"hermes": [hermes]}
    if boards is not None:  # boards.production, la clé du socle (INTERFACES § 2)
        reglages["boards"] = {"production": boards}
    fichier.write_text(yaml.safe_dump(reglages), encoding="utf-8")


@pytest.fixture(autouse=True)
def config(tmp_path, monkeypatch):
    """Un empire.yaml propre à chaque test ; Hermes pointe vers un chemin absent."""
    fichier = tmp_path / "empire.yaml"
    regler(fichier, profils=PROFILS, hermes=str(tmp_path / "hermes-absent"))
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    return fichier


def ecrire_playbook(tmp_path: Path, pb: dict) -> str:
    f = tmp_path / "pb.yaml"
    f.write_text(yaml.safe_dump(pb, allow_unicode=True), encoding="utf-8")
    return str(f)


def test_valider_l_exemple(capsys):
    assert lancer("valider", str(EXEMPLE)) == 0
    assert "accepté" in capsys.readouterr().out


@pytest.mark.skipif(
    not (RACINE_HERMES / "profiles").is_dir(), reason="pas d'installation Hermes"
)
def test_valider_l_exemple_contre_les_profils_reels(config, tmp_path):
    regler(config, profils=[])
    assert lancer("valider", str(EXEMPLE)) == 0


def test_valider_refuse_avec_une_ligne_par_manque(base, tmp_path, capsys):
    pb = modifie(base, "revue", assignee="inconnu")
    pb = modifie(pb, "faire", parents=["fantome"])
    assert lancer("valider", ecrire_playbook(tmp_path, pb)) == 1
    lignes = capsys.readouterr().out.strip().splitlines()
    assert lignes[1:] == [
        "carte « faire » : parent « fantome » inexistant",
        "carte « revue » : assignee « inconnu » n'est pas un profil existant",
    ]


def test_valider_en_json(base, tmp_path, capsys):
    pb = modifie(base, "remise", monarque=None)
    assert lancer("valider", ecrire_playbook(tmp_path, pb), "--json") == 1
    sortie = json.loads(capsys.readouterr().out)
    assert sortie["accepte"] is False
    assert sortie["manques"] == [
        "carte « remise » : acte irréversible sans porte du Monarque (monarque: true attendu)"
    ]


def test_valider_un_fichier_absent(tmp_path, capsys):
    assert lancer("valider", str(tmp_path / "absent.yaml")) == 2
    assert "introuvable" in capsys.readouterr().err


def test_les_alias_du_contrat(capsys):
    assert lancer("valider-playbook", str(EXEMPLE)) == 0
    args = [
        "instancier-playbook",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
    ]
    assert lancer(*args) == 0


def test_instancier_rend_le_plan_sans_rien_executer(capsys):
    code = lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
    )
    sortie = capsys.readouterr().out
    assert code == 0
    assert "8 cartes" in sortie and "rien n'est exécuté" in sortie
    assert "--idempotency-key playbook:exemple:e1:cadrage" in sortie
    assert "--triage" not in sortie


def test_instancier_deux_fois_en_json_donne_les_memes_cles(capsys):
    args = [
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
        "--json",
    ]
    lancer(*args)
    premier = json.loads(capsys.readouterr().out)
    lancer(*args)
    second = json.loads(capsys.readouterr().out)
    assert [c["cle"] for c in premier["cartes"]] == [c["cle"] for c in second["cartes"]]
    assert premier == second


def test_board_de_production_refuse_sans_drapeau(capsys):
    code = lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "default",
        "--param",
        "periode=T1",
    )
    assert code == 1
    assert (
        "board « default » : board de production, --production requis"
        in capsys.readouterr().out
    )


def test_board_de_production_accepte_avec_le_drapeau():
    code = lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "default",
        "--param",
        "periode=T1",
        "--production",
    )
    assert code == 0


def test_changer_empire_yaml_change_le_comportement(config):
    regler(config, boards=["chantier"], profils=PROFILS)
    code = lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
    )
    assert code == 1


def test_parametre_mal_ecrit(capsys):
    code = lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode",
    )
    assert code == 2
    assert "--param" in capsys.readouterr().err


def test_instancier_par_nom_dans_le_dossier_des_playbooks(config, tmp_path):
    dossier = tmp_path / "Playbooks"
    dossier.mkdir()
    shutil.copy(EXEMPLE, dossier / "exemple.yaml")
    regler(config, profils=PROFILS, dossier=str(dossier))
    code = lancer(
        "instancier",
        "exemple",
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
    )
    assert code == 0


def test_la_branche_s_ajoute_sur_demande(capsys):
    lancer(
        "instancier",
        str(EXEMPLE),
        "--instance",
        "e1",
        "--board",
        "chantier",
        "--param",
        "periode=T1",
        "--branche",
        "reprise",
        "--json",
    )
    sortie = json.loads(capsys.readouterr().out)
    assert [c["carte"] for c in sortie["cartes"]][-1] == "reprise"
    assert len(sortie["cartes"]) == 9


@pytest.fixture
def doublure(config, tmp_path, monkeypatch) -> Path:
    """La doublure de Hermes branchée par empire.yaml ; rend son fichier d'état."""
    lanceur = tmp_path / "hermes"
    lanceur.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{DOUBLURE}" "$@"\n', encoding="utf-8"
    )
    lanceur.chmod(0o755)
    etat = tmp_path / "etat.json"
    monkeypatch.setenv("DOUBLURE_ETAT", str(etat))
    regler(config, profils=PROFILS, hermes=str(lanceur))
    return etat


EXECUTER_L_EXEMPLE = [
    "instancier",
    str(EXEMPLE),
    "--instance",
    "e1",
    "--board",
    "chantier",
    "--param",
    "periode=T1",
    "--executer",
    "--json",
]


def test_executer_deux_fois_ne_cree_aucun_doublon(doublure, tmp_path, capsys):
    etat = doublure
    args = EXECUTER_L_EXEMPLE
    assert lancer(*args) == 0
    premier = json.loads(capsys.readouterr().out)
    assert lancer(*args) == 0
    second = json.loads(capsys.readouterr().out)
    assert [c["id"] for c in premier["cartes"]] == [c["id"] for c in second["cartes"]]
    assert len(json.loads(etat.read_text(encoding="utf-8"))["chantier"]) == 8
    assert premier["execute"] is True
    assert list((tmp_path / "verrous").iterdir()) == []


def test_dans_un_worker_kanban_executer_est_refuse_mais_le_plan_reste_permis(
    doublure, monkeypatch, capsys
):
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_x")
    assert lancer(*EXECUTER_L_EXEMPLE) == 1
    sortie = json.loads(capsys.readouterr().out)
    assert sortie["accepte"] is False
    assert "HERMES_KANBAN_TASK" in sortie["manques"][0]
    assert not doublure.exists()
    assert lancer(*[a for a in EXECUTER_L_EXEMPLE if a != "--executer"]) == 0
    assert json.loads(capsys.readouterr().out)["execute"] is False

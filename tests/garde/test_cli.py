"""`empire garde ...` : codes de sortie (0 accepté, 1 refusé), sortie courte ou JSON.

Le dossier personnel est factice (HOME dans tmp) : les défauts du garde (`~/.hermes`,
`~/empire/garde/...`) y pointent, rien ne touche la vraie installation.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from empire_harnais.garde import cli
from empire_harnais.garde.adaptateurs import enrober_hermes


@pytest.fixture
def maison(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = Path(os.path.realpath(tmp_path)) / "maison"
    for nom in ("chasseur", "juriste", "poste", "poste-essai"):
        (home / ".hermes/profiles" / nom).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.chdir(home)
    return home


def lancer(*argv: str) -> int:
    parser = argparse.ArgumentParser(prog="empire")
    cli.register(parser.add_subparsers(dest="commande", required=True))
    args = parser.parse_args(list(argv))
    return args.func(args)


def test_verifier_chemin(maison: Path, capsys):
    assert lancer("garde", "verifier-chemin", str(maison / ".hermes/config.yaml")) == 1
    assert "configuration racine" in capsys.readouterr().out
    assert (
        lancer(
            "garde", "verifier-chemin", str(maison / ".hermes/profiles/poste-essai/x")
        )
        == 0
    )
    assert capsys.readouterr().out.strip() == "Accepté."


def test_verifier_chemin_en_json(maison: Path, capsys):
    lancer(
        "garde",
        "verifier-chemin",
        "--json",
        str(maison / ".hermes/profiles/juriste/SOUL.md"),
    )
    sortie = json.loads(capsys.readouterr().out)
    assert sortie["accepte"] is False
    assert sortie["motifs"][0]["code"] == "profil_en_service"


def test_verifier_bash(maison: Path):
    assert (
        lancer("garde", "verifier-bash", "echo x > ~/.hermes/profiles/poste/SOUL.md")
        == 1
    )
    assert lancer("garde", "verifier-bash", "cat ~/.hermes/profiles/poste/SOUL.md") == 0


def test_carte(maison: Path, capsys):
    assert lancer("garde", "carte", "default", "poste-essai") == 1
    assert "Q48" in capsys.readouterr().out
    assert lancer("garde", "carte", "chantier", "poste-essai") == 0
    (maison / ".hermes/profiles/poste/gateway.parked").write_text("")
    assert lancer("garde", "carte", "default", "poste") == 1


def test_hermes_a_blanc(maison: Path, capsys):
    assert (
        lancer(
            "garde", "hermes", "--a-blanc", "--", "-p", "juriste", "cron", "create", "x"
        )
        == 1
    )
    assert "profil en service" in capsys.readouterr().out
    assert (
        lancer(
            "garde", "hermes", "--a-blanc", "--", "-p", "poste-essai", "cron", "list"
        )
        == 0
    )


def test_hermes_lance_le_binaire_seulement_si_accepte(maison: Path, tmp_path: Path):
    temoin = tmp_path / "lance.txt"
    faux_hermes = tmp_path / "hermes-temoin"
    faux_hermes.write_text(f'#!/bin/sh\necho "$@" >> {temoin}\nexit 7\n')
    faux_hermes.chmod(0o755)
    reglages = {"commandes": {"hermes": [str(faux_hermes)]}}  # clé du socle (INTERFACES § 2)
    code, verdict = enrober_hermes(["-p", "juriste", "cron", "rm", "x"], reglages)
    assert (code, verdict.accepte, temoin.exists()) == (1, False, False)
    code, verdict = enrober_hermes(
        ["--", "-p", "poste-essai", "cron", "rm", "x"], reglages
    )
    assert (code, verdict.accepte) == (7, True)
    assert temoin.read_text() == "-p poste-essai cron rm x\n"


def test_autorisations(maison: Path, capsys):
    dossier = maison / "Empire/garde/autorisations"
    dossier.mkdir(parents=True)
    (dossier / "a.yaml").write_text(
        "fiche: releve-poste\ncibles: [profil:poste]\necheance: 2099-01-01\n"
    )
    (dossier / "b.yaml").write_text(
        "fiche: c2-ancienne\ncibles: [crontab]\necheance: 2020-01-01\n"
    )
    (dossier / "c.yaml").write_text("fiche: x\n")
    assert lancer("garde", "autorisations") == 0
    sortie = capsys.readouterr().out
    assert "releve-poste : valide" in sortie
    assert "c2-ancienne : échue" in sortie
    assert "Rejetée" in sortie and "champ manquant" in sortie
    assert (
        lancer(
            "garde", "verifier-chemin", str(maison / ".hermes/profiles/poste/SOUL.md")
        )
        == 0
    )
    assert lancer("garde", "verifier-chemin", str(dossier / "d.yaml")) == 1


def test_le_journal_garde_chaque_verdict(maison: Path):
    lancer("garde", "carte", "default", "poste-essai")
    lancer("garde", "hermes", "--a-blanc", "--", "-p", "poste-essai", "cron", "list")
    lignes = (maison / "Empire/garde/journal.jsonl").read_text().splitlines()
    verdicts = [(json.loads(x)["adaptateur"], json.loads(x)["verdict"]) for x in lignes]
    assert verdicts == [("carte", "refuse"), ("hermes", "accepte")]

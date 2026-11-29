"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés lues par le garde.

Chaque essai joue la même scène avec deux valeurs de la clé ; seule la clé change. Le reste
des réglages est celui du montage de `conftest.py` (installation factice sous `tmp_path`).
"""

from __future__ import annotations

import os
import shlex
from copy import deepcopy
from pathlib import Path

from empire_harnais.garde import etat, journal
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import Action, verifier


def _avec(reglages: dict, **garde) -> dict:
    neuf = deepcopy(reglages)
    neuf["garde"].update(garde)
    return neuf


def _codes(action: Action, reglages: dict) -> list[str]:
    return [m.code for m in verifier(action, reglages).motifs]


def test_r39_boards__production(reglages):
    # Lecteurs : src/empire_harnais/garde/reglages.py:25 et :88 (`boards.production`).
    argv = shlex.split("kanban --board prod decompose t_1")

    def codes(boards: list[str]) -> list[str]:
        r = {**reglages, "boards": {"production": boards}}
        reg = construire(r)
        return [
            m.code for m in verifier(actions_hermes(argv, reg, cwd="/tmp"), reg).motifs
        ]

    assert codes(["prod"]) == ["board_production_modele"]
    assert codes(["autre"]) == []


def test_r39_garde__crontab_chemins(reglages, tmp_path: Path):
    # Lecteur : src/empire_harnais/garde/reglages.py:143 (`garde.crontab_chemins`).
    cible = Action("ecriture", chemin=str(tmp_path / "tabs-a" / "amadeus"))
    gardee = _avec(reglages, crontab_chemins=[str(tmp_path / "tabs-a")])
    autre = _avec(reglages, crontab_chemins=[str(tmp_path / "tabs-b")])
    assert _codes(cible, gardee) == ["crontab"]
    assert _codes(cible, autre) == []


def test_r39_garde__dossier_alias(reglages, tmp_path: Path, hermes: Path):
    # Lecteur : src/empire_harnais/garde/reglages.py:148 (`garde.dossier_alias`).
    alias = tmp_path / "alias"
    alias.mkdir()
    (alias / "juriste").write_text(
        '#!/bin/sh\nexec /x/.hermes/bin/hermes -p juriste "$@"\n'
    )
    env = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"}

    def accepte(dossier: Path) -> bool:
        r = _avec(reglages, dossier_alias=str(dossier))
        reg = construire(r)
        return verifier(
            analyser_bash("juriste cron rm abc", "/tmp", reg, env), reg
        ).accepte

    assert accepte(alias) is False
    assert accepte(tmp_path / "vide") is True


def test_r39_garde__etat(reglages, hermes: Path):
    # Lecteurs : src/empire_harnais/garde/etat.py:47 et :52 (`garde.etat`).
    def elements(liste: list[str]) -> dict:
        r = _avec(reglages, etat={"elements": liste})
        profil = etat.relever(r)["profils"]["default"]
        return {nom: fiche["type"] for nom, fiche in profil["elements"].items()}

    assert elements(["SOUL.md"]) == {"SOUL.md": "fichier"}
    assert elements(["config.yaml", "skills"]) == {
        "config.yaml": "fichier",
        "skills": "absent",
    }


def test_r39_garde__journal(reglages, tmp_path: Path):
    # Lecteur : src/empire_harnais/garde/reglages.py:146 (`garde.journal`).
    un, deux = tmp_path / "un" / "j.jsonl", tmp_path / "deux" / "j.jsonl"
    reg_un = construire(_avec(reglages, journal=str(un)))
    reg_deux = construire(_avec(reglages, journal=str(deux)))
    assert journal.consigner(reg_un, {"source": "essai"})
    assert un.is_file() and not deux.exists()
    assert journal.consigner(reg_deux, {"source": "essai"})
    assert deux.read_text().count("\n") == 1 and un.read_text().count("\n") == 1


def test_r39_garde__proteger_autorisations(reglages, tmp_path: Path):
    # Lecteur : src/empire_harnais/garde/reglages.py:145 (`garde.proteger_autorisations`).
    cible = Action("ecriture", chemin=str(tmp_path / "autorisations" / "c2-x.yaml"))
    assert _codes(cible, _avec(reglages, proteger_autorisations=True)) == [
        "autorisations"
    ]
    assert _codes(cible, _avec(reglages, proteger_autorisations=False)) == []

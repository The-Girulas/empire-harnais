"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par `playbooks`.

Les réglages passent par le dictionnaire que reçoivent les fonctions du module, ou par un
`empire.yaml` sous `tmp_path` que lit la commande ; seule la valeur de la clé change entre deux
passages.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest
import yaml

from empire_harnais.playbooks import cli, index
from empire_harnais.playbooks.executer import ErreurExecution, executer, verrou
from empire_harnais.playbooks.installer import installer
from empire_harnais.playbooks.instancier import Refus, planifier
from empire_harnais.playbooks.valider import valider

from .conftest import PROFILS

DOUBLURE = Path(__file__).with_name("doublure_hermes.py")


def _plan(pb, playbooks: dict, **options):
    arguments = {
        "instance": "i1",
        "board": "chantier",
        "parametres": {"periode": "T1"},
        "profils": PROFILS,
        "reglages": {"playbooks": playbooks},
    }
    arguments.update(options)
    return planifier(pb, **arguments)


def _valeur_apres(argv, option: str) -> str:
    return argv[argv.index(option) + 1]


def test_r39_playbooks__auteur(base):
    # Lecteur : src/empire_harnais/playbooks/instancier.py:257 (`playbooks.auteur`, `--created-by`).
    a = _plan(base, {"auteur": "auteur-a"}).commandes[0].argv
    b = _plan(base, {"auteur": "auteur-b"}).commandes[0].argv
    assert _valeur_apres(a, "--created-by") == "auteur-a"
    assert _valeur_apres(b, "--created-by") == "auteur-b"


def test_r39_playbooks__cle_idempotence(base):
    # Lecteur : src/empire_harnais/playbooks/instancier.py:158 (`playbooks.cle_idempotence`).
    a = _plan(base, {"cle_idempotence": ["playbook", "instance", "carte"]})
    b = _plan(base, {"cle_idempotence": ["carte", "instance", "playbook"]})
    assert a.commandes[0].cle == "playbook:essai:i1:cadrage"
    assert b.commandes[0].cle == "playbook:cadrage:i1:essai"


def test_r39_playbooks__prefixe_cle(base):
    # Lecteur : src/empire_harnais/playbooks/instancier.py:175 (`playbooks.prefixe_cle`).
    a = _plan(base, {"prefixe_cle": "pb"})
    b = _plan(base, {"prefixe_cle": "autre"})
    assert a.commandes[0].cle == "pb:essai:i1:cadrage"
    assert b.commandes[0].cle == "autre:essai:i1:cadrage"


def test_r39_playbooks__portes_par_etape(base):
    # Lecteur : src/empire_harnais/playbooks/valider.py:70 (`playbooks.portes_par_etape`).
    defaut = {"2": "P1", "9": "P6", "10": "P7", "11": "P8"}
    autre = {"2": "P1", "9": "P7", "10": "P7", "11": "P8"}
    assert valider(base, PROFILS, {"playbooks": {"portes_par_etape": defaut}}) == []
    manques = valider(base, PROFILS, {"playbooks": {"portes_par_etape": autre}})
    assert manques == ["carte « faire » : porte P6 au lieu de P7 pour l'étape 9"]


def test_r39_playbooks__etapes_irreversibles(base):
    # Lecteur : src/empire_harnais/playbooks/valider.py:71 (`playbooks.etapes_irreversibles`).
    une = valider(base, PROFILS, {"playbooks": {"etapes_irreversibles": [11]}})
    deux = valider(base, PROFILS, {"playbooks": {"etapes_irreversibles": [9, 11]}})
    assert une == []
    assert len(deux) == 1
    assert deux[0].startswith("carte « faire »")


def _config(tmp_path, monkeypatch, playbooks: dict, nom: str) -> None:
    fichier = tmp_path / nom
    fichier.write_text(yaml.safe_dump({"playbooks": playbooks}), encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))


def _lancer(*argv: str) -> int:
    parser = argparse.ArgumentParser(prog="empire")
    sous = parser.add_subparsers(dest="commande", required=True)
    cli.register(sous)
    args = parser.parse_args(["playbooks", *argv])
    return args.func(args)


def test_r39_playbooks__profils(base, tmp_path, monkeypatch, capsys):
    # Lecteur : src/empire_harnais/playbooks/profils.py:60 (`playbooks.profils`), lu par
    # `empire playbooks valider`.
    fichier = tmp_path / "pb.yaml"
    fichier.write_text(yaml.safe_dump(base, allow_unicode=True), encoding="utf-8")
    _config(tmp_path, monkeypatch, {"profils": sorted(PROFILS)}, "a.yaml")
    assert _lancer("valider", str(fichier)) == 0
    capsys.readouterr()
    _config(tmp_path, monkeypatch, {"profils": ["default"]}, "b.yaml")
    assert _lancer("valider", str(fichier)) == 1
    sortie = capsys.readouterr().out
    assert "general" in sortie and "controleur" in sortie


def test_r39_playbooks__dossier(tmp_path):
    # Lecteur : src/empire_harnais/playbooks/installer.py:53 (`playbooks.dossier`, l'arrivée).
    source = tmp_path / "source"
    source.mkdir()
    (source / "p.yaml").write_text("playbook: p\nversion: 1\n", encoding="utf-8")
    un, deux = tmp_path / "un", tmp_path / "deux"
    installer({"playbooks": {"dossier": str(un)}}, source=source, executer=True)
    assert (un / "p.yaml").is_file()
    assert not deux.exists()
    installer({"playbooks": {"dossier": str(deux)}}, source=source, executer=True)
    assert (deux / "p.yaml").is_file()


def test_r39_playbooks__skill_index(tmp_path):
    # Lecteur : src/empire_harnais/playbooks/index.py:86 (`playbooks.skill_index`).
    dossier = tmp_path / "playbooks"
    dossier.mkdir()
    textes = {}
    for nom in ("index-a", "index-b"):
        sortie = tmp_path / nom
        index.ecrire_skill(dossier, sortie, {"playbooks": {"skill_index": nom}})
        textes[nom] = (sortie / "SKILL.md").read_text(encoding="utf-8")
    assert textes["index-a"].startswith("---\nname: index-a\n")
    assert textes["index-b"].startswith("---\nname: index-b\n")


def test_r39_playbooks__dossier_verrous(base, tmp_path):
    # Lecteur : src/empire_harnais/playbooks/executer.py:78 (`playbooks.dossier_verrous`).
    plan = _plan(base, {})
    bon = tmp_path / "verrous"
    occupe = tmp_path / "fichier"
    occupe.write_text("x", encoding="utf-8")
    with verrou(plan, {"playbooks": {"dossier_verrous": str(bon)}}):
        presents = sorted(p.name for p in bon.iterdir())
    assert presents == ["empire-playbook-chantier-essai-i1.lock"]
    assert list(bon.iterdir()) == []
    with pytest.raises(Refus) as e:
        with verrou(plan, {"playbooks": {"dossier_verrous": str(occupe)}}):
            pass
    assert "inutilisable" in e.value.manques[0]


def test_r39_playbooks__delai_commande_s(base, tmp_path, monkeypatch):
    # Lecteur : src/empire_harnais/playbooks/executer.py:140 (`playbooks.delai_commande_s`).
    lanceur = tmp_path / "hermes"
    lanceur.write_text(
        f'#!/bin/sh\nsleep 0.5\nexec "{sys.executable}" "{DOUBLURE}" "$@"\n',
        encoding="utf-8",
    )
    lanceur.chmod(0o755)
    monkeypatch.setenv("DOUBLURE_ETAT", str(tmp_path / "etat.json"))
    monkeypatch.delenv("DOUBLURE_ECHEC", raising=False)
    base_reglages = {
        "commandes": {"hermes": [str(lanceur)]},
        "chemins": {"hermes": str(tmp_path / "hermes-racine")},
    }

    def reglages(delai: float) -> dict:
        playbooks = {"dossier_verrous": str(tmp_path / "v"), "delai_commande_s": delai}
        return {**base_reglages, "playbooks": playbooks}

    plan = planifier(
        base, instance="i1", board="chantier", parametres={"periode": "T1"},
        profils=PROFILS, reglages=reglages(30),
    )  # fmt: skip
    with pytest.raises(ErreurExecution, match="lancement impossible"):
        executer(plan, reglages=reglages(0.2))
    ids = executer(plan, reglages=reglages(30))
    assert sorted(ids) == ["cadrage", "faire", "remise", "revue"]

"""Des autorisations au plus juste (W4, R13) : `commande` borne une autorisation à une commande.

Le manque de la recette (verdicts.json, R13) : l'autorisation de la démonstration ouvrait
`profil:default` et `config_racine` entières, et un Write de la config racine passait par
elle. Une autorisation qui nomme sa commande n'accepte plus que celle-là. Sans `commande`,
rien ne change (rétrocompatible : les tests de test_regles.py le tiennent aussi).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from empire_harnais.garde import autorisations as auto
from empire_harnais.garde import cli
from empire_harnais.garde.adaptateurs import crochet_claude, enrober_hermes
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import Action, verifier

COMMANDE = "hermes -p default config set kanban.auto_decompose"


def poser(dossier: Path, commande: object = COMMANDE, nom: str = "c2-demo") -> Path:
    lignes = [
        f"fiche: {nom}",
        "cibles: [profil:default, config_racine]",
        "echeance: 2099-01-01T00:00:00+01:00",
    ]
    if commande is not None:
        lignes.append(f"commande: {json.dumps(commande)}")
    fichier = dossier / f"{nom}.yaml"
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return fichier


@pytest.fixture
def juger(hermes: Path, reglages: dict, autorisations: Path):
    reg = construire(reglages)
    env = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"}

    def _juger(commande: str):
        commande = commande.replace("@H", str(hermes))
        return verifier(analyser_bash(commande, "/tmp", reg, env), reg)

    return _juger


def test_la_commande_nommee_passe(juger, autorisations: Path):
    poser(autorisations)
    v = juger(f"{COMMANDE} false")
    assert v.accepte, v.lignes()
    assert v.autorisations == ("c2-demo",)
    # Le programme se compare par son nom, et les préfixes sont retirés comme ailleurs.
    assert juger(f"rtk proxy /usr/local/bin/{COMMANDE} false").accepte


def test_une_autre_commande_sur_la_meme_cible_est_refusee(juger, autorisations: Path):
    poser(autorisations)
    for autre in (
        "hermes -p default config set kanban.default_assignee x",
        "hermes -p default config set kanban.auto_decompose_bis false",
        "hermes -p default cron pause abc",
        "echo x >> @H/config.yaml",
        "sed -i '' 's/a/b/' @H/config.yaml",
        "rm @H/SOUL.md",
    ):
        v = juger(autre)
        assert not v.accepte, autre
        assert v.autorisations == ()


def test_le_refus_dit_ce_que_l_autorisation_permet(juger, autorisations: Path):
    poser(autorisations)
    v = juger("echo x >> @H/config.yaml")
    assert f"L'autorisation « c2-demo » ne couvre que : {COMMANDE}." in v.lignes()[0]


def test_une_redirection_de_la_commande_nommee_est_refusee(juger, autorisations: Path):
    """La redirection n'est pas la commande : elle écrit ailleurs, en son nom propre."""
    poser(autorisations)
    v = juger(f"{COMMANDE} false > @H/SOUL.md")
    assert [m.code for m in v.motifs] == ["profil_en_service"]
    assert not juger(f"{COMMANDE} false; echo x >> @H/config.yaml").accepte
    assert not juger(f"{COMMANDE} $(rm @H/SOUL.md)").accepte


def test_un_write_ou_un_edit_n_est_pas_la_commande(
    hermes: Path, reglages, autorisations
):
    poser(autorisations)
    v = verifier(
        Action("ecriture", chemin=str(hermes / "config.yaml"), detail="Write"), reglages
    )
    assert [m.code for m in v.motifs] == ["config_racine"]
    for outil in ("Write", "Edit"):
        entree = {"hook_event_name": "PreToolUse", "tool_name": outil, "cwd": "/tmp",
                  "tool_input": {"file_path": str(hermes / "config.yaml")}}  # fmt: skip
        code, message = crochet_claude(json.dumps(entree), reglages)
        assert code == 2 and "configuration racine" in message


def test_sans_commande_l_autorisation_ouvre_toute_la_cible(juger, autorisations: Path):
    """Rétrocompatible : une autorisation sans `commande` vaut comme avant W4."""
    poser(autorisations, commande=None)
    assert juger("echo x >> @H/config.yaml").accepte
    assert juger("hermes -p default cron pause abc").accepte


def test_plusieurs_commandes(juger, autorisations: Path):
    poser(autorisations, commande=[COMMANDE, "hermes -p default cron pause abc"])
    assert juger(f"{COMMANDE} false").accepte
    assert juger("hermes -p default cron pause abc").accepte
    assert not juger("hermes -p default cron resume abc").accepte


def test_l_enrobage_hermes_suit_la_meme_borne(reglages: dict, autorisations: Path):
    poser(autorisations)
    argv = COMMANDE.split()[1:] + ["false"]
    code, verdict = enrober_hermes(argv, reglages, executer=False)
    assert (code, verdict.autorisations) == (0, ("c2-demo",))
    code, verdict = enrober_hermes(
        ["-p", "default", "cron", "pause", "a"], reglages, executer=False
    )
    assert code == 1


@pytest.mark.parametrize("brute", ["", "   ", [], ["ok", ""], 3, "hermes 'ouvert"])
def test_une_commande_mal_formee_rejette_l_autorisation(autorisations: Path, brute):
    poser(autorisations, commande=brute)
    lues, rejets = auto.charger(str(autorisations))
    assert lues == []
    assert rejets and "commande" in rejets[0][1]


def test_la_liste_des_autorisations_montre_la_commande(
    autorisations: Path, reglages: dict, tmp_path: Path, capsys, monkeypatch
):
    poser(autorisations)
    import yaml

    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(reglages), encoding="utf-8")
    parser = argparse.ArgumentParser(prog="empire")
    cli.register(parser.add_subparsers(dest="commande", required=True))
    args = parser.parse_args(
        ["garde", "--config", str(fichier), "autorisations", "--json"]
    )
    assert args.func(args) == 0
    sortie = json.loads(capsys.readouterr().out)
    assert sortie["autorisations"][0]["commandes"] == [COMMANDE]
    args = parser.parse_args(["garde", "--config", str(fichier), "autorisations"])
    args.func(args)
    assert f"seulement : {COMMANDE}" in capsys.readouterr().out

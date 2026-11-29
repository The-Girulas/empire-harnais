"""Paquet de finition, FIN-6 : `organisation.recruter` juge une recrue avant tout geste de la
création (V2-7, « Branchements » ; arbitrage 16 de l'intégration de la vague 2).

Spécification : [source privée]. L'instance d'essai
part de l'exemple empire.yaml (six généraux et le Contrôleur sous l'orchestratrice), ses chemins
sous `tmp_path`. Le programme `hermes` est un faux qui note chaque appel ; rien d'autre n'est lancé.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
MOTIF_HUIT = (
    "envergure : default : 8 subordonnés directs après recrue, au-delà de 7 ; "
    "un échelon intermédiaire"
)
TABLE = {"actions_sans_porte": [], "plafonds_jour": {}}


@pytest.fixture
def instance(tmp_path: Path, monkeypatch):
    """Une racine de Hermes d'essai, un faux `hermes`, et `ecrire(**sections)` qui pose un
    empire.yaml chargé par le vrai chargeur et rend son chemin."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    for nom in [n for n in os.environ if n.startswith("HERMES_")]:
        monkeypatch.delenv(nom)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    hermes = tmp_path / "hermes"
    (hermes / "profiles").mkdir(parents=True)
    (hermes / "config.yaml").write_text("model:\n  default: essai\n", encoding="utf-8")
    (hermes / "SOUL.md").write_text("default\n", encoding="utf-8")
    poste = hermes / "profiles" / "poste"
    poste.mkdir()
    (poste / "config.yaml").write_text("model:\n  default: essai\n", encoding="utf-8")
    (poste / "SOUL.md").write_text("# La Poste\n", encoding="utf-8")
    faux = tmp_path / "bin" / "hermes"
    faux.parent.mkdir()
    faux.write_text(
        f'#!/bin/sh\necho "$@" >> "{tmp_path / "appels.txt"}"\n', encoding="utf-8"
    )
    faux.chmod(0o755)
    base = yaml.safe_load(EMPIRE.read_text(encoding="utf-8"))

    def ecrire(**sections) -> Path:
        donnees = config.fusionner(
            base,
            {
                "chemins": {"hermes": str(hermes)},
                "garde": {
                    "dossier_autorisations": str(tmp_path / "autorisations"),
                    "journal": str(tmp_path / "garde" / "journal.jsonl"),
                    "dossier_alias": str(tmp_path / "alias"),
                },
                "commandes": {"hermes": [str(faux)]},
            },
        )
        donnees = config.fusionner(donnees, sections)
        chemin = tmp_path / "empire.yaml"
        chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        config.charger(chemin)
        return chemin

    return ecrire


def _fiche(tmp_path: Path, profil: str) -> Path:
    source = tmp_path / "profils" / profil
    source.mkdir(parents=True, exist_ok=True)
    (source / "SOUL.md").write_text(f"# {profil}\n", encoding="utf-8")
    fiche = tmp_path / f"fiche-{profil}.yaml"
    donnees = {
        "profil": profil,
        "description": "Une recrue d'essai.",
        "source": str(source),
        "fichiers": ["SOUL.md"],
        "reglages": {},
        "routines": [],
    }
    fiche.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return fiche


def _clone(tmp_path: Path, source: str) -> Path:
    fiche = tmp_path / f"clone-{source}.yaml"
    fiche.write_text(yaml.safe_dump({"clone_de": source}), encoding="utf-8")
    return fiche


def _construire(chemin_config: Path, fiche: Path) -> list[str]:
    """Les motifs du refus de la création, `[]` si le plan se construit."""
    from empire_harnais.creation import fiche as fiche_mod
    from empire_harnais.creation import plan

    reglages = config.charger(chemin_config)
    motifs = fiche_mod.compiler(config.valeur(reglages, "secrets.motifs"))
    try:
        plan.construire(fiche_mod.lire(fiche), reglages, motifs)
    except fiche_mod.Refus as e:
        return list(e.motifs)
    return []


def _envergure(n: int) -> dict:
    return {"organisation": {"envergure_max": n}}


@pytest.mark.parametrize("borne, refusee", [(7, True), (8, False)])
def test_fin_6_essai_a_deux_valeurs_de_l_envergure(tmp_path, instance, borne, refusee):
    chemin = instance(**_envergure(borne))
    motifs = _construire(chemin, _fiche(tmp_path, "recrue"))
    if refusee:
        assert MOTIF_HUIT in motifs, motifs
    else:
        assert motifs == []


def test_fin_6_la_commande_refuse_avant_tout_geste(tmp_path, instance, capsys):
    from empire_harnais.cli import main

    chemin = instance(**_envergure(7))
    fiche = _fiche(tmp_path, "recrue")
    code = main(
        [
            "creation",
            "creer",
            str(fiche),
            "--config",
            str(chemin),
            "--executer",
            "--json",
        ]
    )
    sortie = json.loads(capsys.readouterr().out)
    assert not (tmp_path / "appels.txt").exists(), "un geste est parti avant le refus"
    assert code == 1
    assert MOTIF_HUIT in sortie["donnees"]["refus"]


def test_fin_6_une_recrue_declaree_n_est_pas_un_doublon(tmp_path, instance):
    chemin = instance(**_envergure(7))
    assert _construire(chemin, _fiche(tmp_path, "forge")) == []


def test_fin_6_le_controleur_nomme_par_profils_n_est_pas_un_doublon(tmp_path, instance):
    """`profils.controleur` le compte parmi les subordonnés (V27-1) : sa création n'en fait
    pas un doublon de lui-même."""
    chemin = instance(**_envergure(7))
    assert _construire(chemin, _fiche(tmp_path, "controleur")) == []


def test_fin_6_le_chef_de_la_recrue_vient_de_sa_table(tmp_path, instance):
    inconnu = instance(
        generaux={"recrue": {**TABLE, "chef": "inconnu"}}, **_envergure(7)
    )
    motifs = _construire(inconnu, _fiche(tmp_path, "recrue"))
    assert "chef : chef inconnu inconnu" in motifs, motifs


def test_fin_6_une_recrue_sous_un_general_decharge_l_orchestratrice(tmp_path, instance):
    chemin = instance(generaux={"recrue": {**TABLE, "chef": "forge"}}, **_envergure(7))
    assert _construire(chemin, _fiche(tmp_path, "recrue")) == []


def test_fin_6_un_clone_d_essai_n_est_pas_un_recrutement(tmp_path, instance):
    chemin = instance(**_envergure(7))
    assert _construire(chemin, _clone(tmp_path, "poste")) == []

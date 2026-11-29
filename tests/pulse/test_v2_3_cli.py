"""V2-3, V23-14 : la sous-commande `empire pulse couts`.

Spécification : `[source privée]` du dépôt de la campagne. Deux voies : par
`empire_harnais.cli.main` et un empire.yaml d'essai (sans clé neuve, que le schéma refuserait
avant l'intégration) ; et par le `register` de `pulse/cli.py`, réglages posés sur `args.reglages`
comme le lit `_reglages`. Le faux hermes est un script Python qui note son argv : rien ne lance
hermes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais.cli import main
from empire_harnais.pulse import cli as pulse_cli

from . import montage_v2_3 as m

FENETRE = [
    "--depuis",
    "2026-11-20T00:00:00+00:00",
    "--jusqu-a",
    "2026-11-21T00:00:00+00:00",
]


@pytest.fixture
def hermes(tmp_path: Path) -> Path:
    return m.arbre(tmp_path)


def preparer(tmp_path: Path, hermes: Path, **pulse: Any) -> dict:
    reglages = m.reglages(tmp_path, hermes, **pulse)
    m.ecrire_flux(reglages, m.EVENEMENTS)
    return reglages


def config(tmp_path: Path, reglages: dict) -> Path:
    chemin = tmp_path / "empire.yaml"
    donnees = {
        "chemins": reglages["chemins"],
        "profils": {"orchestrateur": m.ORCHESTRATEUR, "controleur": m.CONTROLEUR},
        "pulse": {"profils": reglages["pulse"]["profils"]},
    }
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return chemin


def lancer(argv: list[str], reglages: dict) -> int:
    analyseur = argparse.ArgumentParser(prog="empire")
    pulse_cli.register(analyseur.add_subparsers(dest="commande"))
    args = analyseur.parse_args(["pulse", "couts", *argv])
    args.reglages = reglages
    return args.func(args)


def faux_hermes(tmp_path: Path) -> tuple[list[str], Path]:
    script = tmp_path / "faux_hermes.py"
    notes = tmp_path / "appels.jsonl"
    script.write_text(
        "import json, sys\n"
        f"with open({str(notes)!r}, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n",
        encoding="utf-8",
    )
    return [sys.executable, str(script)], notes


def sortie_json(capsys: pytest.CaptureFixture) -> dict:
    return json.loads(capsys.readouterr().out)


def test_v23_14_par_main_sans_depassement(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(tmp_path, hermes)
    code = main(["pulse", "couts", *FENETRE, "--config", str(config(tmp_path, reglages)),
                 "--json"])  # fmt: skip
    assert code == 0
    doc = sortie_json(capsys)
    assert {"accepte", "rapport", "depassements", "cartes"} <= set(doc)
    assert doc["accepte"] is True
    assert doc["depassements"] == [] and doc["cartes"] == []
    assert doc["rapport"]["generaux"]["juriste"]["cout_usd"] == pytest.approx(0.77)
    assert doc["rapport"]["total_usd"] == pytest.approx(0.97)


def test_v23_14_texte(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    assert lancer(FENETRE, reglages) == 1
    lignes = capsys.readouterr().out.splitlines()
    assert "juriste : 0.7700 USD" in lignes
    assert f"{m.CONTROLEUR} : 0.2000 USD" in lignes
    assert "dépassement : juriste jour" in lignes


def test_v23_14_depassement_et_cartes_sans_envoi(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    commande, notes = faux_hermes(tmp_path)
    reglages["commandes"]["hermes"] = commande
    assert lancer([*FENETRE, "--cartes", "--json"], reglages) == 1
    doc = sortie_json(capsys)
    assert doc["accepte"] is False
    (d,) = doc["depassements"]
    assert (d["profil"], d["periode"]) == ("juriste", "jour")
    (carte,) = doc["cartes"]
    assert set(carte) >= {"profil", "titre", "cle", "argv"}
    assert carte["profil"] == m.ORCHESTRATEUR
    assert carte["cle"] == "pulse-cout-juriste-jour-20261121"
    assert carte["argv"][: len(commande)] == commande
    assert "code" not in carte
    assert not notes.exists()


def test_v23_14_envoyer(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    commande, notes = faux_hermes(tmp_path)
    reglages["commandes"]["hermes"] = commande
    assert lancer([*FENETRE, "--cartes", "--envoyer", "--json"], reglages) == 1
    (carte,) = sortie_json(capsys)["cartes"]
    assert carte["code"] == 0
    (argv,) = [json.loads(x) for x in notes.read_text(encoding="utf-8").splitlines()]
    assert argv == carte["argv"][len(commande) :]
    assert argv[:4] == ["-p", m.ORCHESTRATEUR, "kanban", "create"]


def test_v23_14_envoyer_sans_cartes(tmp_path: Path, hermes: Path) -> None:
    reglages = preparer(tmp_path, hermes)
    assert lancer([*FENETRE, "--envoyer"], reglages) == 2


@pytest.mark.parametrize(
    "fenetre",
    [
        ["--depuis", "2026-11-20T00:00:00", "--jusqu-a", "2026-11-21T00:00:00+00:00"],
        [
            "--depuis",
            "2026-11-21T00:00:00+00:00",
            "--jusqu-a",
            "2026-11-20T00:00:00+00:00",
        ],
    ],
)
def test_v23_14_erreurs_d_usage(
    tmp_path: Path, hermes: Path, fenetre: list[str]
) -> None:
    assert lancer(fenetre, preparer(tmp_path, hermes)) == 2


def test_v23_14_fichier_absent(tmp_path: Path, hermes: Path) -> None:
    reglages = preparer(tmp_path, hermes)
    assert (
        lancer([*FENETRE, "--retours", str(tmp_path / "absent.jsonl")], reglages) == 2
    )


def test_v23_14_sortie(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(tmp_path, hermes)
    dossier = tmp_path / "rapport"
    assert lancer([*FENETRE, "--sortie", str(dossier), "--json"], reglages) == 0
    doc = sortie_json(capsys)
    assert json.loads((dossier / "couts.json").read_text(encoding="utf-8")) == doc
    assert "juriste" in (dossier / "couts.md").read_text(encoding="utf-8")


def test_v23_14_flux(tmp_path: Path, hermes: Path) -> None:
    reglages = preparer(tmp_path, hermes)
    assert lancer([*FENETRE, "--flux"], reglages) == 0
    jour = Path(reglages["chemins"]["flux"]) / "2026-11-21.jsonl"
    lignes = [json.loads(x) for x in jour.read_text(encoding="utf-8").splitlines()]
    couts = [x for x in lignes if x["type"] == "cout"]
    assert {x["profil"] for x in couts} == {"default", "juriste", m.CONTROLEUR}
    assert {x["statut"] for x in couts} == {"releve"}


def test_v23_14_previsions_et_retours(
    tmp_path: Path, hermes: Path, capsys: pytest.CaptureFixture
) -> None:
    reglages = preparer(tmp_path, hermes)
    previsions = tmp_path / "previsions.jsonl"
    previsions.write_text(
        json.dumps({"profil": "juriste", "probabilite": 0.8, "arrivee": True}) + "\n",
        encoding="utf-8",
    )
    retours = tmp_path / "retours.jsonl"
    retours.write_text(
        json.dumps({"type": "fiche", "issue": "approuve",
                    "demande": "2026-11-20T08:00:00+00:00",
                    "reponse": "2026-11-20T10:00:00+00:00", "allers_retours": 1}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    argv = [*FENETRE, "--previsions", str(previsions), "--retours", str(retours),
            "--maintenant", "2026-11-21T00:00:00+00:00", "--json"]  # fmt: skip
    assert lancer(argv, reglages) == 0
    doc = sortie_json(capsys)
    assert doc["brier"]["juriste"]["score"] == pytest.approx(0.04)
    assert doc["retours"]["fiche"]["nombre"] == 1
    assert doc["retours"]["fiche"]["delai_median_s"] == pytest.approx(7200)

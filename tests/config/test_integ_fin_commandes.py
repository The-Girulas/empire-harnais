"""Intégration de la vague 1 de la fin : les commandes neuves de `empire`.

Six modules entrent dans `MODULES` (`adverse`, `orion`, `carnet`, `evaluateur`, `routines`,
`tracabilite`) et trois branches dans `BRANCHES` (`crise`, `socle`, `enlisement`). Chaque essai
passe par `cli.main`, sur un empire.yaml sous `tmp_path` ; rien n'est lancé hors du processus.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from empire_harnais import cli

NEUFS = ("adverse", "orion", "carnet", "crise", "enlisement", "evaluateur",
         "routines", "socle", "tracabilite")  # fmt: skip


def _config(tmp_path: Path, **dessus) -> Path:
    chemins = {
        "empire": str(tmp_path / "Empire"),
        "flux": str(tmp_path / "Empire" / "Flux"),
        "personnel": str(tmp_path / "Prive"),
        "banc_cache": str(tmp_path / "Banc-secret"),
        "hermes": str(tmp_path / "hermes"),
    }
    (tmp_path / "hermes").mkdir(exist_ok=True)
    (tmp_path / "Empire").mkdir(exist_ok=True)  # le flux exige son dossier parent
    donnees = {"chemins": chemins, **dessus}
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return fichier


def _flux(tmp_path: Path) -> list[dict]:
    dossier = tmp_path / "Empire" / "Flux"
    return [
        json.loads(x)
        for f in sorted(dossier.glob("*.jsonl"))
        for x in f.read_text(encoding="utf-8").splitlines()
    ]


def test_integ_fin_les_neuf_noms_sont_dans_modules_et_rendent_0_a_help(capsys):
    assert set(NEUFS) <= set(cli.MODULES)
    # L'intégration de la vague 2 ajoute la branche `arrets` (V2-6).
    assert set(cli.BRANCHES) == {"marechale", "crise", "socle", "enlisement", "arrets"}
    for nom in NEUFS:
        with pytest.raises(SystemExit) as fin:
            cli.main([nom, "--help"])
        assert fin.value.code == 0, nom
        assert capsys.readouterr().out.strip(), nom


def test_integ_fin_crise_passe_ses_arguments_et_lit_config(tmp_path, capsys):
    fichier = _config(tmp_path)
    assert cli.main(["crise", "--config", str(fichier), "etat"]) == 0
    assert "mode" in capsys.readouterr().out
    assert cli.main(["crise", "--config", str(fichier), "inconnue"]) == 2
    assert cli.main(["crise", "--config", str(tmp_path / "absent.yaml"), "etat"]) == 2


def test_integ_fin_socle_rapport_vert_puis_etat(tmp_path, capsys):
    fichier = _config(tmp_path, long_cours={"socle_rapports": str(tmp_path / "Socle")})
    controles = tmp_path / "controles.json"
    controles.write_text(
        json.dumps([{"nom": "suite", "statut": "vert"}]), encoding="utf-8"
    )
    acquis = tmp_path / "acquis.json"
    acquis.write_text(json.dumps([{"nom": "R1", "reverifie": True}]), encoding="utf-8")
    argv = ["socle", "rapport", "--jalon", "J4", "--controles", str(controles),
            "--acquis", str(acquis), "--config", str(fichier)]  # fmt: skip
    assert cli.main(argv) == 0
    assert "socle J4 : vert" in capsys.readouterr().out
    assert len(list((tmp_path / "Socle").glob("socle-J4-*.json"))) == 1
    (ligne,) = [x for x in _flux(tmp_path) if x["type"] == "socle_rapport"]
    assert (ligne["statut"], ligne["source"]) == ("vert", "longcours")
    assert cli.main(["socle", "etat", "--config", str(fichier)]) == 0


def test_integ_fin_socle_rouge_rend_1_et_l_absence_rend_1(tmp_path, capsys):
    fichier = _config(tmp_path, long_cours={"socle_rapports": str(tmp_path / "Socle")})
    assert cli.main(["socle", "etat", "--config", str(fichier)]) == 1
    assert "socle vert absent" in capsys.readouterr().out
    controles = tmp_path / "controles.json"
    controles.write_text(
        json.dumps([{"nom": "suite", "statut": "rouge"}]), encoding="utf-8"
    )
    vide = tmp_path / "vide.json"
    vide.write_text("[]", encoding="utf-8")
    argv = ["socle", "rapport", "--jalon", "J4", "--controles", str(controles),
            "--acquis", str(vide), "--config", str(fichier)]  # fmt: skip
    assert cli.main(argv) == 1
    assert "rouges : suite" in capsys.readouterr().out


def test_integ_fin_socle_un_fichier_illisible_rend_2(tmp_path, capsys):
    fichier = _config(tmp_path)
    argv = ["socle", "rapport", "--jalon", "J4", "--controles", str(tmp_path / "absent"),
            "--acquis", str(tmp_path / "absent"), "--config", str(fichier)]  # fmt: skip
    assert cli.main(argv) == 2
    assert "--controles illisible" in capsys.readouterr().err


def test_integ_fin_routines_effet_noter(tmp_path, capsys):
    fichier = _config(tmp_path)
    argv = ["routines", "effet", "noter", "verdict", "accepte", "--carte", "t_1"]
    assert cli.main([*argv, "--config", str(fichier)]) == 0
    (ligne,) = _flux(tmp_path)
    assert (ligne["type"], ligne["statut"], ligne["source"], ligne["carte"]) == (
        "verdict", "accepte", "recette", "t_1"
    )  # fmt: skip
    refus = [
        "routines",
        "effet",
        "noter",
        "verdict",
        "trouve",
        "--config",
        str(fichier),
    ]
    assert cli.main(refus) == 2
    assert len(_flux(tmp_path)) == 1


def test_integ_fin_routines_effet_prevoir_sans_campagne(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "etat"))
    fichier = _config(tmp_path)
    assert (
        cli.main(["routines", "effet", "prevoir", "--json", "--config", str(fichier)])
        == 0
    )
    assert json.loads(capsys.readouterr().out) == []


def test_integ_fin_enlisement_garde_fous(tmp_path, capsys):
    hermes = {"tool_loop_guardrails": {"hard_stop_enabled": True},
              "agent": {"stall_guards": True}}  # fmt: skip
    fichier = _config(tmp_path, hermes=hermes, generaux={"general_a": {}})
    assert cli.main(["enlisement", "garde-fous", "--config", str(fichier)]) == 1
    sortie = capsys.readouterr().out
    assert "general_a : 1 écart(s)" in sortie and "config.yaml absent" in sortie
    sans = _config(tmp_path, hermes=hermes)
    assert cli.main(["enlisement", "garde-fous", "--json", "--config", str(sans)]) == 0
    assert json.loads(capsys.readouterr().out) == {}
    assert (
        cli.main(["enlisement", "garde-fous", "--config", str(_config(tmp_path))]) == 2
    )

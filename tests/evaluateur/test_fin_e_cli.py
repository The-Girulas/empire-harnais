"""Paquet E de la fin : les sous-commandes de l'évaluateur (R45, R46).

Critères : [source privée] du dépôt de la campagne, E-1 (pour `cli`) et E-20.
L'analyseur se bâtit ici par `register`, sans passer par `empire_harnais.cli` (l'intégration y
ajoute le module). Les réglages viennent d'un `empire.yaml` minimal sous `tmp_path`, lu par
`--config` : les chemins seulement, et le fichier de l'index. Le module s'importe dans chaque
test : son absence rend chaque test rouge.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
EVALUATEUR = RACINE / "src" / "empire_harnais" / "evaluateur"
PARIS = timezone(timedelta(hours=1))
INTERDITS = (
    "subprocess",
    "socket",
    "urllib",
    "http",
    "requests",
    "httpx",
    "hermes_cli",
)

INDEX = {
    "releve": "2026-11-18",
    "modeles": {
        "a/fort": {"signaux": {"artificial_analysis_intelligence_index": 80},
                   "prix": {"entree": 3, "sortie": 15}, "contexte": 200000, "origine": "us"},
        "b/moyen": {"signaux": {"artificial_analysis_intelligence_index": 60},
                    "prix": {"entree": 1, "sortie": 2}, "contexte": 200000, "origine": "cn"},
        "e/econome": {"signaux": {"artificial_analysis_intelligence_index": 79},
                      "prix": {"entree": 0.2, "sortie": 0.4}, "contexte": 200000,
                      "origine": "cn"},
    },
}  # fmt: skip


def cl():
    return importlib.import_module("empire_harnais.evaluateur.cli")


def analyseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="empire")
    cl().register(p.add_subparsers(dest="module"))
    return p


def lancer(*argv: str) -> int:
    args = analyseur().parse_args(list(argv))
    return args.func(args)


def instance(tmp_path: Path) -> Path:
    index = tmp_path / "index.json"
    index.write_text(json.dumps(INDEX), encoding="utf-8")
    hermes = tmp_path / "hermes"
    (hermes / "profiles" / "juriste").mkdir(parents=True)
    (hermes / "config.yaml").write_text("model: racine\n", encoding="utf-8")
    (hermes / "profiles" / "juriste" / "config.yaml").write_text(
        "model: j\n", encoding="utf-8"
    )
    flux = tmp_path / "flux"
    flux.mkdir()
    lignes = [
        {"ts": "2026-11-11T12:00:00.000+01:00", "type": "appel_modele", "source": "post_api_request",
         "profil": "juriste", "carte": "t_1", "modele": "b/moyen", "tokens_entree": 1000,
         "tokens_sortie": 100, "cout_usd": 0.0012},
        {"ts": "2026-11-12T12:00:00.000+01:00", "type": "appel_modele", "source": "post_api_request",
         "profil": "chasseur", "modele": "a/fort", "tokens_entree": 500, "tokens_sortie": 50,
         "cout_usd": 0.0023},
    ]  # fmt: skip
    (flux / "2026-11-11.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in lignes), encoding="utf-8"
    )
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(
        "chemins:\n"
        f"  empire: {tmp_path / 'empire'}\n"
        f"  personnel: {tmp_path / 'personnel'}\n"
        f"  hermes: {hermes}\n"
        f"  flux: {flux}\n"
        "modeles:\n"
        "  selection:\n"
        "    index:\n"
        f"      fichier: {index}\n",
        encoding="utf-8",
    )
    return fichier


def lignes_du_flux(tmp_path: Path) -> list[dict]:
    return [
        json.loads(x)
        for f in sorted((tmp_path / "flux").glob("*.jsonl"))
        for x in f.read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


DEBUT, FIN = "2026-11-10T12:00:00+01:00", "2026-11-17T12:00:00+01:00"


def rapport_usage(tmp_path: Path, config: Path, capsys) -> Path:
    assert lancer("evaluateur", "usage", "--debut", DEBUT, "--fin", FIN,
                  "--config", str(config), "--json") == 0  # fmt: skip
    rapport = json.loads(capsys.readouterr().out)
    fichier = tmp_path / "usage.json"
    fichier.write_text(json.dumps(rapport), encoding="utf-8")
    return fichier


# ------------------------------------------------------------------ E-1


def test_e1_cli_expose_register_et_n_importe_rien_qui_lance():
    assert callable(cl().register)
    arbre = ast.parse(Path(cl().__file__).read_text(encoding="utf-8"))
    noms = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            noms.update(a.name.split(".")[0] for a in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            noms.add(noeud.module.split(".")[0])
    assert not noms & set(INTERDITS)


# ------------------------------------------------------------------ E-20 usage


def test_e20_usage_rend_le_rapport_en_json(tmp_path, capsys):
    config = instance(tmp_path)
    code = lancer("evaluateur", "usage", "--debut", DEBUT, "--fin", FIN,
                  "--config", str(config), "--json")  # fmt: skip
    assert code == 0
    rapport = json.loads(capsys.readouterr().out)
    assert rapport["usage"]["total"]["appels"] == 2
    assert rapport["usage"]["total"]["cout_usd"] == 0.0035
    assert rapport["semaine_complete"] is True
    assert rapport["recoupement"]["concorde"] is None
    assert not (tmp_path / "empire" / "Evaluateur").exists()


def test_e20_usage_ecrire_pose_le_rapport_et_l_evenement(tmp_path, capsys):
    config = instance(tmp_path)
    code = lancer("evaluateur", "usage", "--debut", DEBUT, "--fin", FIN,
                  "--config", str(config), "--ecrire")  # fmt: skip
    assert code == 0
    ecrits = list((tmp_path / "empire" / "Evaluateur").glob("usage-*.json"))
    assert len(ecrits) == 1
    evenements = [
        x for x in lignes_du_flux(tmp_path) if x.get("type") == "usage_rapport"
    ]
    assert len(evenements) == 1
    assert evenements[0]["source"] == "evaluateur"
    assert evenements[0]["statut"] == "non_recoupe"


def test_e20_usage_une_date_sans_fuseau_rend_2(tmp_path, capsys):
    config = instance(tmp_path)
    code = lancer("evaluateur", "usage", "--debut", "2026-11-10T12:00:00", "--fin", FIN,
                  "--config", str(config))  # fmt: skip
    assert code == 2


# ------------------------------------------------------------------ E-20 sorties


def test_e20_sorties_une_ligne_par_modele(tmp_path, capsys):
    instance(tmp_path)
    avant = tmp_path / "avant.json"
    avant.write_text(
        json.dumps({"releve": "x", "modeles": {"a/fort": INDEX["modeles"]["a/fort"]}}),
        encoding="utf-8",
    )
    code = lancer("evaluateur", "sorties", "--avant", str(avant),
                  "--apres", str(tmp_path / "index.json"),
                  "--config", str(tmp_path / "empire.yaml"))  # fmt: skip
    assert code == 0
    sortie = capsys.readouterr().out.splitlines()
    assert [x.strip() for x in sortie if x.strip()] == ["b/moyen", "e/econome"]


# ------------------------------------------------------------------ E-20 evaluer


def test_e20_evaluer_rend_le_rapport_et_0(tmp_path, capsys):
    config = instance(tmp_path)
    usage = rapport_usage(tmp_path, config, capsys)
    code = lancer("evaluateur", "evaluer", "--sortie", "e/econome", "--usage", str(usage),
                  "--config", str(config), "--json")  # fmt: skip
    assert code == 0
    rapport = json.loads(capsys.readouterr().out)
    assert rapport["sortie"] == "e/econome"
    assert rapport["recommandation_seulement"] is True
    assert rapport["configs"]["inchangees"] is True
    assert len(rapport["configs"]["avant"]) == 2
    assert rapport["rejeu"]["lance"] is False


def test_e20_evaluer_index_et_banc_donnes(tmp_path, capsys):
    config = instance(tmp_path)
    usage = rapport_usage(tmp_path, config, capsys)
    autre = tmp_path / "autre-index.json"
    autre.write_text(json.dumps(INDEX), encoding="utf-8")
    assert lancer("evaluateur", "evaluer", "--sortie", "e/econome", "--usage", str(usage),
                  "--index", str(autre), "--config", str(config), "--json") == 0  # fmt: skip
    sans_banc = json.loads(capsys.readouterr().out)
    assert "e/econome" in [r["recommande"] for r in sans_banc["recommandations"].values()]
    banc = tmp_path / "banc.json"
    banc.write_text(
        json.dumps({"e/econome": 0.1, "b/moyen": 0.9, "a/fort": 0.8}), encoding="utf-8"
    )
    code = lancer("evaluateur", "evaluer", "--sortie", "e/econome", "--usage", str(usage),
                  "--index", str(autre), "--banc", str(banc),
                  "--config", str(config), "--json")  # fmt: skip
    assert code == 0
    rapport = json.loads(capsys.readouterr().out)
    for reco in rapport["recommandations"].values():
        assert reco["recommande"] != "e/econome"


def test_e20_evaluer_ecrire_pose_le_rapport_le_plan_et_l_evenement(tmp_path, capsys):
    config = instance(tmp_path)
    usage = rapport_usage(tmp_path, config, capsys)
    code = lancer("evaluateur", "evaluer", "--sortie", "e/econome", "--usage", str(usage),
                  "--config", str(config), "--ecrire")  # fmt: skip
    assert code == 0
    dossier = tmp_path / "empire" / "Evaluateur"
    assert len(list(dossier.glob("evaluation-e_econome-*.json"))) == 1
    assert len(list(dossier.glob("rejeu-e_econome-*.json"))) == 1
    evenements = [
        x for x in lignes_du_flux(tmp_path) if x.get("type") == "evaluation_modele"
    ]
    assert len(evenements) == 1
    assert evenements[0]["modele"] == "e/econome"
    assert evenements[0]["statut"] in ("retenu", "ecarte")


@pytest.mark.parametrize("cas", ["modele-absent", "usage-absent", "index-illisible"])
def test_e20_evaluer_une_erreur_rend_2(tmp_path, capsys, cas):
    config = instance(tmp_path)
    usage = rapport_usage(tmp_path, config, capsys)
    argv = ["evaluateur", "evaluer", "--sortie", "e/econome", "--usage", str(usage),
            "--config", str(config)]  # fmt: skip
    if cas == "modele-absent":
        argv[3] = "z/inconnu"
    elif cas == "usage-absent":
        argv[5] = str(tmp_path / "rien.json")
    else:
        casse = tmp_path / "casse.json"
        casse.write_text("{pas du json", encoding="utf-8")
        argv += ["--index", str(casse)]
    assert lancer(*argv) == 2
    assert capsys.readouterr().err.strip()

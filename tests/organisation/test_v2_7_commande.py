"""Paquet V2-7, V27-14, V27-16 et V27-13 (les littéraux de l'organisation) : la commande
`python -m empire_harnais.organisation`, ses codes et ses essais sur une copie d'empire.yaml
chargée par `config.charger` ; aucun `defauts.yaml` avant l'intégration ; aucun nom d'instance.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]).
"""

from __future__ import annotations

import argparse
import ast
import importlib
import itertools
import json
import re
from pathlib import Path

import pytest
import yaml

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
MODULE = RACINE / "src" / "empire_harnais" / "organisation"
SCHEMA = RACINE / "src" / "empire_harnais" / "schema" / "empire.schema.json"
SIX = ("poste", "chasseur", "juriste", "forge", "tresorier", "eclaireur")


@pytest.fixture(autouse=True)
def _isole(monkeypatch, tmp_path):
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def _poser(donnees: dict, cle: str, valeur) -> None:
    *parents, feuille = cle.split(".")
    noeud = donnees
    for part in parents:
        noeud = noeud.setdefault(part, {})
    noeud[feuille] = valeur


@pytest.fixture
def copie(tmp_path):
    """Une copie d'empire.yaml du harnais où seules les clés nommées changent."""
    compteur = itertools.count(1)

    def _copie(**cles) -> Path:
        donnees = yaml.safe_load(EMPIRE.read_text(encoding="utf-8"))
        for cle, valeur in cles.items():
            _poser(donnees, cle.replace("__", "."), valeur)
        chemin = tmp_path / "copies" / f"empire-{next(compteur)}.yaml"
        chemin.parent.mkdir(exist_ok=True)
        chemin.write_text(
            yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return chemin

    return _copie


@pytest.fixture
def jouer(capsys):
    """`main(argv)` de la commande ; rend (code, sortie, erreur)."""

    def _jouer(*argv) -> tuple[object, str, str]:
        main = importlib.import_module("empire_harnais.organisation.cli").main
        capsys.readouterr()
        try:
            code = main([str(a) for a in argv])
        except SystemExit as e:
            code = e.code
        sortie = capsys.readouterr()
        return code, sortie.out, sortie.err

    return _jouer


def six():
    return {g: {} for g in SIX}


def _orchestrateur(chemin: Path) -> str:
    from empire_harnais import config

    return str(config.valeur(config.charger(chemin), "profils.orchestrateur"))


# ---------------------------------------------------------------- V27-14 : la commande


def test_v27_14_essai_recruter_par_la_commande_sept_et_huit(copie, jouer):
    """R39, `organisation.envergure_max`, joué par `main` sur une copie chargée par
    `config.charger` : six généraux et le Contrôleur ; le huitième refusé sous 7, accepté sous 8."""
    from empire_harnais import config

    sept = copie(generaux=six(), organisation__envergure_max=7)
    huit = copie(generaux=six(), organisation__envergure_max=8)
    assert config.valeur(config.charger(sept), "organisation.envergure_max") == 7
    code, _, err = jouer("recruter", "--config", sept, "--profil", "veilleur")
    assert code == 1
    assert "veilleur" in err and "8" in err and "7" in err and "envergure" in err
    code, _, err = jouer("recruter", "--config", huit, "--profil", "veilleur")
    assert code == 0, err


def test_v27_14_recruter_sous_un_chef_intermediaire(copie, jouer):
    sept = copie(generaux=six(), organisation__envergure_max=7)
    code, _, err = jouer(
        "recruter", "--config", sept, "--profil", "veilleur", "--chef", "forge"
    )
    assert code == 0, err


def test_v27_14_envergure_par_la_commande(copie, jouer):
    sept = copie(generaux=six(), organisation__envergure_max=7)
    orch = _orchestrateur(sept)
    code, out, err = jouer("envergure", "--config", sept)
    assert code == 0, err
    assert f"{orch} : 7 / 7" in out.splitlines()
    six_max = copie(generaux=six(), organisation__envergure_max=6)
    code, _, err = jouer("envergure", "--config", six_max)
    assert code == 1
    assert any(x.startswith("envergure : ") for x in err.splitlines())


def test_v27_14_regle_par_la_commande(copie, jouer, tmp_path):
    flux = tmp_path / "flux"
    flux.mkdir()
    chemin = copie(chemins__flux=str(flux))
    orch = _orchestrateur(chemin)
    lignes = [
        {"type": "coordination", "source": "marechale", "profil": orch,
         "carte": c, "etape": "impots", "statut": "main"}
        for c in ("t1", "t2")
    ]  # fmt: skip
    (flux / "2026-11-18.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in lignes), encoding="utf-8"
    )
    code, out, err = jouer("regle", "--config", chemin)
    assert code == 0, err
    props = json.loads(out)
    assert [p["domaine"] for p in props] == ["impots"]
    assert props[0]["sorte"] == "playbook"
    assert "--idempotency-key" in props[0]["commande"]
    assert orch in props[0]["commande"]


def test_v27_14_skills_par_la_commande(copie, jouer):
    code, _, err = jouer("skills", "--config", copie())
    assert code == 1
    assert "hermes.skills.create_dir" in err


def _ledger(chemin: Path) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        json.dumps({"id": "a1", "ts": "2026-11-17T10:00:00+00:00", "actor": "curator",
                    "action": "archive", "skill": "s", "evidence": {}}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    return chemin


def test_v27_14_ledger_par_la_commande(copie, jouer, tmp_path):
    chemin = copie()
    ledger = _ledger(tmp_path / "copies" / "ledger.jsonl")
    code, out, err = jouer(
        "ledger", "--config", chemin, "--ledger", ledger,
        "--maintenant", "2026-11-18T12:00:00Z",
    )  # fmt: skip
    assert code == 0, err
    res = json.loads(out)
    assert res["entrees"] == 1
    assert [e["id"] for e in res["a_relire"]] == ["a1"]


def test_v27_14_ledger_en_place_sous_hermes_refuse(copie, jouer, tmp_path):
    from empire_harnais import config

    chemin = copie()
    hermes = Path(
        str(config.valeur(config.charger(chemin), "chemins.hermes"))
    ).expanduser()
    ledger = _ledger(hermes / "skills" / ".curator_ledger.jsonl")
    code, _, err = jouer("ledger", "--config", chemin, "--ledger", ledger)
    assert code == 1
    assert "chemins.hermes" in err


def test_v27_14_taille_par_la_commande(copie, jouer, tmp_path):
    long = tmp_path / "long.py"
    long.write_text("".join(f"x_{i} = {i}\n" for i in range(450)), encoding="utf-8")
    court = tmp_path / "court.py"
    court.write_text("x = 1\n", encoding="utf-8")
    code, _, err = jouer(
        "taille", "--config", copie(), "--racine", long, "--racine", court
    )
    assert code == 1
    assert err.splitlines() == ["taille : long.py : 450 lignes, moins de 400 exigées"]
    code, _, err = jouer("taille", "--config", copie(), "--racine", court)
    assert code == 0, err


@pytest.mark.parametrize(
    "argv",
    [
        ("envergure", "--config", "/nulle/part/empire.yaml"),
        ("recruter", "--config", "EMPIRE"),
        ("taille", "--config", "EMPIRE"),
        (),
        ("inconnue",),
    ],
    ids=["config-absente", "sans-profil", "sans-racine", "sans-commande", "inconnue"],
)
def test_v27_14_erreurs_d_usage(jouer, argv):
    argv = tuple(str(EMPIRE) if a == "EMPIRE" else a for a in argv)
    code, _, _ = jouer(*argv)
    assert code == 2


def test_v27_14_register_pose_la_sous_commande():
    cli = importlib.import_module("empire_harnais.organisation.cli")
    parseur = argparse.ArgumentParser(prog="empire")
    sous = parseur.add_subparsers(dest="commande")
    cli.register(sous)
    assert "organisation" in sous.choices


def test_v27_14_python_m():
    assert (MODULE / "__main__.py").is_file()


# ---------------------------------------------------------------- V27-16 : les fichiers


def test_v27_16_aucun_defauts_yaml_avant_l_integration():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    org = schema["properties"]["organisation"].get("properties", {})
    if "taille" in org:
        pytest.skip(
            "le schéma partagé porte organisation.taille : l'intégration est faite"
        )
    assert MODULE.is_dir(), f"absent : {MODULE}"
    assert not (MODULE / "defauts.yaml").exists()


# ---------------------------------------------------------------- V27-13 : les littéraux


def _code(dossier: Path) -> list[Path]:
    assert dossier.is_dir(), f"absent : {dossier}"
    fichiers = [p for p in dossier.rglob("*.py") if "__pycache__" not in p.parts]
    assert fichiers
    return fichiers


def _litteraux_hors_docstring(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(arbre):
        if isinstance(
            n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            if (
                n.body
                and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)
                and isinstance(n.body[0].value.value, str)
            ):
                docs.add(id(n.body[0].value))
    return {
        n.value
        for n in ast.walk(arbre)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docs
    }


def test_v27_13_n01_aucun_profil_ecrit_en_dur_dans_l_organisation():
    for f in _code(MODULE):
        for lit in _litteraux_hors_docstring(f):
            assert lit != "default", f"{f.name} : littéral « default »"
            assert "amadeus" not in lit.lower(), f"{f.name} : {lit!r}"


def test_v27_13_aucun_nom_d_instance_dans_l_organisation():
    for f in _code(MODULE):
        texte = f.read_text(encoding="utf-8")
        for motif in (r"(?i)dupont", r"(?i)amadeus", r"(?i)monarque", r"/Users/"):
            assert not re.search(motif, texte), f"{f.name} : {motif}"


@pytest.mark.parametrize(
    "cle",
    [
        "organisation.envergure_max",
        "organisation.marechale_seuil",
        "organisation.taille.fichier_lignes",
        "organisation.taille.fonction_lignes",
        "organisation.ledger_fenetre",
        "hermes.skills.external_dirs",
        "hermes.skills.create_dir",
        "profils.orchestrateur",
        "profils.controleur",
    ],
)
def test_v27_14_chaque_cle_lue_par_son_nom_pointe_en_litteral(cle):
    """R39, règle 5 : chaque clé lue par l'organisation s'écrit en littéral, nom pointé entier,
    hors docstring ([source privée])."""
    litteraux = set().union(*(_litteraux_hors_docstring(f) for f in _code(MODULE)))
    assert cle in litteraux

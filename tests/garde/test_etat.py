"""`empire garde etat` (W4, R13) : l'état des profils en service, avant et après un geste.

Les empreintes SHA-256 de `config.yaml`, `SOUL.md`, `plugins` et `skills` de chaque profil en
service (default : la racine), sans aucune valeur. Les secrets ne sont jamais ouverts : un
fichier secret illisible (mode 000) ne fait pas échouer le relevé. Installation factice sur
disque (conftest), aucun simulacre.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais.garde import cli
from empire_harnais.garde.etat import comparer, relever

# Le faux secret se construit à l'exécution : écrit en clair, gitleaks le prendrait pour une clé.
SECRET = "-".join(["sk", "valeur", "tres", "secrete", "0123456789"])


@pytest.fixture
def installation(hermes: Path) -> Path:
    """Plugins et skills à la racine (default) et chez juriste ; un secret dans une config."""
    (hermes / "plugins/freelance").mkdir(parents=True)
    (hermes / "plugins/freelance/__init__.py").write_text("def register(ctx): pass\n")
    (hermes / "plugins/deep").mkdir(parents=True)
    (hermes / "plugins/deep/plugin.yaml").write_text("name: deep\n")
    (hermes / "skills/juridique/lecture").mkdir(parents=True)
    (hermes / "skills/juridique/lecture/SKILL.md").write_text("# lecture\n")
    (hermes / "skills/.usage.json").write_text('{"lecture": 1}\n')
    juriste = hermes / "profiles/juriste"
    (juriste / "config.yaml").write_text(f"model:\n  api_key: {SECRET}\n")
    (juriste / "SOUL.md").write_text("Je suis le juriste.\n")
    (juriste / "plugins").mkdir()
    os.symlink("../../../plugins/deep", juriste / "plugins/deep")
    (juriste / "skills/veille").mkdir(parents=True)
    (juriste / "skills/veille/SKILL.md").write_text("# veille\n")
    (juriste / "skills/veille/__pycache__").mkdir()
    (juriste / "skills/veille/__pycache__/x.pyc").write_bytes(b"\0")
    return hermes


def _secrets_illisibles(hermes: Path) -> list[Path]:
    """Un `.env` et un dossier `secrets/` en mode 000 : les ouvrir lèverait PermissionError."""
    env = hermes / "plugins/freelance/.env"
    env.write_text(f"CLE={SECRET}\n")
    dossier = hermes / "profiles/juriste/skills/veille/secrets"
    dossier.mkdir()
    (dossier / "jeton.txt").write_text(SECRET)
    (dossier / "jeton.txt").chmod(0)
    env.chmod(0)
    return [env, dossier / "jeton.txt"]


def test_le_releve_couvre_les_profils_en_service_et_leurs_elements(
    installation, reglages
):
    r = relever(reglages)
    assert sorted(r["profils"]) == ["chasseur", "default", "juriste", "poste"]
    assert r["profils"]["default"]["dossier"] == str(installation)
    juriste = r["profils"]["juriste"]["elements"]
    assert sorted(juriste) == ["SOUL.md", "config.yaml", "plugins", "skills"]
    assert juriste["config.yaml"]["type"] == "fichier"
    assert len(juriste["config.yaml"]["sha256"]) == 64
    assert juriste["skills"]["type"] == "dossier"
    assert juriste["skills"]["parties"].keys() == {"veille"}
    assert r["profils"]["poste"]["elements"]["SOUL.md"] == {"type": "absent"}


def test_aucune_valeur_et_aucun_secret_ouvert(installation, reglages):
    illisibles = _secrets_illisibles(installation)
    try:
        r = relever(reglages, detail=True)
    finally:
        for f in illisibles:
            f.chmod(0o600)
    brut = json.dumps(r, ensure_ascii=False)
    assert SECRET not in brut
    assert "api_key" not in brut
    assert r["profils"]["default"]["elements"]["plugins"]["secrets"] == 1
    assert r["profils"]["juriste"]["elements"]["skills"]["secrets"] == 1


def test_deux_releves_sans_geste_sont_identiques(installation, reglages):
    assert comparer(relever(reglages), relever(reglages)) == []


def test_un_changement_est_nomme(installation, reglages):
    avant = relever(reglages)
    (installation / "profiles/juriste/SOUL.md").write_text("Je suis autre.\n")
    (installation / "plugins/freelance/__init__.py").write_text("# modifié\n")
    (installation / "profiles/chasseur/skills/neuve").mkdir(parents=True)
    (installation / "profiles/chasseur/skills/neuve/SKILL.md").write_text("# neuve\n")
    ecarts = comparer(avant, relever(reglages))
    assert "juriste : SOUL.md a changé" in ecarts
    assert "default : plugins a changé (freelance modifiée)" in ecarts
    assert any(e.startswith("chasseur : skills") for e in ecarts)
    assert len(ecarts) == 3, ecarts


def test_ce_que_hermes_reecrit_seul_ne_compte_pas(installation, reglages):
    avant = relever(reglages)
    (installation / "skills/.usage.json").write_text('{"lecture": 2}\n')
    (installation / "profiles/juriste/skills/veille/__pycache__/x.pyc").write_bytes(
        b"\1"
    )
    (installation / "skills/.skills.lock").write_text("")
    assert comparer(avant, relever(reglages)) == []


def test_un_lien_n_est_pas_suivi(installation, reglages):
    """`juriste/plugins/deep` pointe vers le plugin de default : son changement est celui de
    default, pas de juriste (le lien est relevé par sa cible, comme dans la relève)."""
    avant = relever(reglages)
    (installation / "plugins/deep/plugin.yaml").write_text("name: deep\nversion: 2\n")
    assert comparer(avant, relever(reglages)) == [
        "default : plugins a changé (deep modifiée)"
    ]


def test_les_exclus_sont_un_reglage(installation, reglages):
    reglages["garde"]["etat"] = {"exclus": []}
    avant = relever(reglages)
    (installation / "skills/.usage.json").write_text('{"lecture": 3}\n')
    assert comparer(avant, relever(reglages)) == [
        "default : skills a changé (.usage.json modifiée)"
    ]


def test_le_detail_nomme_les_fichiers(installation, reglages):
    avant = relever(reglages, detail=True)
    (installation / "profiles/juriste/skills/veille/SKILL.md").write_text("# autre\n")
    assert comparer(avant, relever(reglages, detail=True)) == [
        "juriste : skills a changé (veille modifiée)",
        "juriste : skills/veille/SKILL.md modifié",
    ]


# La ligne de commande.


def lancer(*argv: str) -> int:
    parser = argparse.ArgumentParser(prog="empire")
    cli.register(parser.add_subparsers(dest="commande", required=True))
    args = parser.parse_args(list(argv))
    return args.func(args)


@pytest.fixture
def fichier_config(installation, reglages: dict, tmp_path: Path) -> Path:
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(reglages), encoding="utf-8")
    return fichier


def test_la_commande_releve_puis_compare(
    fichier_config: Path, installation, tmp_path, capsys
):
    avant = tmp_path / "avant.json"
    assert (
        lancer("garde", "--config", str(fichier_config), "etat", "--sortie", str(avant))
        == 0
    )
    assert json.loads(avant.read_text())["profils"]["juriste"]["elements"]["SOUL.md"]
    capsys.readouterr()
    assert (
        lancer(
            "garde", "--config", str(fichier_config), "etat", "--comparer", str(avant)
        )
        == 0
    )
    assert "identique" in capsys.readouterr().out
    (installation / "SOUL.md").write_text("autre\n")
    assert (
        lancer(
            "garde", "--config", str(fichier_config), "etat", "--comparer", str(avant)
        )
        == 1
    )
    assert "default : SOUL.md a changé" in capsys.readouterr().out


def test_la_commande_n_ecrit_pas_dans_une_zone(
    fichier_config: Path, installation, capsys
):
    cible = installation / "profiles/juriste/etat.json"
    assert (
        lancer("garde", "--config", str(fichier_config), "etat", "--sortie", str(cible))
        == 1
    )
    assert not cible.exists()
    assert "profil en service" in capsys.readouterr().out


def test_sans_reglages_lisibles_la_commande_refuse(tmp_path: Path, capsys):
    absent = tmp_path / "absent.yaml"
    assert lancer("garde", "--config", str(absent), "etat") == 2
    assert "réglages" in capsys.readouterr().err

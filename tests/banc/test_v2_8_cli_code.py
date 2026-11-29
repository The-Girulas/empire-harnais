"""V2-8 : les commandes du banc de l'orchestrateur et de l'ablation (V28-16, part du banc) et le
code des modules neufs du paquet (V28-17).

Spécification : [source privée] du dépôt de la
campagne. Les réglages passent par un fichier `EMPIRE_CONFIG` sous `tmp_path`, aux seules clés
déjà au schéma ; les options de la commande portent le reste.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from empire_harnais.cli import main

from .test_v2_8_ablation import SOUL, rapport
from .test_v2_8_cas import INTERDITS, RACINE, TIRETS
from .test_v2_8_noter import tout_juste

MODULES_NEUFS = (
    "src/empire_harnais/banc/orchestrateur.py",
    "src/empire_harnais/banc/ablation.py",
    "src/empire_harnais/playbooks/roles.py",
    "src/empire_harnais/playbooks/index.py",
    "src/empire_harnais/playbooks/installer.py",
)


@pytest.fixture
def config_essai(tmp_path, monkeypatch) -> Path:
    fichier = tmp_path / "empire-essai.yaml"
    fichier.write_text(
        yaml.safe_dump(
            {
                "chemins": {"empire": str(tmp_path / "Carnet" / "Empire")},
                "boards": {"campagne": "essais"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    return fichier


def code(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as e:
        return int(e.code or 0)


# ---------------------------------------------------------------- V28-16 (le banc)


def test_v28_16_noter(tmp_path, config_essai, capsys):
    res = tmp_path / "res"
    tout_juste(res, essais=1)
    assert (
        code(
            [
                "banc",
                "orchestrateur",
                "noter",
                "--resultats",
                str(res),
                "--essais",
                "1",
                "--json",
            ]
        )
        == 0
    )
    sortie = json.loads(capsys.readouterr().out)
    assert sortie["taux_reussite"] == 1.0
    faux = tmp_path / "faux"
    tout_juste(faux, essais=1, **{"banc-orchestrateur-001:1": {"terrain": "complexe"}})
    assert (
        code(
            [
                "banc",
                "orchestrateur",
                "noter",
                "--resultats",
                str(faux),
                "--essais",
                "1",
            ]
        )
        == 1
    )


def test_v28_16_comparer(tmp_path, config_essai, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    tout_juste(a, essais=1)
    tout_juste(b, essais=1, **{"banc-orchestrateur-002:1": {"terrain": "clair"}})
    ja, jb = tmp_path / "a.json", tmp_path / "b.json"
    for res, cible in ((a, ja), (b, jb)):
        assert code(
            [
                "banc",
                "orchestrateur",
                "noter",
                "--resultats",
                str(res),
                "--essais",
                "1",
                "--json",
            ]
        ) in (0, 1)
        cible.write_text(capsys.readouterr().out, encoding="utf-8")
    assert (
        code(
            [
                "banc",
                "orchestrateur",
                "comparer",
                "--avant",
                str(ja),
                "--apres",
                str(jb),
            ]
        )
        == 1
    )
    assert (
        code(
            [
                "banc",
                "orchestrateur",
                "comparer",
                "--avant",
                str(jb),
                "--apres",
                str(ja),
            ]
        )
        == 0
    )


def test_v28_16_plan_refuse(tmp_path, config_essai):
    version = tmp_path / "v"
    version.mkdir()
    (version / "SOUL.md").write_text("# Fictif\n", encoding="utf-8")
    travail = tmp_path / "t"
    travail.mkdir()
    base = [
        "banc",
        "orchestrateur",
        "plan",
        "--version",
        str(version),
        "--travail",
        str(travail),
    ]
    assert code([*base, "--profil", "default"]) == 1
    assert code([*base, "--profil", "default-essai", "--essais", "1", "--json"]) == 0


def test_v28_16_figer(tmp_path, config_essai, capsys):
    demande = tmp_path / "demande.md"
    demande.write_text("Une demande fictive de devis.\n", encoding="utf-8")
    fiche = tmp_path / "classement.md"
    fiche.write_text(
        "---\nniveau: quete\nterrain: clair\nproprietaire: poste\nintensite_controle: 1\n"
        "urgence: false\nirreversibles: []\nplaybook: aucun\n---\n",
        encoding="utf-8",
    )
    dossier = tmp_path / "inst"
    argv = [
        "banc",
        "orchestrateur",
        "figer",
        "--demande",
        str(demande),
        "--fiche",
        str(fiche),
        "--source",
        "carte fictive",
        "--dossier",
        str(dossier),
    ]
    assert code(argv) == 0
    assert (dossier / "banc-orchestrateur-006.md").is_file()
    assert (
        code(
            [
                "banc",
                "orchestrateur",
                "figer",
                "--demande",
                str(demande),
                "--source",
                "s",
            ]
        )
        == 2
    ), "V28-16 : une option manquante est une erreur d'usage"


def test_v28_16_ablation_variantes(tmp_path, config_essai):
    soul = tmp_path / "SOUL.md"
    soul.write_text(SOUL, encoding="utf-8")
    sortie = tmp_path / "var"
    assert (
        code(
            [
                "banc",
                "ablation",
                "variantes",
                "--soul",
                str(soul),
                "--sortie",
                str(sortie),
            ]
        )
        == 0
    )
    assert (sortie / "index.json").is_file()
    assert len([p for p in sortie.iterdir() if p.is_dir()]) == 3


def test_v28_16_ablation_juger(tmp_path, config_essai, capsys):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(rapport(["a"], total=1, jetons=10)), encoding="utf-8")
    dossier = tmp_path / "rapports"
    dossier.mkdir()
    (dossier / "01-aaaaaaaaaaaa.json").write_text(
        json.dumps(rapport(["a"], total=1, jetons=5)), encoding="utf-8"
    )
    assert (
        code(
            [
                "banc",
                "ablation",
                "juger",
                "--base",
                str(base),
                "--variantes",
                str(dossier),
            ]
        )
        == 0
    )
    assert "01-aaaaaaaaaaaa" in capsys.readouterr().out


# ---------------------------------------------------------------- V28-17


@pytest.mark.parametrize("rel", MODULES_NEUFS)
def test_v28_17_le_code_des_modules_neufs(rel):
    chemin = RACINE / rel
    assert chemin.is_file(), f"V28-17 : {rel} absent"
    texte = chemin.read_text(encoding="utf-8")
    assert len(texte.splitlines()) <= 400, f"{rel} : plus de 400 lignes"
    assert not any(t in texte for t in TIRETS), (
        f"{rel} : tiret cadratin ou demi-cadratin"
    )
    assert not INTERDITS.search(texte), f"{rel} : nom d'instance"

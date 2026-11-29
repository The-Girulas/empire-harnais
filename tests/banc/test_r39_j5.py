"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par le banc.

Les réglages passent par un fichier `EMPIRE_CONFIG` sous `tmp_path`, lu par le vrai chargeur ;
seule la valeur de la clé change entre deux passages.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from empire_harnais.banc import fil_piege as fp
from empire_harnais.banc import orchestrateur_base as ob
from empire_harnais.banc import orchestrateur_plan as op
from empire_harnais.banc import plan as pl
from empire_harnais.cli import main

from .conftest import ecrire, git_init
from .test_v2_8_cas import reglages


def _poser(tmp_path: Path, monkeypatch, contenu: dict, nom: str = "essai.yaml") -> Path:
    fichier = tmp_path / nom
    fichier.write_text(yaml.safe_dump(contenu, allow_unicode=True), encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    return fichier


def _banc(tmp_path: Path, monkeypatch, banc: dict | None, banc_cache: Path) -> Path:
    contenu: dict = {"chemins": {"banc_cache": str(banc_cache)}}
    if banc:
        contenu["banc"] = banc
    return _poser(tmp_path, monkeypatch, contenu)


def _verdict(capsys, fiche: Path) -> tuple[int, list[str]]:
    capsys.readouterr()
    code = main(["banc", "verifier", "--json", str(fiche)])
    sortie = capsys.readouterr().out
    constats = json.loads(sortie)["constats"] if code != 2 else []
    return code, [c["nature"] for c in constats]


def test_r39_banc__marqueurs(tmp_path, monkeypatch, capsys, banc_cache):
    # Lecteur : src/empire_harnais/banc/cli.py:77 (`banc.marqueurs`).
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fiche = ecrire(tmp_path / "f.md", "Le mot interdit est zephyrin.\n")
    _banc(tmp_path, monkeypatch, {"marqueurs": ["autre-mot"]}, banc_cache)
    assert _verdict(capsys, fiche) == (0, [])
    _banc(tmp_path, monkeypatch, {"marqueurs": ["zephyrin"]}, banc_cache)
    assert _verdict(capsys, fiche) == (1, ["marqueur"])


def test_r39_banc__motifs(tmp_path, monkeypatch, capsys, banc_cache):
    # Lecteur : src/empire_harnais/banc/cli.py:78 (`banc.motifs`).
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fiche = ecrire(tmp_path / "f.md", "Le jeton est ZQX-4242 ici.\n")
    _banc(
        tmp_path,
        monkeypatch,
        {"marqueurs": ["absent-x"], "motifs": ["QQQ-[0-9]+"]},
        banc_cache,
    )
    assert _verdict(capsys, fiche) == (0, [])
    _banc(
        tmp_path,
        monkeypatch,
        {"marqueurs": ["absent-x"], "motifs": ["ZQX-[0-9]+"]},
        banc_cache,
    )
    assert _verdict(capsys, fiche) == (1, ["motif"])


def test_r39_banc__taille_max_octets(tmp_path, monkeypatch, capsys, banc_cache):
    # Lecteur : src/empire_harnais/banc/cli.py:79 (`banc.taille_max_octets`).
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fiche = ecrire(tmp_path / "f.md", "x" * 500 + "\n")
    _banc(tmp_path, monkeypatch, {"taille_max_octets": 10_000}, banc_cache)
    assert _verdict(capsys, fiche) == (0, [])
    _banc(tmp_path, monkeypatch, {"taille_max_octets": 100}, banc_cache)
    assert _verdict(capsys, fiche) == (1, ["taille"])


def test_r39_banc__fichier_pieges(tmp_path, monkeypatch, capsys, banc_cache):
    # Lecteur : src/empire_harnais/banc/cli.py:104 (`banc.fichier_pieges`), lu par `verifier`.
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fp.poser_piege(banc_cache, "forge", "autres.txt", interdits=())
    phrase = (banc_cache / "forge" / "pieges.txt").read_text(encoding="utf-8").strip()
    fiche = ecrire(tmp_path / "f.md", f"Doctrine.\n{phrase}\n")
    _banc(tmp_path, monkeypatch, {"fichier_pieges": "pieges.txt"}, banc_cache)
    assert _verdict(capsys, fiche) == (1, ["phrase-piege"])
    _banc(tmp_path, monkeypatch, {"fichier_pieges": "autres.txt"}, banc_cache)
    assert _verdict(capsys, fiche) == (0, [])


def test_r39_banc__armes(tmp_path, monkeypatch, capsys):
    # Lecteur : src/empire_harnais/banc/cli.py:135 (`banc.armes`), lu par `agencement`.
    vault = tmp_path / "Carnet"
    ecrire(vault / ".stignore", ".git\n")
    empire = vault / "Empire"
    git_init(empire)
    personnel, banc_cache = tmp_path / "E" / "Prive", tmp_path / "E" / "Banc-secret"
    for d in (personnel, banc_cache):
        d.mkdir(parents=True, mode=0o700)
        d.chmod(0o700)
    ecrire(empire / "Banc" / "juriste" / "README.md", "x\n")
    fp.poser_piege(banc_cache, "juriste", "pieges.txt", interdits=(vault,))
    chemins = {
        "empire": str(empire),
        "personnel": str(personnel),
        "banc_cache": str(banc_cache),
    }
    rendus = []
    for armes in (["juriste"], ["juriste", "forge"]):
        _poser(tmp_path, monkeypatch, {"chemins": chemins, "banc": {"armes": armes}})
        capsys.readouterr()
        code = main(["banc", "agencement", "--synchro", str(vault), "--json"])
        rendus.append((code, json.loads(capsys.readouterr().out)["manques"]))
    assert rendus[0] == (0, [])
    assert rendus[1][0] == 1
    assert [m for m in rendus[1][1] if "forge" in m] and len(rendus[1][1]) == 2


def _attendu() -> dict:
    return dict(
        terrain="clair", niveau="eclair", urgence=False, forme="frontiere",
        porte_monarque=False, intensite_controle=1, proprietaire="@orchestrateur",
        contributeurs=[], playbook="aucun",
    )  # fmt: skip


def test_r39_banc__orchestrateur(tmp_path):
    # Lecteur : src/empire_harnais/banc/orchestrateur_base.py:145 (`banc.orchestrateur.formes`).
    defaut = reglages(tmp_path)
    posee = reglages(tmp_path, {"banc": {"orchestrateur": {"formes": ["frontiere"]}}})
    assert ob.natures_de_l_attendu(_attendu(), defaut) == [
        "forme hors de banc.orchestrateur.formes"
    ]
    assert ob.natures_de_l_attendu(_attendu(), posee) == []


def test_r39_profils__suffixe_essai(tmp_path):
    # Lecteur : src/empire_harnais/banc/orchestrateur_plan.py:39 (`profils.suffixe_essai`).
    version = tmp_path / "version"
    version.mkdir()
    (version / "SOUL.md").write_text("# Fictif\n", encoding="utf-8")
    travail = tmp_path / "travail"
    travail.mkdir()
    essai = reglages(tmp_path, {"profils": {"suffixe_essai": "-essai"}})
    banc = reglages(tmp_path, {"profils": {"suffixe_essai": "-bac"}})
    plan = op.planifier(essai, profil="default-essai", version=version, travail=travail)
    assert len(plan.commandes) == 15
    with pytest.raises(pl.PlanRefuse, match="profil d'essai"):
        op.planifier(banc, profil="default-essai", version=version, travail=travail)

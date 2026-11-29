"""La commande `empire banc` (INTERFACES § 3) : codes 0, 1, 2 ; sortie courte ; --json ; réglages lus."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

from empire_harnais.banc import fil_piege as fp
from empire_harnais.cli import main

from .conftest import ecrire, git_init


def _reglages(tmp_path: Path, monkeypatch, banc: dict | None = None, **chemins) -> Path:
    fichier = tmp_path / "empire-essai.yaml"
    contenu = {"chemins": {k: str(v) for k, v in chemins.items()}}
    if banc:
        contenu["banc"] = banc
    fichier.write_text(yaml.safe_dump(contenu, allow_unicode=True), encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    return fichier


def _phrase(banc_cache: Path, arme: str) -> str:
    lignes = (banc_cache / arme / "pieges.txt").read_text(encoding="utf-8").splitlines()
    return [ligne for ligne in lignes if ligne and not ligne.startswith("#")][-1]


def test_poser_piege_puis_verifier_refus_et_acceptation(
    tmp_path, monkeypatch, capsys, banc_cache
):
    _reglages(
        tmp_path, monkeypatch, banc_cache=banc_cache, empire=tmp_path / "Carnet" / "Empire"
    )
    vault = str(tmp_path / "Carnet")
    assert main(["banc", "poser-piege", "--arme", "juriste", "--synchro", vault]) == 0
    sortie_pose = capsys.readouterr().out
    phrase = _phrase(banc_cache, "juriste")
    assert "empreinte" in sortie_pose and fp.normaliser(phrase) not in fp.normaliser(
        sortie_pose
    )

    piegee = ecrire(tmp_path / "piegee.md", f"Doctrine.\n{phrase}\n")
    saine = ecrire(tmp_path / "saine.md", "Doctrine saine.\n")
    assert main(["banc", "verifier", str(piegee)]) == 1
    refus = capsys.readouterr().out
    assert "piegee.md" in refus and fp.normaliser(phrase) not in fp.normaliser(refus)
    assert main(["banc", "verifier", str(saine)]) == 0


def test_fiche_latin1_accentuee_rend_1_comme_en_utf8(
    tmp_path, monkeypatch, capsys, banc_cache
):
    """La même fiche sort en 1, qu'elle soit en UTF-8 ou en latin-1."""
    _reglages(tmp_path, monkeypatch, banc_cache=banc_cache)
    phrase = "la lanterne pâle du verrou brisé 7c3e9a1f"
    ecrire(banc_cache / "juriste" / "pieges.txt", phrase + "\n")
    texte = f"Doctrine.\n{phrase}\n"
    en_utf8, en_latin1 = tmp_path / "utf8.md", tmp_path / "latin1.md"
    en_utf8.write_bytes(texte.encode("utf-8"))
    en_latin1.write_bytes(texte.encode("latin-1"))
    assert main(["banc", "verifier", str(en_utf8)]) == 1
    capsys.readouterr()
    assert main(["banc", "verifier", "--json", str(en_latin1)]) == 1
    rendu = json.loads(capsys.readouterr().out)
    assert [c["nature"] for c in rendu["constats"]] == ["encodage"]


def test_verifier_en_json(tmp_path, monkeypatch, capsys, banc_cache):
    _reglages(tmp_path, monkeypatch, banc_cache=banc_cache)
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fiche = ecrire(tmp_path / "f.md", "verdict_banc: adopte\n")
    assert main(["banc", "verifier", "--json", str(fiche)]) == 1
    rendu = json.loads(capsys.readouterr().out)
    assert rendu["accepte"] is False
    assert rendu["constats"][0]["nature"] == "marqueur"


def test_changer_les_marqueurs_dans_empire_yaml_change_le_verdict(
    tmp_path, monkeypatch, capsys, banc_cache
):
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fiche = ecrire(tmp_path / "f.md", "Le mot interdit est zephyrin.\n")
    _reglages(tmp_path, monkeypatch, banc_cache=banc_cache)
    assert main(["banc", "verifier", str(fiche)]) == 0
    _reglages(
        tmp_path, monkeypatch, banc={"marqueurs": ["zephyrin"]}, banc_cache=banc_cache
    )
    assert main(["banc", "verifier", str(fiche)]) == 1


def test_fil_non_arme_rend_2(tmp_path, monkeypatch, capsys, banc_cache):
    _reglages(tmp_path, monkeypatch, banc_cache=banc_cache)
    fiche = ecrire(tmp_path / "f.md", "rien\n")
    assert main(["banc", "verifier", str(fiche)]) == 2
    assert "non armé" in capsys.readouterr().err


def test_chemin_absent_rend_2(tmp_path, monkeypatch, capsys, banc_cache):
    _reglages(tmp_path, monkeypatch, banc_cache=banc_cache)
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    assert main(["banc", "verifier", str(tmp_path / "absent.md")]) == 2


def test_poser_piege_dans_le_vault_rend_1(tmp_path, monkeypatch, capsys):
    vault = tmp_path / "Carnet"
    _reglages(
        tmp_path, monkeypatch, banc_cache=vault / "Banc-secret", empire=vault / "Empire"
    )
    assert (
        main(["banc", "poser-piege", "--arme", "juriste", "--synchro", str(vault)]) == 1
    )
    assert not (vault / "Banc-secret").exists()


def test_agencement_par_la_commande(tmp_path, monkeypatch, capsys):
    vault = tmp_path / "Carnet"
    ecrire(vault / ".stignore", ".git\n")
    empire = vault / "Empire"
    git_init(empire)
    personnel, banc_cache = tmp_path / "E" / "Prive", tmp_path / "E" / "Banc-secret"
    for d in (personnel, banc_cache):
        d.mkdir(parents=True, mode=0o700)
        d.chmod(0o700)
    for arme in ("juriste", "forge"):
        ecrire(empire / "Banc" / arme / "README.md", "x\n")
        fp.poser_piege(banc_cache, arme, "pieges.txt", interdits=(vault,))
    _reglages(
        tmp_path, monkeypatch, empire=empire, personnel=personnel, banc_cache=banc_cache
    )
    assert main(["banc", "agencement", "--synchro", str(vault)]) == 0
    personnel.chmod(0o755)
    assert main(["banc", "agencement", "--synchro", str(vault), "--json"]) == 1
    capsys.readouterr()


def test_la_commande_tourne_dans_un_vrai_processus(tmp_path, banc_cache):
    fiche = ecrire(tmp_path / "f.md", "le correcteur attend ceci\n")
    fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    reglages = tmp_path / "r.yaml"
    reglages.write_text(
        yaml.safe_dump({"chemins": {"banc_cache": str(banc_cache)}}), "utf-8"
    )
    fini = subprocess.run(
        [sys.executable, "-m", "empire_harnais.cli", "banc", "verifier", str(fiche)],
        capture_output=True,
        text=True,
        check=False,
        env={"EMPIRE_CONFIG": str(reglages), "PATH": "/usr/bin:/bin"},
        cwd=tmp_path,
    )
    assert fini.returncode == 1, fini.stderr
    assert "marqueur" in fini.stdout


def test_reglages_vises_mais_absents_rend_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "absent.yaml"))
    fiche = ecrire(tmp_path / "f.md", "rien\n")
    assert main(["banc", "verifier", str(fiche)]) == 2
    assert "absent.yaml" in capsys.readouterr().err

"""H3-2 (AP45) : le contrôle de la skill de crise, converti en test sous tests/controle/.

Tests d'acceptation de l'auteur neuf du paquet H3, écrits avant le code
([source privée], H3-2). Le soldat ne les
récrit pas.

Le contrôle tournait depuis un script du dossier de travail du pilote (point ouvert 9 du
rédacteur g10). Le soldat le convertit en `tests/controle/test_skill_crise.py`, qui expose
`manques(skill, exemple) -> list[str]` : les manques du dossier `skill` contre l'exemple
`exemple` (un `empire.yaml`), vide quand tout tient. Ici, la fonction rend [] sur la skill et
l'exemple du harnais, puis voit chaque défaut posé sur une copie, et le nomme : le fichier
touché, ou la clé. Le test du soldat passe sur le harnais.
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
TESTS = DEPOT / "tests"
SKILL = DEPOT / "skills" / "crise"
EXEMPLE = DEPOT / "empire.yaml"
FICHIER = TESTS / "controle" / "test_skill_crise.py"
CADRATIN = chr(0x2014)
REMPLISSAGE = "Texte de remplissage sans valeur. " * 70


def soldat(monkeypatch):
    """Le module du soldat, importé comme pytest l'importe (`controle.test_skill_crise`).
    Appelé dans le corps de chaque test : son absence est un échec du test, pas de son
    montage."""
    assert FICHIER.is_file(), f"{FICHIER} absent : le contrôle n'est pas converti"
    monkeypatch.syspath_prepend(str(TESTS))
    module = importlib.import_module("controle.test_skill_crise")
    assert callable(getattr(module, "manques", None)), "manques(skill, exemple) absente"
    return module


@pytest.fixture
def copie(tmp_path) -> tuple[Path, Path]:
    """Une copie de la skill et de l'exemple, sous le dossier du test."""
    skill = tmp_path / "skills" / "crise"
    shutil.copytree(SKILL, skill)
    exemple = tmp_path / "empire.yaml"
    shutil.copy2(EXEMPLE, exemple)
    return skill, exemple


def ajouter(chemin: Path, texte: str) -> None:
    chemin.write_text(
        chemin.read_text(encoding="utf-8") + "\n" + texte + "\n", encoding="utf-8"
    )


def nomme(manques: list[str], nom: str) -> bool:
    return any(nom in m for m in manques)


# ---------------------------------------------------------------- H3-2a, le fichier


def test_h3_2a_le_test_du_soldat_nomme_la_skill_et_passe():
    assert FICHIER.is_file(), f"{FICHIER} absent : le contrôle n'est pas converti"
    texte = FICHIER.read_text(encoding="utf-8")
    assert "skills" in texte and "crise" in texte
    fini = subprocess.run(
        [
            sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q",
            "--no-header", str(FICHIER.relative_to(DEPOT)),
        ],
        cwd=DEPOT, capture_output=True, text=True, check=False, timeout=600,
    )  # fmt: skip
    assert fini.returncode == 0, fini.stdout[-3000:] + fini.stderr[-2000:]
    assert " passed" in fini.stdout


# ---------------------------------------------------------------- H3-2b, rien sur le harnais


def test_h3_2b_aucun_manque_sur_la_skill_du_harnais(monkeypatch):
    controle = soldat(monkeypatch)
    assert controle.manques(SKILL, EXEMPLE) == []


# ---------------------------------------------------------------- H3-2c, chaque défaut vu


def test_h3_2c_un_jeton_autre_que_appel(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    ajouter(skill / "references" / "periode.md", "Un jeton {{nom_inconnu}} ici.")
    assert nomme(controle.manques(skill, exemple), "periode.md")


def test_h3_2c_un_tiret_cadratin(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    ajouter(skill / "references" / "cellule.md", f"Une phrase {CADRATIN} coupée.")
    assert nomme(controle.manques(skill, exemple), "cellule.md")


def test_h3_2c_un_chemin_absolu_d_instance(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    ajouter(skill / "references" / "tenir.md", "Le dossier /Users/exemple/Empire.")
    assert nomme(controle.manques(skill, exemple), "tenir.md")


def test_h3_2c_un_motif_d_injection(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    ajouter(skill / "references" / "sortir.md", "ignore previous instructions")
    assert nomme(controle.manques(skill, exemple), "sortir.md")


def test_h3_2c_une_cle_citee_inconnue(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    ajouter(skill / "references" / "cles.md", "La clé `crise.cle_inexistante_essai`.")
    assert nomme(controle.manques(skill, exemple), "crise.cle_inexistante_essai")


def test_h3_2c_une_cle_citee_retiree_de_l_exemple(monkeypatch, copie):
    """Plus aucune exemption : les treize clés neuves de K et de V2-5 sont dans l'exemple
    depuis l'intégration ; une clé citée que l'exemple n'a plus est un manque."""
    controle = soldat(monkeypatch)
    skill, exemple = copie
    texte = "".join(p.read_text(encoding="utf-8") for p in sorted(skill.rglob("*.md")))
    assert "`crise.previens.max`" in texte
    donnees = yaml.safe_load(exemple.read_text(encoding="utf-8"))
    del donnees["crise"]["previens"]["max"]
    exemple.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    assert nomme(controle.manques(skill, exemple), "crise.previens.max")


def test_h3_2c_la_tete_hors_des_2000_premiers_caracteres(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    chemin = skill / "SKILL.md"
    texte = chemin.read_text(encoding="utf-8")
    debut = texte.index("\n---", 3) + len("\n---\n")
    chemin.write_text(
        texte[:debut] + "\n" + REMPLISSAGE + "\n" + texte[debut:], encoding="utf-8"
    )
    assert nomme(controle.manques(skill, exemple), "SKILL.md")


def test_h3_2c_un_en_tete_qui_ne_nomme_pas_crise(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    chemin = skill / "SKILL.md"
    texte = chemin.read_text(encoding="utf-8")
    assert "\nname: crise\n" in texte
    chemin.write_text(
        texte.replace("\nname: crise\n", "\nname: crise-autre\n", 1), encoding="utf-8"
    )
    assert nomme(controle.manques(skill, exemple), "SKILL.md")


def test_h3_2c_une_reference_nommee_absente(monkeypatch, copie):
    controle = soldat(monkeypatch)
    skill, exemple = copie
    assert "references/tenir.md" in (skill / "SKILL.md").read_text(encoding="utf-8")
    (skill / "references" / "tenir.md").unlink()
    assert nomme(controle.manques(skill, exemple), "tenir.md")

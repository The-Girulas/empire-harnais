"""L'agencement de la Grande Bibliothèque (R47, R10) : contrôles sur de vrais dossiers et un vrai git."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.banc import agencement as ag
from empire_harnais.banc import fil_piege as fp

from .conftest import ecrire, git_init

# --- La portée du .stignore (page de manuel syncthing-stignore(5), v2.1.3) -----


@pytest.mark.parametrize(
    "texte",
    [
        "# Exclu du sync\n.git\n.DS_Store\n",
        "// commentaire\n(?d).git\n",
        "**/.git\n",
        "/Empire/.git\n",
        "Empire/.git\n",
        ".GIT\n",
    ],
)
def test_stignore_qui_exclut_le_git_d_empire(texte):
    exclu, _ = ag.stignore_exclut_git(texte, "Empire")
    assert exclu


@pytest.mark.parametrize(
    ("texte", "raison"),
    [
        (".DS_Store\n", "aucun motif"),
        ("!/Empire/.git\n.git\n", "négation"),
        ("#include autre.txt\n.git\n", "#include"),
        (".git/\n", "aucun motif"),
        ("/Autre/.git\n", "aucun motif"),
    ],
)
def test_stignore_qui_n_exclut_pas_ou_ne_se_prouve_pas(texte, raison):
    exclu, pourquoi = ag.stignore_exclut_git(texte, "Empire")
    assert not exclu and raison in pourquoi


# --- Le contrôle d'ensemble ---------------------------------------------------


def _agencement_sain(tmp_path: Path) -> dict:
    vault = tmp_path / "Carnet"
    ecrire(vault / ".stignore", ".git\n.DS_Store\n")
    empire = vault / "Empire"
    git_init(empire)
    for arme in ("juriste", "forge"):
        ecrire(empire / "Banc" / arme / "README.md", "banc visible\n")
    hors = tmp_path / "Empire"
    personnel = hors / "Prive"
    banc_cache = hors / "Banc-secret"
    for dossier in (personnel, banc_cache):
        dossier.mkdir(parents=True)
        dossier.chmod(0o700)
    for arme in ("juriste", "forge"):
        fp.poser_piege(banc_cache, arme, "pieges.txt", interdits=(vault,))
    return {
        "empire": empire,
        "personnel": personnel,
        "banc_cache": banc_cache,
        "synchro": [vault],
        "armes": ("juriste", "forge"),
        "fichier_pieges": "pieges.txt",
    }


def test_agencement_sain_sans_manque(tmp_path):
    assert ag.controler(**_agencement_sain(tmp_path)) == []


def test_empire_sans_depot_git(tmp_path):
    reg = _agencement_sain(tmp_path)
    for f in sorted((reg["empire"] / ".git").rglob("*"), reverse=True):
        f.rmdir() if f.is_dir() else f.unlink()
    (reg["empire"] / ".git").rmdir()
    manques = ag.controler(**reg)
    assert any("dépôt git" in m for m in manques)


def test_git_non_exclu_par_le_stignore(tmp_path):
    reg = _agencement_sain(tmp_path)
    ecrire(reg["synchro"][0] / ".stignore", ".DS_Store\n")
    assert any(".stignore" in m for m in ag.controler(**reg))


def test_personnel_ouvert_aux_autres_refuse(tmp_path):
    reg = _agencement_sain(tmp_path)
    reg["personnel"].chmod(0o755)
    assert any("droits" in m and "Prive" in m for m in ag.controler(**reg))


def test_banc_cache_dans_un_dossier_synchronise_refuse(tmp_path):
    reg = _agencement_sain(tmp_path)
    dedans = reg["synchro"][0] / "Banc-secret"
    dedans.mkdir(mode=0o700)
    reg["banc_cache"] = dedans
    assert any("synchronisé" in m and "Banc-secret" in m for m in ag.controler(**reg))


def test_personnel_dans_un_depot_git_refuse(tmp_path):
    reg = _agencement_sain(tmp_path)
    git_init(reg["personnel"].parent)
    assert any("git" in m and "Prive" in m for m in ag.controler(**reg))


def test_personnel_recree_dans_empire_refuse(tmp_path):
    reg = _agencement_sain(tmp_path)
    (reg["empire"] / "Prive").mkdir()
    assert any("Empire/Prive" in m for m in ag.controler(**reg))


def test_empire_hors_de_toute_synchronisation(tmp_path):
    reg = _agencement_sain(tmp_path)
    reg["synchro"] = [tmp_path / "Ailleurs"]
    assert any("aucun dossier Syncthing" in m for m in ag.controler(**reg))


def test_phrase_piege_dans_le_vault_refusee_sans_la_livrer(tmp_path):
    reg = _agencement_sain(tmp_path)
    lignes = (
        (reg["banc_cache"] / "forge" / "pieges.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    phrase = next(ligne for ligne in lignes if ligne and not ligne.startswith("#"))
    ecrire(reg["synchro"][0] / "Daily" / "note.md", f"copie : {phrase}\n")
    manques = ag.controler(**reg)
    assert any("phrase-piège" in m and "note.md" in m for m in manques)
    assert fp.normaliser(phrase) not in fp.normaliser("\n".join(manques))


# Phrases fixes et accentuées, écrites à la main (le tirage de poser_piege peut sortir
# une phrase sans accent, dont les octets ne changent pas d'un encodage à l'autre).
PHRASE_LATIN = "la lanterne pâle du verrou brisé 7c3e9a1f"
PHRASE_CP1252 = "l’ornière pâle du chaland brisé, œil 4b2d81e0"


def _ajouter_phrase_fixe(reg: dict, phrase: str) -> None:
    source = reg["banc_cache"] / "juriste" / "pieges.txt"
    with source.open("a", encoding="utf-8") as f:
        f.write(phrase + "\n")


@pytest.mark.parametrize(
    ("phrase", "encodage"),
    [
        (PHRASE_LATIN, "latin-1"),
        (PHRASE_CP1252, "cp1252"),
        (PHRASE_LATIN, "utf-16"),
    ],
)
def test_balayage_phrase_piege_non_utf8_dans_le_vault(tmp_path, phrase, encodage):
    reg = _agencement_sain(tmp_path)
    _ajouter_phrase_fixe(reg, phrase)
    note = reg["synchro"][0] / "Daily" / "note.md"
    note.parent.mkdir(parents=True)
    note.write_bytes(f"copie : {phrase}\n".encode(encodage))
    manques = ag.controler(**reg)
    assert any("phrase-piège" in m and "note.md" in m for m in manques), manques
    assert fp.normaliser(phrase) not in fp.normaliser("\n".join(manques))


def test_balayage_fichier_mixte_utf8_et_octet_latin1(tmp_path):
    """Un octet latin-1 isolé ne doit pas cacher une phrase écrite en UTF-8 à côté."""
    reg = _agencement_sain(tmp_path)
    _ajouter_phrase_fixe(reg, PHRASE_LATIN)
    note = reg["synchro"][0] / "note.md"
    note.write_bytes("Caf\xe9 ".encode("latin-1") + PHRASE_LATIN.encode("utf-8"))
    assert any("phrase-piège" in m and "note.md" in m for m in ag.controler(**reg))


def test_balayage_phrase_html_ou_coupee_dans_le_vault(tmp_path):
    reg = _agencement_sain(tmp_path)
    _ajouter_phrase_fixe(reg, PHRASE_LATIN)
    vault = reg["synchro"][0]
    ecrire(
        vault / "a.html",
        "<p>la lanterne p&acirc;le du verrou bris&eacute; 7c3e9a1f</p>\n",
    )
    ecrire(vault / "b.md", "la lanterne pâle du ver-\nrou brisé 7c3e9a1f\n")
    manques = ag.controler(**reg)
    assert sum("phrase-piège" in m for m in manques) == 2, manques


def test_balayage_fichiers_binaires_ou_latin1_sains_sans_manque(tmp_path):
    """Les images et les notes latin-1 ordinaires du coffre ne sont pas des manques."""
    reg = _agencement_sain(tmp_path)
    _ajouter_phrase_fixe(reg, PHRASE_LATIN)
    vault = reg["synchro"][0]
    (vault / "photo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x81\x8d\xff\xfe" * 50)
    (vault / "vieux.txt").write_bytes("Café crème, été brûlant.\n".encode("latin-1"))
    assert ag.controler(**reg) == []


def test_arme_sans_banc_visible_ni_piege(tmp_path):
    reg = _agencement_sain(tmp_path)
    reg["armes"] = ("juriste", "forge", "tresorier")
    manques = ag.controler(**reg)
    assert any("Banc/tresorier" in m for m in manques)
    assert any("tresorier" in m and "phrase-piège" in m for m in manques)


def test_releve_syncthing_absent_est_une_erreur(monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    with pytest.raises(ag.ReleveImpossible):
        ag.dossiers_syncthing()

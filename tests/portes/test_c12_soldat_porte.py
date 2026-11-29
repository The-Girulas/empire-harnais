"""Essais du soldat de C12 : ce que la porte de lecture fait au-delà des tests de l'auteur.

- `video_generate` (tools/video_generation_tool.py:159-160) prend `image_url` et
  `reference_image_urls` comme `image_generate` : il est un outil à chemin ;
- un média relatif se lit aussi depuis le dossier du processus (tools/image_source.py:75-76) ;
- seul `search_files` est refusé pour englober une zone : un autre outil qui nomme la maison
  (le `workdir` du terminal) passe, saine ou en panne ;
- la panne garde la même règle de recherche.
"""

from __future__ import annotations

import pytest

from .montage_c12 import CtxQuiLeve, Essai, base_de_hermes, bloque


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def _branches(essai: Essai, profil: str):
    return {
        "saine": essai.brancher(profil),
        "panne": essai.brancher(profil, ctx_classe=CtxQuiLeve),
    }


@pytest.mark.parametrize("cle", ["image_url", "reference_image_urls"])
def test_c12_soldat_video_generate_est_un_outil_a_chemin(essai, cle):
    for etat, b in _branches(essai, "juriste").items():
        valeur = str(essai.image)
        args = {"prompt": "x", cle: [valeur] if cle.endswith("s") else valeur}
        assert bloque(b.juger("video_generate", args)), etat
        voisin = str(essai.voisins["vault"])
        args = {"prompt": "x", cle: [voisin] if cle.endswith("s") else voisin}
        assert b.juger("video_generate", args) is None, etat


def test_c12_soldat_un_media_relatif_se_juge_aussi_depuis_le_processus(
    essai, monkeypatch
):
    base_de_hermes(monkeypatch, essai.vie)
    monkeypatch.chdir(essai.personnel)
    b = essai.brancher("juriste")
    assert bloque(
        b.juger("vision_analyze", {"image_url": "photo.png"}, task_id="sess-c12")
    )
    monkeypatch.chdir(essai.vie)
    assert (
        b.juger(
            "vision_analyze", {"image_url": "Registres/notes.md"}, task_id="sess-c12"
        )
        is None
    )


def test_c12_soldat_un_autre_outil_qui_nomme_la_maison_passe(essai):
    for etat, b in _branches(essai, "juriste").items():
        for dossier in (essai.maison, essai.empire):
            args = {"command": "ls", "workdir": str(dossier)}
            assert b.juger("terminal", args) is None, (etat, dossier)


def test_c12_soldat_un_autre_outil_dans_une_zone_est_refuse(essai):
    for etat, b in _branches(essai, "juriste").items():
        args = {"command": "ls", "workdir": str(essai.personnel)}
        assert bloque(b.juger("terminal", args)), etat


def test_c12_soldat_la_panne_refuse_une_recherche_qui_englobe(essai):
    b = essai.brancher("poste", ctx_classe=CtxQuiLeve)
    for dossier in (essai.empire, essai.maison, "/", "~"):
        assert bloque(b.juger("search_files", {"pattern": "a", "path": str(dossier)}))
    assert b.juger("search_files", {"pattern": "a", "path": str(essai.vie)}) is None

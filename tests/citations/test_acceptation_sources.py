"""Tests d'acceptation de C5, critère C5-5 : ce qui se lit comme source.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). Chaque source fautive porte la citation,
sauf mention : seule la raison de source peut la refuser.
"""

from __future__ import annotations

import os

import pytest

from .montage import (
    CHAUDIERE,
    CITATION_ENTRETIEN,
    ecrire,
    fait,
    raisons,
    registre,
    verifier,
)


def _un_fait(dossier, source, nom="f", **options):
    """Le registre `<dossier>/faits.md` d'un seul fait cité dans CHAUDIERE ; ses raisons."""
    reg = registre(dossier / "faits.md", [fait(nom, source, CITATION_ENTRETIEN)])
    return raisons(verifier(reg, **options))[nom]


# ---------------------------------------------------------------- C5-5


@pytest.mark.parametrize(
    "source",
    [
        "https://exemple.org/chaudiere",
        "http://exemple.org/chaudiere",
        "file:///tmp/chaudiere.md",
    ],
)
def test_c5_5_une_source_distante_est_refusee(tmp_path, source):
    assert _un_fait(tmp_path, source) == ["source_distante"]


@pytest.mark.parametrize("zone", ["hermes", "Prive", "Banc-secret"])
def test_c5_5_les_trois_zones_sont_interdites(tmp_path, zone):
    zones = [tmp_path / "hermes", tmp_path / "Prive", tmp_path / "Banc-secret"]
    ecrire(tmp_path / zone / "notes" / "chaudiere.md", CHAUDIERE)
    assert _un_fait(
        tmp_path, f"{zone}/notes/chaudiere.md", interdits=[str(z) for z in zones]
    ) == ["source_interdite"]


def test_c5_5_une_zone_est_interdite_meme_sans_fichier(tmp_path):
    (tmp_path / "Prive").mkdir()
    assert _un_fait(
        tmp_path, "Prive/absent.md", interdits=[str(tmp_path / "Prive")]
    ) == ["source_interdite"]


def test_c5_5_hors_de_la_racine(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    ailleurs = ecrire(tmp_path / "ailleurs" / "chaudiere.md", CHAUDIERE)
    assert _un_fait(vault, "../ailleurs/chaudiere.md") == ["source_hors_racine"]
    assert _un_fait(vault, str(ailleurs)) == ["source_hors_racine"]


def test_c5_5_un_lien_qui_sort_de_la_racine(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    cible = ecrire(tmp_path / "ailleurs" / "chaudiere.md", CHAUDIERE)
    os.symlink(cible, vault / "lien.md")
    assert _un_fait(vault, "lien.md") == ["source_hors_racine"]
    os.symlink(cible.parent, vault / "dossier-lie")
    assert _un_fait(vault, "dossier-lie/chaudiere.md") == ["source_hors_racine"]


def test_c5_5_la_racine_nommee_elargit(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    ecrire(tmp_path / "ailleurs" / "chaudiere.md", CHAUDIERE)
    assert _un_fait(vault, "../ailleurs/chaudiere.md", racine=str(tmp_path)) == []


@pytest.mark.parametrize("source", [".cache/chaudiere.md", "notes/.brouillon.md"])
def test_c5_5_une_partie_cachee_est_refusee(tmp_path, source):
    ecrire(tmp_path / source, CHAUDIERE)
    assert _un_fait(tmp_path, source) == ["source_cachee"]


def test_c5_5_le_registre_n_est_pas_sa_propre_source(tmp_path):
    assert _un_fait(tmp_path, "faits.md") == ["source_registre"]
    assert _un_fait(tmp_path, str(tmp_path / "faits.md")) == ["source_registre"]


def test_c5_5_une_source_introuvable(tmp_path):
    (tmp_path / "sources").mkdir()
    assert _un_fait(tmp_path, "sources/absente.md") == ["source_introuvable"]


@pytest.mark.parametrize("cas", ["un dossier", "pas de l'UTF-8"])
def test_c5_5_une_source_illisible(tmp_path, cas):
    if cas == "un dossier":
        (tmp_path / "sources" / "chaudiere.md").mkdir(parents=True)
    else:
        (tmp_path / "sources").mkdir()
        (tmp_path / "sources" / "chaudiere.md").write_bytes(
            CHAUDIERE.encode("latin-1", errors="replace")
        )
    assert _un_fait(tmp_path, "sources/chaudiere.md") == ["source_illisible"]


def test_c5_5_l_ordre_des_raisons_de_source(tmp_path):
    vault = tmp_path / "vault"
    ecrire(tmp_path / "hermes" / "chaudiere.md", CHAUDIERE)
    ecrire(tmp_path / ".cache" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        vault / "faits.md",
        [
            fait("zone-hors-racine", "../hermes/chaudiere.md", CITATION_ENTRETIEN),
            fait("zone-distante", "https://exemple.org/hermes", CITATION_ENTRETIEN),
            fait("hors-racine-cachee", "../.cache/chaudiere.md", CITATION_ENTRETIEN),
            fait("hors-racine-absente", "../absente.md", CITATION_ENTRETIEN),
            fait("cachee-absente", ".brouillons/absente.md", CITATION_ENTRETIEN),
        ],
    )
    rapport = verifier(reg, interdits=[str(tmp_path / "hermes")])
    assert raisons(rapport) == {
        "zone-hors-racine": ["source_interdite"],
        "zone-distante": ["source_distante"],
        "hors-racine-cachee": ["source_hors_racine"],
        "hors-racine-absente": ["source_hors_racine"],
        "cachee-absente": ["source_cachee"],
    }

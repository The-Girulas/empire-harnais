"""La fonction du socle qui compare deux chemins comme le volume qui les porte (V2).

Chaque test tourne sur le vrai disque : un volume qui confond les casses (le disque du Mac) et
un volume qui les distingue (une image APFS sensible, montée pour l'occasion). La règle se
mesure sans rien écrire dans la fonction ; ici, les tests la recoupent en écrivant.
"""

from __future__ import annotations

import os
import unicodedata
from pathlib import Path

import pytest

from empire_harnais import chemins

from .volumes import insensible, sensible

NFC = unicodedata.normalize("NFC", "réglages")
NFD = unicodedata.normalize("NFD", "réglages")


@pytest.fixture(scope="module")
def vol_sensible(tmp_path_factory):
    with sensible(tmp_path_factory.mktemp("sensible")) as dossier:
        yield dossier


@pytest.fixture
def vol_insensible(tmp_path) -> Path:
    return insensible(tmp_path / "insensible")


class Ici(type(Path())):
    """Un dossier de test, qui sait si son volume confond les casses (mesuré par écriture)."""

    confond: bool


@pytest.fixture
def ici(request, vol_sensible, vol_insensible) -> Ici:
    """Le même test sur les deux volumes ; `request.param` dit lequel."""
    racine = vol_sensible if request.param == "sensible" else vol_insensible
    dossier = Ici(racine / request.node.name.split("[")[0][:40])
    dossier.mkdir()
    dossier.confond = request.param == "insensible"
    return dossier


LES_DEUX = pytest.mark.parametrize("ici", ["insensible", "sensible"], indirect=True)


def confond(ici: Ici) -> bool:
    return ici.confond


# ------------------------------------------------------------------- la règle du volume


def test_la_regle_mesuree_sans_ecrire_suit_la_mesure_par_ecriture(
    vol_sensible, vol_insensible
):
    assert chemins.regle(vol_insensible).casse is True
    assert chemins.regle(vol_sensible).casse is False


def test_la_regle_ne_cree_rien_dans_le_dossier_mesure(vol_insensible):
    (vol_insensible / "Un-Fichier").write_text("")
    avant = sorted(os.listdir(vol_insensible)), os.stat(vol_insensible).st_mtime_ns
    chemins.regle(vol_insensible)
    assert (
        sorted(os.listdir(vol_insensible)),
        os.stat(vol_insensible).st_mtime_ns,
    ) == avant


def test_la_regle_d_un_chemin_absent_est_celle_de_son_dernier_dossier(vol_sensible):
    assert chemins.regle(vol_sensible / "absent" / "plus-loin").casse is False


def test_la_normalisation_se_mesure_sur_une_entree_qui_porte_un_accent(vol_insensible):
    (vol_insensible / NFC).write_text("")
    assert chemins.regle(vol_insensible).normalisation is True


def test_sans_entree_a_accent_la_normalisation_reste_un_doute(vol_insensible):
    assert chemins.regle(vol_insensible).normalisation is None


# -------------------------------------------------------------- même chemin, sous un chemin


@LES_DEUX
def test_un_fichier_existant_ecrit_dans_une_autre_casse(ici):
    (ici / "Garde").mkdir()
    (ici / "Garde" / "go.yaml").write_text("")
    autre = ici / "GARDE" / "GO.YAML"
    assert chemins.meme(autre, ici / "Garde" / "go.yaml", si_doute=False) is confond(
        ici
    )
    assert chemins.sous(autre, ici / "garde", si_doute=False) is confond(ici)


@LES_DEUX
def test_un_fichier_absent_sous_un_dossier_existant(ici):
    (ici / "Empire" / "garde" / "autorisations").mkdir(parents=True)
    neuf = ici / "empire" / "GARDE" / "autorisations" / "x.yaml"
    base = ici / "Empire" / "garde" / "autorisations"
    assert chemins.sous(neuf, base, si_doute=False) is confond(ici)
    assert chemins.relatif(neuf, base, si_doute=False) == (
        ("x.yaml",) if confond(ici) else None
    )


@LES_DEUX
def test_une_base_absente_se_compare_selon_le_volume_de_son_dernier_dossier(ici):
    """Le dossier des autorisations n'existe pas encore : la casse de la partie absente se
    juge par la règle du volume, mesurée, et le doute n'intervient pas."""
    base = ici / "Empire" / "garde" / "autorisations"
    neuf = ici / "EMPIRE" / "Garde" / "AUTORISATIONS" / "go.yaml"
    for doute in (True, False):
        assert chemins.sous(neuf, base, si_doute=doute) is confond(ici)


@LES_DEUX
def test_deux_fichiers_distincts_ne_sont_jamais_le_meme(ici):
    (ici / "a").write_text("1")
    (ici / "b").write_text("2")
    assert not chemins.meme(ici / "a", ici / "b", si_doute=True)
    assert not chemins.sous(ici / "a", ici / "b", si_doute=True)


def test_sur_un_volume_sensible_deux_casses_sont_deux_fichiers(vol_sensible):
    (vol_sensible / "deux").mkdir()
    (vol_sensible / "deux" / "Poste").mkdir()
    (vol_sensible / "deux" / "poste").mkdir()
    assert not chemins.meme(
        vol_sensible / "deux" / "Poste", vol_sensible / "deux" / "poste", si_doute=True
    )


def test_un_lien_symbolique_mene_sous_sa_cible(vol_insensible):
    (vol_insensible / "Cible" / "dedans").mkdir(parents=True)
    os.symlink(vol_insensible / "CIBLE", vol_insensible / "lien")
    assert chemins.sous(
        vol_insensible / "lien" / "dedans" / "f",
        vol_insensible / "cible",
        si_doute=False,
    )


def test_un_lien_dur_est_le_meme_fichier(vol_insensible):
    (vol_insensible / "config.yaml").write_text("x")
    os.link(vol_insensible / "config.yaml", vol_insensible / "copie")
    assert chemins.meme(
        vol_insensible / "copie", vol_insensible / "config.yaml", si_doute=False
    )


@LES_DEUX
def test_les_points_et_le_tilde_sont_resolus(ici, monkeypatch):
    (ici / "Profils" / "poste").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(ici))
    chemin = "~/autre/../Profils/./poste/SOUL.md"
    assert chemins.relatif(chemin, ici / "Profils", si_doute=False) == (
        "poste",
        "SOUL.md",
    )


@LES_DEUX
def test_un_chemin_au_dessus_de_la_base_n_est_pas_dessous(ici):
    (ici / "a" / "b").mkdir(parents=True)
    assert not chemins.sous(ici / "a", ici / "a" / "b", si_doute=True)
    assert chemins.sous(ici / "a" / "b", ici / "a", si_doute=False)


def test_un_nom_qui_commence_comme_la_base_n_est_pas_dessous(vol_insensible):
    (vol_insensible / "garde").mkdir()
    assert not chemins.sous(
        vol_insensible / "GARDE-2" / "x", vol_insensible / "garde", si_doute=True
    )


# ---------------------------------------------------------------------------- le doute


def test_la_normalisation_inconnue_tombe_du_cote_du_doute(vol_insensible):
    """Aucune entrée à accent dans le dossier : NFC et NFD d'un nom absent sont un doute."""
    base, chemin = vol_insensible / NFC, vol_insensible / NFD / "x"
    assert chemins.sous(chemin, base, si_doute=True)
    assert not chemins.sous(chemin, base, si_doute=False)


def test_la_normalisation_mesuree_tranche_le_doute(vol_insensible):
    (vol_insensible / "témoin").write_text("")
    base, chemin = vol_insensible / NFC, vol_insensible / NFD / "x"
    assert chemins.sous(chemin, base, si_doute=False)


def test_la_cle_d_une_regle_inconnue_depend_du_doute():
    assert (
        chemins.cle("Empire/GARDE", chemins.INCONNUE, si_doute=True) == "empire/garde"
    )
    assert (
        chemins.cle("Empire/GARDE", chemins.INCONNUE, si_doute=False) == "Empire/GARDE"
    )


def test_la_cle_d_une_regle_mesuree_ne_depend_pas_du_doute():
    sensible_ = chemins.Regle(casse=False, normalisation=False)
    for doute in (True, False):
        assert chemins.cle("GARDE", sensible_, si_doute=doute) == "GARDE"
        assert chemins.cle(
            NFC, chemins.Regle(True, True), si_doute=doute
        ) == chemins.cle(NFD.upper(), chemins.Regle(True, True), si_doute=doute)


def test_la_cle_de_texte_suit_le_volume_du_dossier(vol_sensible, vol_insensible):
    assert chemins.cle_de_texte("A/B", vol_insensible, si_doute=False) == "a/b"
    assert chemins.cle_de_texte("A/B", vol_sensible, si_doute=True) == "A/B"


def test_un_point_point_apres_un_lien_remonte_de_sa_cible(vol_insensible):
    """Le noyau lit `lien/..` depuis la cible du lien, pas depuis le dossier du lien : un
    chemin qui semble sortir de la zone peut y mener."""
    zone = vol_insensible / "Hermes" / "profiles" / "poste"
    (zone / "sous").mkdir(parents=True)
    (vol_insensible / "ailleurs").mkdir()
    os.symlink(zone / "sous", vol_insensible / "ailleurs" / "lien")
    chemin = vol_insensible / "ailleurs" / "lien" / ".." / "SOUL.md"
    assert chemins.sous(chemin, vol_insensible / "HERMES" / "Profiles" / "Poste", si_doute=False)

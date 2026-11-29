"""A8-1 et A8-2 par l'écriture ancrée : `registres.ancre.ecrire` et `empire registre ecrire`.

À l'écriture ancrée d'un registre des leçons, seules les entrées ajoutées ou modifiées, et la
mission de chacune, sont jugées ; une entrée ancienne non touchée ne bloque pas. Un refus lève
`FicheRefusee`, la commande `ecrire` rend 1, et le fichier reste identique octet pour octet.
"""

from __future__ import annotations

import pytest

from empire_harnais.cli import main
from empire_harnais.registres import FicheRefusee, ecrire, lire

from .conftest import (
    IDS_MANQUES,
    MANQUES,
    copie,
    empreinte,
    fautive,
    fichier_reglages,
    lecon,
    registre_lecons,
    reglages,
)

VOIES = ["api", "commande"]


@pytest.fixture
def dossier(tmp_path):
    chemin = tmp_path / "Registres"
    chemin.mkdir()
    return chemin


def ecrire_par(voie: str, chemin, contenu: str, tmp_path, capsys, r=None):
    """Écrit par l'API ou par la commande ; rend (écrit, motifs ou lignes de sortie)."""
    r = reglages() if r is None else r
    lue = lire(chemin)[1] if chemin.exists() else None
    if voie == "api":
        try:
            ecrire(chemin, contenu, lue, "default", reglages=r)
        except FicheRefusee as refus:
            return False, list(refus.motifs)
        return True, []
    source = tmp_path / "source.md"
    source.write_text(contenu, encoding="utf-8")
    config = fichier_reglages(tmp_path, r["lecons"])
    version = ["--empreinte", lue] if lue else ["--nouveau"]
    code = main(
        ["registre", "ecrire", str(chemin), *version]
        + ["--auteur", "default", "--depuis", str(source), "--config", str(config)]
    )
    sortie = capsys.readouterr()
    assert code in (0, 1), sortie.out + sortie.err
    return code == 0, sortie.out.splitlines()


def en_place(dossier, entrees, nom: str = "lecons"):
    """Un registre des leçons déjà sur le disque, posé sans contrôle."""
    chemin = dossier / f"{nom}.md"
    chemin.write_text(registre_lecons(entrees, nom=nom), encoding="utf-8")
    return chemin


# ------------------------------------------------ A8-1 : un registre conforme s'écrit


@pytest.mark.parametrize("voie", VOIES)
def test_a8_1_une_lecon_conforme_s_ecrit(voie, dossier, tmp_path, capsys):
    """A8-1 : l'ajout d'une leçon conforme est écrit ; le fichier porte le contenu neuf."""
    chemin = en_place(dossier, [lecon("L-ancienne", mission="mission-beta")])
    neuf = registre_lecons(
        [lecon("L-ancienne", mission="mission-beta"), lecon("L-neuve")]
    )
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert ecrit, motifs
    assert chemin.read_text(encoding="utf-8") == neuf


# ------------------------------------------------ A8-2 : un refus par manque, fichier intact


@pytest.mark.parametrize("voie", VOIES)
@pytest.mark.parametrize(("champ", "genre"), MANQUES, ids=IDS_MANQUES)
def test_a8_2_une_lecon_fautive_ajoutee_est_refusee(
    voie, champ, genre, dossier, tmp_path, capsys
):
    """A8-2 : l'ajout d'une leçon fautive est refusé (FicheRefusee, code 1), le motif nomme
    l'id et le champ, et le fichier reste identique octet pour octet."""
    chemin = en_place(dossier, [lecon("L-ancienne", mission="mission-beta")])
    avant = empreinte(chemin)
    neuf = registre_lecons(
        [lecon("L-ancienne", mission="mission-beta"), fautive(champ, genre)]
    )
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert not ecrit
    assert any("L-faute" in m and champ in m for m in motifs), motifs
    assert empreinte(chemin) == avant


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_une_lecon_modifiee_est_jugee(voie, dossier, tmp_path, capsys):
    """A8-2 : une entrée modifiée est jugée : vider le verdict d'une leçon en place est refusé."""
    chemin = en_place(dossier, [lecon("L-un")])
    avant = empreinte(chemin)
    neuf = registre_lecons([lecon("L-un", verdict="")])
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert not ecrit
    assert any("L-un" in m and "verdict" in m for m in motifs), motifs
    assert empreinte(chemin) == avant


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_une_entree_ancienne_non_touchee_ne_bloque_pas(
    voie, dossier, tmp_path, capsys
):
    """A8-2 : une leçon ancienne sans verdict, non touchée, ne bloque pas l'ajout d'une leçon
    conforme d'une autre mission."""
    vieille = lecon("L-vieille", mission="mission-beta")
    del vieille["verdict"]
    chemin = en_place(dossier, [vieille])
    neuf = registre_lecons([copie(vieille), lecon("L-neuve", mission="mission-alpha")])
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert ecrit, motifs
    assert chemin.read_text(encoding="utf-8") == neuf


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_la_mission_d_une_entree_ajoutee_est_jugee(
    voie, dossier, tmp_path, capsys
):
    """A8-2 et A8-3 : la mission de l'entrée ajoutée est jugée ; une seconde leçon de la même
    mission, au plafond 1, est refusée, le motif nomme la mission, le fichier reste intact."""
    chemin = en_place(dossier, [lecon("L-un")])
    avant = empreinte(chemin)
    neuf = registre_lecons([lecon("L-un"), lecon("L-deux")])
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys, reglages(1))
    assert not ecrit
    assert any("mission-alpha" in m for m in motifs), motifs
    assert empreinte(chemin) == avant


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_pas_de_lecon_ajoutee_a_une_mission_qui_a_sa_lecon(
    voie, dossier, tmp_path, capsys
):
    """A8-3 à l'écriture : « pas de leçon » ajoutée à une mission qui porte une leçon est
    refusée, même sous le plafond."""
    chemin = en_place(dossier, [lecon("L-un")])
    avant = empreinte(chemin)
    rien = {"id": "L-rien", "mission": "mission-alpha", "lecon": "pas de leçon"}
    neuf = registre_lecons([lecon("L-un"), rien])
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys, reglages(2))
    assert not ecrit
    assert any("mission-alpha" in m for m in motifs), motifs
    assert empreinte(chemin) == avant


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_creer_un_registre_avec_une_lecon_fautive_est_refuse(
    voie, dossier, tmp_path, capsys
):
    """A8-2 : à la création, chaque entrée est ajoutée, donc jugée ; le fichier n'est pas créé."""
    chemin = dossier / "lecons.md"
    neuf = registre_lecons([fautive("preuve", "absent")])
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert not ecrit
    assert any("L-faute" in m and "preuve" in m for m in motifs), motifs
    assert not chemin.exists()


@pytest.mark.parametrize("voie", VOIES)
def test_a8_1_un_registre_de_campagne_des_lecons_est_controle(
    voie, dossier, tmp_path, capsys
):
    """A8-1 : un registre `<campagne>-lecons` est un registre des leçons à l'écriture."""
    chemin = en_place(dossier, [], nom="chantier-lecons")
    avant = empreinte(chemin)
    neuf = registre_lecons([fautive("verdict", "absent")], nom="chantier-lecons")
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert not ecrit
    assert empreinte(chemin) == avant


@pytest.mark.parametrize("voie", VOIES)
def test_a8_1_un_autre_registre_n_est_pas_controle_comme_des_lecons(
    voie, dossier, tmp_path, capsys
):
    """A8-1 : un registre dont le nom n'est ni `lecons` ni `*-lecons` n'est pas jugé ici."""
    chemin = en_place(dossier, [], nom="decisions")
    neuf = registre_lecons([fautive("verdict", "absent")], nom="decisions")
    ecrit, motifs = ecrire_par(voie, chemin, neuf, tmp_path, capsys)
    assert ecrit, motifs

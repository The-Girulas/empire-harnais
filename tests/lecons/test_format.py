"""A8-1 à A8-3 par la fonction et par la commande : le format du registre des leçons, le refus
d'une leçon sans verdict ou sans preuve, le plafond par mission et « pas de leçon ».

La fonction : `empire_harnais.lecons.verifier_texte(texte, reglages)`, qui rend la liste des
manques (vide : accepté). La commande : `empire registre controle-lecons <fichier>
[--config F] [--json]`, codes 0 accepté, 1 refusé, 2 erreur d'usage, une ligne par manque.
L'écriture ancrée, la troisième voie, est dans test_ecriture.py.
"""

from __future__ import annotations

import json
import re

import pytest

from empire_harnais.cli import main
from empire_harnais.registres.entrees import entrees

from .conftest import (
    CHAMPS,
    DOC,
    GABARIT,
    IDS_MANQUES,
    MANQUES,
    fautive,
    fichier_reglages,
    lecon,
    manques,
    registre_lecons,
    reglages,
    sans_lecon,
)

VOIES = ["fonction", "commande"]


def juger(voie: str, texte: str, r: dict, tmp_path, capsys) -> tuple[bool, list[str]]:
    """(accepté, lignes de manque) par la voie demandée."""
    if voie == "fonction":
        trouves = manques(texte, r)
        return not trouves, trouves
    registre = tmp_path / "lecons.md"
    registre.write_text(texte, encoding="utf-8")
    config = fichier_reglages(tmp_path, r["lecons"])
    code = main(["registre", "controle-lecons", str(registre), "--config", str(config)])
    sortie = capsys.readouterr()
    assert code in (0, 1), sortie.out + sortie.err
    return code == 0, sortie.out.splitlines()


def nombre(n: int, texte: str) -> bool:
    """Le nombre `n` figure dans le texte, seul (pas dans un nombre plus long)."""
    return re.search(rf"(?<!\d){n}(?!\d)", texte) is not None


# ------------------------------------------------ A8-1 : le format, le gabarit, la doc


@pytest.mark.parametrize("voie", VOIES)
def test_a8_1_un_registre_conforme_passe(voie, tmp_path, capsys):
    """A8-1 : un registre conforme passe la fonction (liste vide) et la commande (code 0)."""
    texte = registre_lecons(
        [
            lecon("L-alpha", mission="mission-alpha"),
            lecon("L-beta", mission="mission-beta", verdict="nui"),
            sans_lecon("L-gamma", mission="mission-gamma"),
        ]
    )
    accepte, trouves = juger(voie, texte, reglages(), tmp_path, capsys)
    assert accepte, trouves


def test_a8_1_le_registre_des_campagnes_finit_par_lecons(tmp_path, capsys):
    """A8-1 : la forme `*-lecons` est un registre des leçons comme `lecons`."""
    texte = registre_lecons([fautive("verdict", "absent")], nom="chantier-lecons")
    assert any("L-faute" in m for m in manques(texte, reglages()))


def test_a8_1_le_gabarit_porte_les_cinq_champs():
    """A8-1 : le gabarit `registres/gabarits/entree-lecon.md` est une entrée lisible qui porte
    `id`, `mission`, `lecon`, `verdict` et `preuve`."""
    (entree,) = entrees(GABARIT.read_text(encoding="utf-8"))
    assert entree.erreur is None
    assert set(CHAMPS) <= set(entree.donnees)


def test_a8_1_la_doc_dit_le_format_les_deux_cles_et_les_trois_voies():
    """A8-1 : `docs/lecons.md` nomme les cinq champs, les deux clés et les trois voies."""
    texte = DOC.read_text(encoding="utf-8")
    for mot in CHAMPS:
        assert mot in texte, mot
    for mot in (
        "lecons.max_par_mission",
        "lecons.verdicts",
        "verifier_texte",
        "controle-lecons",
        "registre ecrire",
    ):
        assert mot in texte, mot


def test_a8_1_la_commande_en_json(tmp_path, capsys):
    """A8-1 : `--json` rend la même chose en JSON, comme `controle-probleme` (clé `accepte`)."""
    config = fichier_reglages(tmp_path, reglages()["lecons"])
    bon = tmp_path / "bon.md"
    bon.write_text(registre_lecons([lecon("L-alpha")]), encoding="utf-8")
    mauvais = tmp_path / "mauvais.md"
    mauvais.write_text(
        registre_lecons([fautive("verdict", "absent")]), encoding="utf-8"
    )
    args = ["--config", str(config), "--json"]
    assert main(["registre", "controle-lecons", str(bon), *args]) == 0
    assert json.loads(capsys.readouterr().out)["accepte"] is True
    assert main(["registre", "controle-lecons", str(mauvais), *args]) == 1
    assert json.loads(capsys.readouterr().out)["accepte"] is False


def test_a8_1_un_fichier_absent_est_une_erreur_d_usage(tmp_path, capsys):
    """A8-1 : code 2 sur une erreur d'usage (fichier absent), 0 sur le même appel valide."""
    config = fichier_reglages(tmp_path, reglages()["lecons"])
    present = tmp_path / "lecons.md"
    present.write_text(registre_lecons([lecon("L-alpha")]), encoding="utf-8")
    absent = tmp_path / "absent.md"
    assert (
        main(["registre", "controle-lecons", str(present), "--config", str(config)])
        == 0
    )
    assert (
        main(["registre", "controle-lecons", str(absent), "--config", str(config)]) == 2
    )


# ------------------------------------------------ A8-2 : sans verdict, sans preuve


@pytest.mark.parametrize("voie", VOIES)
@pytest.mark.parametrize(("champ", "genre"), MANQUES, ids=IDS_MANQUES)
def test_a8_2_une_lecon_fautive_est_refusee(voie, champ, genre, tmp_path, capsys):
    """A8-2 : un champ manquant, vide, ou un verdict hors de `lecons.verdicts` (comparaison
    exacte) refuse la leçon ; le manque nomme l'id et le champ ; l'entrée conforme voisine
    n'est pas nommée."""
    texte = registre_lecons(
        [lecon("L-bonne", mission="mission-beta"), fautive(champ, genre)]
    )
    accepte, trouves = juger(voie, texte, reglages(), tmp_path, capsys)
    assert not accepte
    assert any("L-faute" in m and champ in m for m in trouves), trouves
    assert not any("L-bonne" in m for m in trouves), trouves


@pytest.mark.parametrize("voie", VOIES)
def test_a8_2_pas_de_lecon_se_compare_exactement(voie, tmp_path, capsys):
    """A8-2 et A8-3 : « Pas de leçon. » n'est pas « pas de leçon » ; c'est une leçon, qui exige
    verdict et preuve."""
    entree = {"id": "L-presque", "mission": "mission-alpha", "lecon": "Pas de leçon."}
    accepte, trouves = juger(
        voie, registre_lecons([entree]), reglages(), tmp_path, capsys
    )
    assert not accepte
    assert any("L-presque" in m for m in trouves), trouves


# ------------------------------------------------ A8-3 : le plafond par mission


@pytest.mark.parametrize("voie", VOIES)
def test_a8_3_une_lecon_par_mission_passe(voie, tmp_path, capsys):
    """A8-3 : une leçon, plafond 1 : accepté."""
    texte = registre_lecons([lecon("L-un")])
    accepte, trouves = juger(voie, texte, reglages(1), tmp_path, capsys)
    assert accepte, trouves


@pytest.mark.parametrize("voie", VOIES)
def test_a8_3_deux_lecons_d_une_mission_au_plafond_1_sont_refusees(
    voie, tmp_path, capsys
):
    """A8-3 : deux leçons de la même mission, plafond 1 : refus qui nomme la mission."""
    texte = registre_lecons([lecon("L-un"), lecon("L-deux")])
    accepte, trouves = juger(voie, texte, reglages(1), tmp_path, capsys)
    assert not accepte
    assert any("mission-alpha" in m for m in trouves), trouves


def test_a8_3_le_refus_nomme_la_mission_le_compte_et_le_plafond():
    """A8-3 : trois leçons, plafond 2 : le manque nomme la mission, 3 et 2."""
    texte = registre_lecons([lecon("L-un"), lecon("L-deux"), lecon("L-trois")])
    trouves = manques(texte, reglages(2))
    assert any(
        "mission-alpha" in m and nombre(3, m) and nombre(2, m) for m in trouves
    ), trouves


@pytest.mark.parametrize("voie", VOIES)
def test_a8_3_la_mission_se_compare_exactement(voie, tmp_path, capsys):
    """A8-3 : « mission-alpha » et « Mission-alpha » sont deux missions ; plafond 1 tenu."""
    texte = registre_lecons(
        [
            lecon("L-un", mission="mission-alpha"),
            lecon("L-deux", mission="Mission-alpha"),
        ]
    )
    accepte, trouves = juger(voie, texte, reglages(1), tmp_path, capsys)
    assert accepte, trouves


@pytest.mark.parametrize("voie", VOIES)
def test_a8_3_pas_de_lecon_seule_passe(voie, tmp_path, capsys):
    """A8-3 : « pas de leçon » seule : ni verdict ni preuve exigés."""
    texte = registre_lecons([sans_lecon("L-rien")])
    accepte, trouves = juger(voie, texte, reglages(1), tmp_path, capsys)
    assert accepte, trouves


def test_a8_3_pas_de_lecon_ne_compte_pas_au_plafond():
    """A8-3 : au plafond 0, « pas de leçon » passe et une leçon est refusée."""
    assert manques(registre_lecons([sans_lecon("L-rien")]), reglages(0)) == []
    trouves = manques(registre_lecons([lecon("L-un")]), reglages(0))
    assert any("mission-alpha" in m for m in trouves), trouves


@pytest.mark.parametrize("voie", VOIES)
def test_a8_3_pas_de_lecon_avec_une_lecon_est_refusee(voie, tmp_path, capsys):
    """A8-3 : une mission qui porte à la fois « pas de leçon » et une leçon est refusée, même
    sous le plafond ; le refus nomme la mission."""
    texte = registre_lecons([sans_lecon("L-rien"), lecon("L-un")])
    accepte, trouves = juger(voie, texte, reglages(2), tmp_path, capsys)
    assert not accepte
    assert any("mission-alpha" in m for m in trouves), trouves

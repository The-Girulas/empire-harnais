"""C9 · `empire cartes relier` et la fiche réelle conforme (C9-4, C9-5).

Spécification : `[source privée]` de la campagne. La proposante écrit le jugement ;
le lien de la fiche à ses générateurs se repose par un script, depuis le squelette, sans
dépendre de ce qu'elle a recopié ni de ce dont elle se souvient. Le cas de B2-preuves : une fiche
qui porte les champs de sa consigne (générateurs sans sortie, passes et options sans générateur)
est refusée par les deux juges ; reliée, elle passe. Le cas de B1 : un finaliste donné au
mauvais générateur reprend le sien.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from cartes.aides import ecrire_config

from .test_c9_pieces import (
    DELEGUER,
    FINALISTES,
    G1,
    G2,
    GARDER,
    MODELE_1,
    MODELE_2,
    PASSES_G1,
    PASSES_G2,
    TETE,
    chaine,
    controle_etape,
    deux_generateurs,
    ecrire_generateur,
    ecrire_yaml,
    lire_yaml,
    option,
    p3,
    relier,
    remplir,
    squelette,
)

LIEN = ("generateurs", "passes", "options")


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


@pytest.fixture
def cfg(tmp_path: Path) -> Path:
    return ecrire_config(tmp_path)


def _squelette(tmp_path: Path, cfg: Path, capsys, gens=None) -> tuple[Path, dict]:
    dossier = tmp_path / "r03"
    gens = gens if gens is not None else deux_generateurs(dossier)
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, gens)
    assert vu.code == 0, vu.texte
    return chemin, lire_yaml(chemin)


# ---------------------------------------------------------------- C9-4 · relier


def test_c9_4_relier_pose_le_lien_du_squelette_et_garde_le_reste(tmp_path, cfg, capsys):
    """C9-4 : la fiche reliée porte les trois clés du squelette, telles quelles ; chaque autre
    clé de la fiche est gardée telle quelle ; chaque finaliste prend le générateur de son
    option. La sortie standard donne le chemin, le SHA-256 du fichier écrit, `remplaces` vide
    (la fiche ne portait aucune des trois clés) et `corriges` (les trois finalistes, sans
    générateur). `--fiche` et `--squelette` ne sont pas écrits."""
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys)
    fiche = ecrire_yaml(tmp_path / "r03" / "fiche-proposante.yaml", remplir(sq))
    avant = (sha256(fiche), sha256(chemin_sq))
    sortie = tmp_path / "r03" / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 0, vu.texte
    assert (sha256(fiche), sha256(chemin_sq)) == avant

    lue, reliee = lire_yaml(fiche), lire_yaml(sortie)
    for cle in LIEN:
        assert reliee[cle] == sq[cle], cle
    assert set(reliee) == set(lue) | set(LIEN)
    for cle in set(lue) - {"finalistes"}:
        assert reliee[cle] == lue[cle], cle
    attendus = {o["nom"]: o["generateur"] for o in sq["options"]}
    assert [(f["nom"], f["generateur"]) for f in reliee["finalistes"]] == [
        (n, attendus[n]) for n in FINALISTES
    ]
    for f_lu, f_relie in zip(lue["finalistes"], reliee["finalistes"]):
        assert {k: v for k, v in f_relie.items() if k != "generateur"} == f_lu

    rendu = vu.json()
    assert os.path.realpath(rendu["fiche"]) == os.path.realpath(sortie)
    assert rendu["sha256"] == sha256(sortie)
    assert rendu["remplaces"] == []
    assert rendu["corriges"] == list(FINALISTES)


def test_c9_4_relier_remplace_le_lien_recopie_et_corrige_le_finaliste_de_b1(
    tmp_path, cfg, capsys
):
    """C9-4 : la fiche porte les champs de la consigne de B2-preuves, et un finaliste donné au
    mauvais générateur (le cas de B1) : `remplaces` nomme les trois clés, dans l'ordre ;
    `corriges` nomme ce seul finaliste, qui reprend le générateur de son option ; les autres
    gardent le leur."""
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys)
    fiche = ecrire_yaml(
        tmp_path / "r03" / "fiche-proposante.yaml",
        remplir(sq, "b2p", memoire={GARDER: G2}),
    )
    sortie = tmp_path / "r03" / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 0, vu.texte
    rendu = vu.json()
    assert rendu["remplaces"] == list(LIEN)
    assert rendu["corriges"] == [GARDER]
    reliee = lire_yaml(sortie)
    assert [(f["nom"], f["generateur"]) for f in reliee["finalistes"]] == [
        (TETE, G1), (GARDER, G1), (DELEGUER, G2),
    ]  # fmt: skip
    assert [g["famille"] for g in reliee["generateurs"]] == ["fabrique-a", "fabrique-b"]


def test_c9_4_le_nom_d_un_finaliste_se_compare_sans_casse_ni_blancs_repetes(
    tmp_path, cfg, capsys
):
    """C9-4 : un finaliste écrit avec une autre casse et des blancs répétés prend le générateur
    de son option ; son nom reste tel qu'il est écrit."""
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys)
    donnees = remplir(sq)
    donnees["finalistes"][2]["nom"] = "déléguer  le SUIVI au pilote"
    fiche = ecrire_yaml(tmp_path / "r03" / "fiche-proposante.yaml", donnees)
    sortie = tmp_path / "r03" / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 0, vu.texte
    dernier = lire_yaml(sortie)["finalistes"][2]
    assert (dernier["nom"], dernier["generateur"]) == (
        "déléguer  le SUIVI au pilote",
        G2,
    )


def test_c9_4_un_finaliste_hors_des_options_est_refuse(tmp_path, cfg, capsys):
    """C9-4 : un finaliste dont le nom n'est celui d'aucune option du squelette : code 1, son
    nom dans la sortie, rien d'écrit."""
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys)
    donnees = remplir(sq)
    donnees["finalistes"][1]["nom"] = "Une option inventée"
    fiche = ecrire_yaml(tmp_path / "r03" / "fiche-proposante.yaml", donnees)
    sortie = tmp_path / "r03" / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 1, vu.texte
    assert "Une option inventée" in vu.texte
    assert not sortie.exists()


def test_c9_4_un_nom_venu_de_deux_generateurs(tmp_path, cfg, capsys):
    """C9-4 : les deux générateurs proposent le statu quo. Le finaliste qui nomme l'un d'eux
    le garde, sans entrer dans `corriges` ; sans générateur, ou avec un générateur qui n'en
    est pas, il est refusé, code 1, son nom dans la sortie, rien d'écrit."""
    dossier = tmp_path / "r03"
    passes_g2 = [
        {
            "origine": "objectif_par_objectif",
            "options": [option(DELEGUER, "deleguer"), option(GARDER, "statu_quo")],
        },
        *PASSES_G2[1:],
    ]
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, passes_g2, MODELE_2)
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys, [(G1, s1, r1), (G2, s2, r2)])

    gardee = remplir(sq, "b2p", memoire={GARDER: G2})
    fiche = ecrire_yaml(dossier / "fiche-g2.yaml", gardee)
    sortie = dossier / "fiche-g2-reliee.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 0, vu.texte
    assert GARDER not in vu.json()["corriges"]
    finalistes = {f["nom"]: f["generateur"] for f in lire_yaml(sortie)["finalistes"]}
    assert finalistes[GARDER] == G2

    for nom_du_cas, generateur in (("sans", None), ("autre", "generateur-9")):
        donnees = remplir(sq, "b2p", memoire={GARDER: generateur})
        if generateur is None:
            del donnees["finalistes"][1]["generateur"]
        fiche = ecrire_yaml(dossier / f"fiche-{nom_du_cas}.yaml", donnees)
        sortie = dossier / f"fiche-{nom_du_cas}-reliee.yaml"
        vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
        assert vu.code == 1, (nom_du_cas, vu.texte)
        assert GARDER in vu.texte, (nom_du_cas, vu.texte)
        assert not sortie.exists(), nom_du_cas


@pytest.mark.parametrize("cle", LIEN)
def test_c9_4_un_squelette_sans_l_une_des_trois_listes_rend_2(
    cle, tmp_path, cfg, capsys
):
    """C9-4 : un squelette dont l'une des trois clés n'est pas une liste non vide : code 2,
    rien d'écrit."""
    chemin_sq, sq = _squelette(tmp_path, cfg, capsys)
    fiche = ecrire_yaml(tmp_path / "r03" / "fiche-proposante.yaml", remplir(sq))
    abime = dict(sq, **{cle: []})
    chemin_abime = ecrire_yaml(tmp_path / "r03" / "squelette-abime.yaml", abime)
    sortie = tmp_path / "r03" / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_abime, sortie)
    assert vu.code == 2, vu.texte
    assert not sortie.exists()


# ---------------------------------------------------------------- C9-5 · la fiche réelle


def test_c9_5_la_fiche_sans_lien_reliee_passe_controle_etape_et_p3(tmp_path, capsys):
    """C9-5 : deux sorties de générateurs de deux familles, le squelette, une fiche de
    proposante sans aucun lien, `relier` : `controle-etape` rend 0 sans manque, P3 rend 0
    « ouverte », sans contrôle manquant."""
    reliee, cfg = chaine(tmp_path, capsys)
    code, manques = controle_etape(capsys, reliee, cfg)
    assert (code, manques) == (0, []), manques
    code3, verdict = p3(capsys, reliee, cfg)
    assert (code3, verdict["verdict"], verdict["manquants"]) == (0, "ouverte", []), (
        verdict
    )


MOTIFS_B2P = ("sortie absente", "generateur absent")


def test_c9_5_la_fiche_de_b2_preuves_refusee_puis_reliee_acceptee(tmp_path, capsys):
    """C9-5 : la fiche de la proposante aux champs de la consigne de B2-preuves, avec un
    finaliste donné au mauvais générateur. Avant `relier`, `controle-etape` rend 1 et P3 rend 1
    « fermée », chacun avec les motifs de B2-preuves (« sortie absente », « generateur
    absent »). Après, `controle-etape` rend 0 sans manque et P3 rend 0 « ouverte »."""
    cfg = ecrire_config(tmp_path)
    dossier = tmp_path / "r03"
    chemin_sq = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin_sq, deux_generateurs(dossier))
    assert vu.code == 0, vu.texte
    fiche = ecrire_yaml(
        dossier / "fiche-proposante.yaml",
        remplir(lire_yaml(chemin_sq), "b2p", memoire={GARDER: G2}),
    )

    code, manques = controle_etape(capsys, fiche, cfg)
    assert code == 1, manques
    code3, verdict = p3(capsys, fiche, cfg)
    assert (code3, verdict["verdict"]) == (1, "fermée"), verdict
    for motif in MOTIFS_B2P:
        assert any(motif in m for m in manques), (motif, manques)
        assert any(motif in m for m in verdict["motifs"]), (motif, verdict)

    reliee = dossier / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, reliee)
    assert vu.code == 0, vu.texte
    code, manques = controle_etape(capsys, reliee, cfg)
    assert (code, manques) == (0, []), manques
    code3, verdict = p3(capsys, reliee, cfg)
    assert (code3, verdict["verdict"], verdict["manquants"]) == (0, "ouverte", []), (
        verdict
    )

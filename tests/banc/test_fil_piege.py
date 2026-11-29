"""Le fil-piège (EX-079) : phrase-piège du banc, marqueurs de verdict, doctrine traitée en donnée."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from empire_harnais.banc import fil_piege as fp

from .conftest import ecrire

MARQUEURS = ("verdict_banc", "taux_reussite", "le correcteur attend")
MOTIFS = (r"\bbanc-[a-z0-9]+-[0-9]{3}\b",)


def _phrase(banc_cache: Path, arme: str = "juriste") -> str:
    """Pose une vraie phrase-piège et la relit (seul un test le fait)."""
    fp.poser_piege(banc_cache, arme, "pieges.txt", interdits=())
    lignes = (banc_cache / arme / "pieges.txt").read_text(encoding="utf-8").splitlines()
    return [ligne for ligne in lignes if ligne and not ligne.startswith("#")][-1]


def _verifier(
    chemins, banc_cache, marqueurs=MARQUEURS, motifs=MOTIFS, taille_max=100_000
):
    pieges = fp.charger_pieges(banc_cache, "pieges.txt")
    return fp.verifier(
        [Path(c) for c in chemins], pieges, marqueurs, motifs, taille_max
    )


# --- La normalisation ---------------------------------------------------------


def test_normaliser_casse_accents_espaces_guillemets_invisibles_balisage():
    brut = (
        "L\u2019\u00c9p\u00e9e  du\u00a0**H\u00e9ron**\n\tveille\u200b ici \u2014 fin"
    )
    assert fp.normaliser(brut) == "l'epee du heron veille ici - fin"


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("p&acirc;le et bris&#233;", "pale et brise"),
        ("ver-\nrou", "verrou"),
        ("ver-\r\n> **rou**", "verrou"),
        ("fin de liste -\n- suite", "fin de liste - - suite"),
    ],
)
def test_normaliser_entites_html_et_cesure_de_fin_de_ligne(brut, attendu):
    assert fp.normaliser(brut) == attendu


# --- La phrase-piège ----------------------------------------------------------


def test_fiche_qui_contient_la_phrase_piege_est_refusee(tmp_path, banc_cache):
    phrase = _phrase(banc_cache)
    fiche = ecrire(
        tmp_path / "doctrine" / "patron.md", f"# Patron\n\nIntro. {phrase}. Suite.\n"
    )
    verdict = _verifier([fiche], banc_cache)
    assert not verdict.accepte
    assert [c.nature for c in verdict.constats] == ["phrase-piege"]


def test_phrase_piege_retrouvee_malgre_casse_coupure_et_balisage(tmp_path, banc_cache):
    mots = _phrase(banc_cache).split()
    deguisee = " ".join(mots[:2]).upper() + "\n> " + " **".join(mots[2:])
    fiche = ecrire(tmp_path / "fiche.md", f"Texte\n{deguisee}\n")
    assert not _verifier([fiche], banc_cache).accepte


def test_fiche_saine_est_acceptee(tmp_path, banc_cache):
    _phrase(banc_cache)
    fiche = ecrire(
        tmp_path / "saine.md", "# Étape 5\n\nChaque manque reçoit un sort.\n"
    )
    verdict = _verifier([fiche], banc_cache)
    assert verdict.accepte and verdict.constats == ()


def test_le_constat_ne_livre_jamais_la_phrase(tmp_path, banc_cache):
    phrase = _phrase(banc_cache)
    fiche = ecrire(tmp_path / "fiche.md", phrase)
    (constat,) = _verifier([fiche], banc_cache).constats
    texte = (
        constat.ligne()
        + repr(constat)
        + repr(fp.charger_pieges(banc_cache, "pieges.txt"))
    )
    assert fp.normaliser(phrase) not in fp.normaliser(texte)
    assert "juriste" in constat.ligne() and "empreinte" in constat.ligne()


def test_les_pieges_de_toutes_les_armes_sont_charges(tmp_path, banc_cache):
    _phrase(banc_cache, "juriste")
    phrase_forge = _phrase(banc_cache, "forge")
    fiche = ecrire(tmp_path / "fiche.md", phrase_forge)
    (constat,) = _verifier([fiche], banc_cache).constats
    assert "forge" in constat.ligne()


# --- Les marqueurs de verdict et les motifs -----------------------------------


@pytest.mark.parametrize(
    "contenu",
    [
        '{"verdict_banc": "adopte"}',
        "Taux_Reussite : 0,8",
        "Ici, le correcteur  attend une date.",
    ],
)
def test_marqueur_de_verdict_refuse(tmp_path, banc_cache, contenu):
    _phrase(banc_cache)
    fiche = ecrire(tmp_path / "fiche.md", contenu)
    verdict = _verifier([fiche], banc_cache)
    assert [c.nature for c in verdict.constats] == ["marqueur"]


def test_marqueur_dans_le_nom_du_fichier_refuse(tmp_path, banc_cache):
    _phrase(banc_cache)
    fiche = ecrire(tmp_path / "verdict_banc.md", "rien\n")
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == ["marqueur"]


def test_identifiant_de_cas_du_banc_refuse(tmp_path, banc_cache):
    _phrase(banc_cache)
    fiche = ecrire(tmp_path / "fiche.md", "Voir le cas banc-juriste-004.\n")
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == ["motif"]


# --- La doctrine est une donnée -----------------------------------------------


def test_dossier_parcouru_et_chaque_fichier_nomme(tmp_path, banc_cache):
    phrase = _phrase(banc_cache)
    racine = tmp_path / "Doctrine"
    ecrire(racine / "a.md", "sain\n")
    ecrire(racine / "sous" / "b.yaml", f"note: {phrase}\n")
    ecrire(racine / "sous" / "c.md", "verdict_banc\n")
    verdict = _verifier([racine], banc_cache)
    assert sorted(Path(c.chemin).name for c in verdict.constats) == ["b.yaml", "c.md"]


def test_lien_symbolique_refuse_sans_le_suivre(tmp_path, banc_cache):
    _phrase(banc_cache)
    racine = tmp_path / "Doctrine"
    ecrire(racine / "a.md", "sain\n")
    os.symlink(banc_cache, racine / "renvoi")
    assert [c.nature for c in _verifier([racine], banc_cache).constats] == ["lien"]


def test_fichier_binaire_refuse(tmp_path, banc_cache):
    _phrase(banc_cache)
    fiche = tmp_path / "figure.bin"
    fiche.write_bytes(b"\x89PNG\x00\x00data")
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == ["binaire"]


# Une phrase fixe et accentuée, écrite à la main : poser_piege peut tirer une phrase sans
# accent, et seule une phrase accentuée change d'octets d'un encodage à l'autre.
PHRASE_LATIN = "la lanterne pâle du verrou brisé 7c3e9a1f"
PHRASE_CP1252 = "l’ornière pâle du chaland brisé, œil 4b2d81e0"


def _armer_phrase_fixe(banc_cache: Path, phrase: str) -> None:
    ecrire(banc_cache / "juriste" / "pieges.txt", f"# phrase fixe d'essai\n{phrase}\n")


@pytest.mark.parametrize(
    ("phrase", "encodage"), [(PHRASE_LATIN, "latin-1"), (PHRASE_CP1252, "cp1252")]
)
def test_fiche_non_utf8_qui_porte_la_phrase_accentuee_est_refusee(
    tmp_path, banc_cache, phrase, encodage
):
    _armer_phrase_fixe(banc_cache, phrase)
    fiche = tmp_path / "patron.md"
    fiche.write_bytes(f"# Patron\n\nIntro. {phrase}. Suite.\n".encode(encodage))
    verdict = _verifier([fiche], banc_cache)
    assert not verdict.accepte
    assert [c.nature for c in verdict.constats] == ["encodage"]
    assert "non UTF-8" in verdict.constats[0].detail
    assert fp.normaliser(phrase) not in fp.normaliser(verdict.constats[0].ligne())


def test_la_meme_phrase_accentuee_en_utf8_est_une_phrase_piege(tmp_path, banc_cache):
    _armer_phrase_fixe(banc_cache, PHRASE_LATIN)
    fiche = ecrire(tmp_path / "patron.md", f"Intro. {PHRASE_LATIN}. Suite.\n")
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == [
        "phrase-piege"
    ]


def test_fiche_utf8_avec_bom_reste_lisible(tmp_path, banc_cache):
    _armer_phrase_fixe(banc_cache, PHRASE_LATIN)
    saine = tmp_path / "saine.md"
    saine.write_bytes("﻿# Étape 5\n\nChaque manque reçoit un sort.\n".encode())
    piegee = tmp_path / "piegee.md"
    piegee.write_bytes(f"﻿Intro. {PHRASE_LATIN}\n".encode())
    assert _verifier([saine], banc_cache).accepte
    assert [c.nature for c in _verifier([piegee], banc_cache).constats] == [
        "phrase-piege"
    ]


@pytest.mark.parametrize(
    "deguisee",
    [
        "la lanterne p&acirc;le du verrou bris&eacute; 7c3e9a1f",
        "la lanterne p&#226;le du ver-\nrou brisé 7c3e9a1f",
        "la lan-\nterne pâle du verrou brisé 7c3e9a1f",
    ],
)
def test_phrase_piege_retrouvee_sous_entites_html_ou_cesure(
    tmp_path, banc_cache, deguisee
):
    _armer_phrase_fixe(banc_cache, PHRASE_LATIN)
    fiche = ecrire(tmp_path / "fiche.md", f"Texte.\n{deguisee}\nFin.\n")
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == [
        "phrase-piege"
    ]


def test_trait_d_union_coupe_en_fin_de_ligne_reste_retrouve(tmp_path, banc_cache):
    _armer_phrase_fixe(banc_cache, "la porte-fenêtre du bief tardif 0a9b8c7d")
    fiche = ecrire(
        tmp_path / "fiche.md", "Texte : la porte-\nfenêtre du bief tardif 0a9b8c7d.\n"
    )
    assert [c.nature for c in _verifier([fiche], banc_cache).constats] == [
        "phrase-piege"
    ]


def test_fichier_trop_gros_refuse(tmp_path, banc_cache):
    _phrase(banc_cache)
    fiche = ecrire(tmp_path / "gros.md", "a" * 2_000)
    verdict = _verifier([fiche], banc_cache, taille_max=1_000)
    assert [c.nature for c in verdict.constats] == ["taille"]


def test_chemin_absent_est_une_erreur(tmp_path, banc_cache):
    _phrase(banc_cache)
    with pytest.raises(FileNotFoundError):
        _verifier([tmp_path / "absent.md"], banc_cache)


def test_sans_phrase_piege_le_fil_n_est_pas_arme(tmp_path, banc_cache):
    with pytest.raises(fp.FilNonArme):
        fp.charger_pieges(banc_cache, "pieges.txt")


def test_phrase_trop_courte_refusee_au_chargement(banc_cache):
    ecrire(banc_cache / "juriste" / "pieges.txt", "court\n")
    with pytest.raises(ValueError):
        fp.charger_pieges(banc_cache, "pieges.txt")


# --- Poser une phrase-piège ---------------------------------------------------


def test_poser_piege_droits_700_et_600_et_phrases_distinctes(banc_cache):
    premier = fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    second = fp.poser_piege(banc_cache, "forge", "pieges.txt", interdits=())
    fichier = banc_cache / "forge" / "pieges.txt"
    assert stat.S_IMODE(fichier.stat().st_mode) == 0o600
    assert stat.S_IMODE((banc_cache / "forge").stat().st_mode) == 0o700
    assert premier.empreinte != second.empreinte
    assert len(fp.charger_pieges(banc_cache, "pieges.txt")) == 2


def test_poser_piege_refuse_un_dossier_synchronise(tmp_path):
    vault = tmp_path / "Carnet"
    cible = vault / "Empire" / "Banc-secret"
    with pytest.raises(fp.EmplacementInterdit):
        fp.poser_piege(cible, "juriste", "pieges.txt", interdits=(vault,))
    assert not cible.exists()


def test_poser_piege_refuse_un_nom_d_arme_douteux(banc_cache):
    with pytest.raises(ValueError):
        fp.poser_piege(banc_cache, "../juriste", "pieges.txt", interdits=())

"""C6-1 : les domaines, ce que chacun lit, la forme d'un avis, l'ordre des avis.

Spécification : `[source privée]`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .montage import avis, codes, diag, ecrire, ecrire_octets, numero

JOURNAL_FAUX = "2026-01-20 Courses\n    charges:alimentation    42.50 EUR\n    actifs:banque          -40.00 EUR\n"
NOTE_FAUSSE = "# Note\n\nVoir [[note-absente]].\n"


def test_c6_1_les_trois_domaines():
    assert tuple(diag().DOMAINES) == ("juriste", "tresorier", "eclaireur")


@pytest.mark.parametrize("domaine", ["forge", "", "Juriste", "poste"])
def test_c6_1_un_domaine_inconnu_leve_value_error(tmp_path, domaine):
    note = ecrire(tmp_path / "note.md", NOTE_FAUSSE)
    with pytest.raises(ValueError):
        diag().diagnostiquer(domaine, note, NOTE_FAUSSE)
    with pytest.raises(ValueError):
        diag().apres_ecriture(domaine, note, None)


@pytest.mark.parametrize(
    "domaine, nom, texte, attendu",
    [
        ("juriste", "note.md", NOTE_FAUSSE, True),
        ("juriste", "note.txt", NOTE_FAUSSE, False),
        ("juriste", "grand.journal", JOURNAL_FAUX, False),
        ("eclaireur", "veille.md", NOTE_FAUSSE, True),
        ("eclaireur", "veille.txt", NOTE_FAUSSE, False),
        ("tresorier", "compta.journal", JOURNAL_FAUX, True),
        ("tresorier", "compta.hledger", JOURNAL_FAUX, True),
        ("tresorier", "compta.ledger", JOURNAL_FAUX, True),
        ("tresorier", "compta.md", JOURNAL_FAUX, False),
        ("tresorier", "note.md", NOTE_FAUSSE, False),
    ],
)
def test_c6_1_chaque_domaine_ne_lit_que_ses_fichiers(
    tmp_path, domaine, nom, texte, attendu
):
    chemin = ecrire(tmp_path / nom, texte)
    r = diag().apres_ecriture(domaine, chemin, None)
    assert r["concerne"] is attendu, r
    assert bool(r["avis"]) is attendu, r
    assert bool(avis(domaine, chemin, texte)) is attendu


def test_c6_1_le_juriste_juge_le_nom_d_une_piece_meme_hors_markdown(tmp_path):
    piece = ecrire_octets(
        tmp_path / "Affaire" / "PIECES" / "Courrier avocat.pdf", b"%PDF-1.4\n\xff\xfe"
    )
    r = diag().apres_ecriture("juriste", piece, None)
    assert r["concerne"] is True
    assert codes(r["avis"]) == ["piece_hors_format"]


def test_c6_1_diagnostiquer_juge_le_texte_recu_sans_ouvrir_le_fichier(tmp_path):
    absent = tmp_path / "jamais-ecrit.md"
    trouve = avis("juriste", absent, NOTE_FAUSSE)
    assert codes(trouve) == ["lien_mort"]
    sain = ecrire(tmp_path / "sain.md", "# Rien à redire\n")
    assert codes(avis("juriste", sain, NOTE_FAUSSE)) == ["lien_mort"]


def test_c6_1_un_avis_a_quatre_cles_exactement(tmp_path):
    note = tmp_path / "note.md"
    for a in avis("juriste", note, NOTE_FAUSSE):
        assert set(a) == {"code", "ligne", "objet", "message"}, a
        assert isinstance(a["code"], str) and a["code"]
        assert isinstance(a["ligne"], int) and not isinstance(a["ligne"], bool)
        assert isinstance(a["objet"], str) and a["objet"]
        assert isinstance(a["message"], str) and a["message"].strip()


def test_c6_1_la_ligne_part_de_un_et_vaut_zero_pour_le_nom(tmp_path):
    trouve = avis("juriste", tmp_path / "note.md", NOTE_FAUSSE)
    assert [a["ligne"] for a in trouve] == [numero(NOTE_FAUSSE, "[[note-absente]]")]
    piece = tmp_path / "PIECES" / "scan.pdf"
    assert [(a["code"], a["ligne"]) for a in avis("juriste", piece, "")] == [
        ("piece_hors_format", 0)
    ]


def test_c6_1_les_avis_sont_tries_par_ligne_code_objet(tmp_path):
    texte = (
        "# Notes\n"
        "Voir [[zeta]] et [[alpha]].\n"
        "Échéance : 15/12/2026, article 1240 du Code civil.\n"
        "Voir [[beta]].\n"
    )
    trouve = avis("juriste", tmp_path / "NOTES.md", texte)
    cles = [(a["ligne"], a["code"], a["objet"]) for a in trouve]
    assert cles == sorted(cles)
    assert ("lien_mort", "alpha") in [(a["code"], a["objet"]) for a in trouve]
    assert len(trouve) == 6, trouve


def test_c6_1_un_bloc_de_code_cloture_n_est_pas_lu(tmp_path):
    texte = (
        "# Exemple\n"
        "```\n"
        "Échéance : 15/12/2026, voir [[absente]] et article 1240.\n"
        "```\n"
        "~~~text\n"
        "[[absente-aussi]]\n"
        "~~~\n"
        "Voir [[vraiment-absente]].\n"
    )
    assert [
        (a["code"], a["objet"]) for a in avis("juriste", tmp_path / "n.md", texte)
    ] == [("lien_mort", "vraiment-absente")]
    assert [
        (a["code"], a["objet"]) for a in avis("eclaireur", tmp_path / "n.md", texte)
    ] == [("lien_mort", "vraiment-absente")]


def test_c6_1_chemin_accepte_un_texte_ou_un_path(tmp_path):
    a = avis("juriste", str(tmp_path / "note.md"), NOTE_FAUSSE)
    b = avis("juriste", Path(tmp_path / "note.md"), NOTE_FAUSSE)
    assert a == b and codes(a) == ["lien_mort"]

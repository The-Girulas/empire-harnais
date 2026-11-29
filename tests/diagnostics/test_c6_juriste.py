"""C6-2 à C6-6 : le Juriste, les dates, les citations, la chronologie, les pièces, les liens.

Spécification : `[source privée]`. Les écarts viennent de la fiche
d'arme du Juriste (`[source privée]`).
"""

from __future__ import annotations

import pytest

from .montage import avis, codes, ecrire, numero

URL = "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000032041571"
CONSULTE = "consulté le 2026-11-16"


def paires(liste):
    return [(a["code"], a["objet"]) for a in liste]


# ---------------------------------------------------------------- C6-2, les dates


@pytest.mark.parametrize(
    "ligne, date",
    [
        ("Échéance : 15/12/2026, réponse au cabinet.", "15/12/2026"),
        ("echeance du recours le 15.12.2026", "15.12.2026"),
        ("Date limite : 5-1-2027.", "5-1-2027"),
        ("Délai de réponse : 15 décembre 2026.", "15 décembre 2026"),
        ("Le délai court jusqu'au 1er mars 2027.", "1er mars 2027"),
        ("Au plus tard le 3 fevrier.", "3 fevrier"),
        ("DELAI : 15/12/26", "15/12/26"),
    ],
)
def test_c6_2_une_date_d_echeance_hors_format_est_signalee(tmp_path, ligne, date):
    texte = f"# Affaire\n\n{ligne}\n"
    trouve = avis("juriste", tmp_path / "DOSSIER.md", texte)
    assert paires(trouve) == [("date_hors_format", date)]
    assert trouve[0]["ligne"] == 3


def test_c6_2_une_date_d_echeance_au_format_est_muette(tmp_path):
    texte = "Échéance : 2026-12-15.\nDélai : 2027-03-01, au plus tard.\n"
    assert avis("juriste", tmp_path / "REGISTRE.md", texte) == []


def test_c6_2_hors_d_une_ligne_d_echeance_une_autre_forme_est_muette(tmp_path):
    texte = (
        "Audience tenue le 12 mars 2020.\n"
        "Courrier reçu le 15/12/2026.\n"
        f"Cass. soc., 12 mars 2020, n° 18-12.345, {URL}, {CONSULTE}.\n"
    )
    assert avis("juriste", tmp_path / "NOTES-STRATEGIE.md", texte) == []


@pytest.mark.parametrize(
    "date", ["2026-02-30", "2026-13-01", "2025-02-29", "2026-04-31"]
)
def test_c6_2_une_date_iso_impossible_est_signalee_sur_toute_ligne(tmp_path, date):
    texte = f"# Notes\nRendez-vous le {date} au cabinet.\n"
    trouve = avis("juriste", tmp_path / "NOTES.md", texte)
    assert paires(trouve) == [("date_impossible", date)]
    assert trouve[0]["ligne"] == 2


def test_c6_2_une_date_iso_qui_existe_est_muette(tmp_path):
    texte = "Le 2024-02-29, puis le 2026-12-31.\n"
    assert avis("juriste", tmp_path / "NOTES.md", texte) == []


# ---------------------------------------------------------------- C6-3, les citations


@pytest.mark.parametrize(
    "fragment, objet",
    [
        ("l'article 1240 du Code civil", "article 1240"),
        ("l'art. L. 1234-5 du Code du travail", "art. L. 1234-5"),
        ("l'Article R4127-1 du CSP", "Article R4127-1"),
        ("Cass. soc., 12 mars 2020, n° 18-12.345", "n° 18-12.345"),
        ("ECLI:FR:CCASS:2020:SO00321", "ECLI:FR:CCASS:2020:SO00321"),
    ],
)
def test_c6_3_une_citation_sans_adresse_ni_consultation_donne_deux_avis(
    tmp_path, fragment, objet
):
    texte = f"# Notes\n\nSelon {fragment}, la demande tient.\n"
    trouve = avis("juriste", tmp_path / "NOTES-STRATEGIE.md", texte)
    assert paires(trouve) == [
        ("citation_sans_adresse", objet),
        ("citation_sans_consultation", objet),
    ]
    assert {a["ligne"] for a in trouve} == {3}


def test_c6_3_les_blancs_de_l_objet_sont_reduits_a_un(tmp_path):
    texte = f"Selon l'art.   L.  1234-5, voir {URL}.\n"
    trouve = avis("juriste", tmp_path / "NOTES.md", texte)
    assert paires(trouve) == [("citation_sans_consultation", "art. L. 1234-5")]


def test_c6_3_une_citation_avec_adresse_sans_consultation(tmp_path):
    texte = f"- Article 1240 du Code civil, {URL}\n"
    assert paires(avis("juriste", tmp_path / "NOTES.md", texte)) == [
        ("citation_sans_consultation", "Article 1240")
    ]


def test_c6_3_une_citation_avec_consultation_sans_adresse(tmp_path):
    texte = f"- Article 1240 du Code civil, {CONSULTE}\n"
    assert paires(avis("juriste", tmp_path / "NOTES.md", texte)) == [
        ("citation_sans_adresse", "Article 1240")
    ]


@pytest.mark.parametrize(
    "consultation",
    ["consulté le 2026-11-16", "Consultée le 2026-11-16", "consulte le 2026-11-16"],
)
def test_c6_3_une_citation_complete_est_muette(tmp_path, consultation):
    texte = f"- Article 1240 du Code civil, {URL}, {consultation}.\n"
    assert avis("juriste", tmp_path / "NOTES.md", texte) == []


def test_c6_3_chaque_citation_de_la_ligne_a_son_avis(tmp_path):
    texte = f"Les articles cités : article 1240 et article 1241, {URL}.\n"
    assert paires(avis("juriste", tmp_path / "NOTES.md", texte)) == [
        ("citation_sans_consultation", "article 1240"),
        ("citation_sans_consultation", "article 1241"),
    ]


def test_c6_3_une_adresse_sur_une_autre_ligne_ne_compte_pas(tmp_path):
    texte = f"Selon l'article 1240 du Code civil :\n{URL}, {CONSULTE}.\n"
    trouve = avis("juriste", tmp_path / "NOTES.md", texte)
    assert paires(trouve) == [
        ("citation_sans_adresse", "article 1240"),
        ("citation_sans_consultation", "article 1240"),
    ]
    assert {a["ligne"] for a in trouve} == {1}


def test_c6_3_un_mot_article_sans_numero_n_est_pas_une_citation(tmp_path):
    texte = (
        "Cet article de presse ne cite aucun texte.\nL'article premier reste à lire.\n"
    )
    assert avis("juriste", tmp_path / "NOTES.md", texte) == []


# ---------------------------------------------------------------- C6-4, la chronologie


def test_c6_4_une_entree_sans_source_est_signalee(tmp_path):
    entree = "- 2026-03-01 : mise en demeure reçue."
    texte = f"# Chronologie\n\n{entree}\n- 2026-03-05 : réponse du cabinet (source : pièce 3).\n"
    trouve = avis("juriste", tmp_path / "Affaire" / "CHRONOLOGIE.md", texte)
    assert paires(trouve) == [("chronologie_sans_source", entree)]
    assert trouve[0]["ligne"] == 3


@pytest.mark.parametrize(
    "entree",
    [
        "- 2026-03-05 : réponse du cabinet (source : pièce 3).",
        "* 2026-03-05 réponse du cabinet, Source: parole du Monarque, Bot Chat.",
        "+ 2026-03-05 réponse du cabinet, SOURCE : courriel du 2026-03-05.",
        "- 2026-03-05 réponse du cabinet, voir [[2026-03-05-courrier-cabinet-reponse]].",
        "| 2026-03-05 | réponse du cabinet | source : pièce 3 |",
    ],
)
def test_c6_4_une_entree_sourcee_est_muette(tmp_path, entree):
    affaire = tmp_path / "Affaire"
    ecrire(affaire / "PIECES" / "2026-03-05-courrier-cabinet-reponse.md", "x\n")
    texte = f"# Chronologie\n\n{entree}\n"
    assert avis("juriste", affaire / "CHRONOLOGIE.md", texte, racine=affaire) == []


def test_c6_4_une_ligne_de_tableau_sans_source_est_signalee(tmp_path):
    texte = (
        "| Date | Fait | Source |\n"
        "| --- | --- | --- |\n"
        "| 2026-03-01 | mise en demeure reçue | |\n"
    )
    trouve = avis("juriste", tmp_path / "CHRONOLOGIE.md", texte)
    assert paires(trouve) == [
        ("chronologie_sans_source", "| 2026-03-01 | mise en demeure reçue | |")
    ]
    assert trouve[0]["ligne"] == 3


def test_c6_4_hors_de_chronologie_md_aucune_entree_n_est_jugee(tmp_path):
    texte = "- 2026-03-01 : mise en demeure reçue.\n"
    assert avis("juriste", tmp_path / "DOSSIER.md", texte) == []
    assert avis("juriste", tmp_path / "chronologie.md", texte) == []


def test_c6_4_un_texte_libre_n_est_pas_une_entree(tmp_path):
    texte = "# Chronologie\n\nLes faits, du plus ancien au plus récent.\n- Contexte général.\n"
    assert avis("juriste", tmp_path / "CHRONOLOGIE.md", texte) == []


# ---------------------------------------------------------------- C6-5, le nom d'une pièce


@pytest.mark.parametrize(
    "nom",
    [
        "Courrier avocat.pdf",
        "2026-03-01-courrier.pdf",
        "2026-02-30-courrier-avocat.pdf",
        "2026-3-1-courrier-avocat.pdf",
        "2026-03-01-Courrier-Avocat.pdf",
        "2026-03-01-courrier-avocat",
        "2026-03-01_courrier_avocat.pdf",
        "courrier-avocat-2026-03-01.pdf",
    ],
)
def test_c6_5_une_piece_hors_format_est_signalee(tmp_path, nom):
    piece = tmp_path / "Juridique" / "Affaire" / "PIECES" / nom
    trouve = avis("juriste", piece, "")
    assert [(a["code"], a["ligne"], a["objet"]) for a in trouve] == [
        ("piece_hors_format", 0, nom)
    ]


@pytest.mark.parametrize(
    "nom",
    [
        "2026-03-01-courrier-mise-en-demeure.pdf",
        "2026-03-01-jugement-tj-paris.pdf",
        "2026-03-01-requête-référé.md",
        "2026-12-31-releve-2026.png",
    ],
)
def test_c6_5_une_piece_au_format_est_muette(tmp_path, nom):
    piece = tmp_path / "Affaire" / "PIECES" / nom
    assert avis("juriste", piece, "") == []


def test_c6_5_le_dossier_doit_s_appeler_exactement_pieces(tmp_path):
    assert avis("juriste", tmp_path / "Pieces" / "scan.pdf", "") == []
    assert avis("juriste", tmp_path / "PIECES-old" / "scan.pdf", "") == []
    assert codes(avis("juriste", tmp_path / "PIECES" / "lot" / "scan.pdf", "")) == [
        "piece_hors_format"
    ]


def test_c6_5_une_piece_markdown_juge_aussi_son_texte(tmp_path):
    piece = tmp_path / "PIECES" / "projet.md"
    texte = "Échéance : 15/12/2026.\n"
    assert paires(avis("juriste", piece, texte)) == [
        ("piece_hors_format", "projet.md"),
        ("date_hors_format", "15/12/2026"),
    ]


# ---------------------------------------------------------------- C6-6, les liens vers une note


def test_c6_6_un_lien_vers_une_note_absente_est_signale(tmp_path):
    texte = "# Dossier\n\nVoir [[NOTES-STRATEGIE]] et [[QUESTIONS]].\n"
    ecrire(tmp_path / "NOTES-STRATEGIE.md", "x\n")
    trouve = avis("juriste", tmp_path / "DOSSIER.md", texte, racine=tmp_path)
    assert paires(trouve) == [("lien_mort", "QUESTIONS")]
    assert trouve[0]["ligne"] == numero(texte, "[[QUESTIONS]]")


@pytest.mark.parametrize(
    "lien",
    [
        "[[chronologie-affaire]]",
        "[[chronologie-affaire|la chronologie]]",
        "[[chronologie-affaire#2026]]",
        "[[chronologie-affaire#2026|la chronologie]]",
        "![[chronologie-affaire]]",
        "[[ chronologie-affaire ]]",
        "[[Affaire/chronologie-affaire]]",
        "[[Affaire/chronologie-affaire.md]]",
        "[[chronologie-affaire.md]]",
        "[[2026-03-01-scan-lettre.pdf]]",
        "[[#Les faits]]",
    ],
)
def test_c6_6_les_formes_d_un_lien_trouve(tmp_path, lien):
    racine = tmp_path / "Juridique"
    ecrire(racine / "Affaire" / "chronologie-affaire.md", "x\n")
    ecrire(racine / "Affaire" / "PIECES" / "2026-03-01-scan-lettre.pdf", "x\n")
    texte = f"Voir {lien}.\n"
    assert avis("juriste", racine / "Autre" / "DOSSIER.md", texte, racine=racine) == []


def test_c6_6_la_racine_par_defaut_est_le_dossier_du_fichier(tmp_path):
    ecrire(tmp_path / "Affaire" / "voisine.md", "x\n")
    ecrire(tmp_path / "ailleurs.md", "x\n")
    texte = "Voir [[voisine]] et [[ailleurs]].\n"
    assert paires(avis("juriste", tmp_path / "Affaire" / "DOSSIER.md", texte)) == [
        ("lien_mort", "ailleurs")
    ]


def test_c6_6_le_parcours_n_entre_pas_dans_un_dossier_cache(tmp_path):
    ecrire(tmp_path / ".obsidian" / "cachee.md", "x\n")
    ecrire(tmp_path / "visible" / "trouvee.md", "x\n")
    texte = "Voir [[cachee]] et [[trouvee]].\n"
    assert paires(avis("juriste", tmp_path / "DOSSIER.md", texte, racine=tmp_path)) == [
        ("lien_mort", "cachee")
    ]


def test_c6_6_un_dossier_du_meme_nom_ne_suffit_pas(tmp_path):
    (tmp_path / "Affaire").mkdir()
    texte = "Voir [[Affaire]].\n"
    assert paires(avis("juriste", tmp_path / "DOSSIER.md", texte, racine=tmp_path)) == [
        ("lien_mort", "Affaire")
    ]

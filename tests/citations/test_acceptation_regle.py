"""Tests d'acceptation de C5, critères C5-3 et C5-4 : la règle du mot pour mot.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). La règle est celle de `quote_in_evidence`
de la skill native `grounded-citations` (`scripts/sources.py:232-263`), précédée de la forme
NFC d'Unicode.
"""

from __future__ import annotations

import unicodedata

import pytest

from .montage import (
    CHAUDIERE,
    CITATION_ABSENTE,
    CITATION_ENTRETIEN,
    NBSP,
    NNBSP,
    ecrire,
    fait,
    module,
    raisons,
    registre,
    verifier,
)

REVISEE = "La chaudière a été révisée le 3 octobre 2026"

# (citation, texte de la source) : la citation y est.
DANS = {
    "passage exact": (
        "Le prochain entretien est prévu en octobre 2027.",
        CHAUDIERE,
    ),
    "retour à la ligne et blancs": (
        REVISEE,
        "La chaudière a été révisée\n   le 3 octobre\t2026, sans souci.",
    ),
    "casse repliée": ("LA CHAUDIÈRE A ÉTÉ RÉVISÉE", REVISEE),
    "gras et italique dans la source": (
        REVISEE,
        "La chaudière a été **révisée** le _3 octobre_ 2026.",
    ),
    "lien dans la source": (
        "par l’entreprise Durand Chauffage, contrat",
        "par l’entreprise [Durand Chauffage](https://exemple.org/durand), contrat 4512",
    ),
    "marques dans la citation": ("La chaudière a été *révisée*", REVISEE),
    "espaces insécables": (
        "Le loyer passe à 812 euros au 1er janvier",
        f"Le loyer passe à 812{NBSP}euros au 1er{NNBSP}janvier 2027.",
    ),
    "forme décomposée contre composée": (
        REVISEE,
        unicodedata.normalize("NFD", REVISEE + " par un technicien."),
    ),
    "échappement Markdown": (
        "Le taux est de 5% par an",
        "Le taux est de 5\\% par an, révisable.",
    ),
}

# (citation, texte de la source) : la citation n'y est pas.
HORS = {
    "un mot changé": ("La chaudière a été remplacée le 3 octobre 2026", REVISEE),
    "un mot ajouté": ("La chaudière a bien été révisée", REVISEE),
    "un mot retiré": ("La chaudière été révisée le 3 octobre", REVISEE),
    "un ordre changé": ("La chaudière révisée a été le 3 octobre", REVISEE),
    "un chiffre changé": ("révisée le 4 octobre 2026", REVISEE),
    "un accent retiré": ("La chaudiere a ete revisee", REVISEE),
    "une apostrophe droite pour une typographique": (
        "par l'entreprise Durand Chauffage",
        "par l’entreprise Durand Chauffage.",
    ),
    "des guillemets droits pour des chevrons": (
        '"pression basse, à surveiller"',
        "Le technicien a noté : « pression basse, à surveiller ».",
    ),
    "un passage qui déborde la source": (
        "Le prochain entretien est prévu en octobre 2027 et 2028",
        "Le prochain entretien est prévu en octobre 2027.",
    ),
}


# ---------------------------------------------------------------- C5-3


@pytest.mark.parametrize("cas", sorted(DANS))
def test_c5_3_ce_qui_est_dans_la_source(cas):
    citation, texte = DANS[cas]
    assert module().citation_dans(citation, texte) is True, cas


@pytest.mark.parametrize("cas", sorted(HORS))
def test_c5_3_ce_qui_n_y_est_pas(cas):
    citation, texte = HORS[cas]
    assert module().citation_dans(citation, texte) is False, cas


def test_c5_3_une_cle_vide_n_est_jamais_dans_la_source():
    citations = module()
    texte = "Un texte avec ** __ ** des marques, et des blancs."
    assert citations.citation_dans("** __ **", texte) is False
    assert citations.citation_dans("", texte) is False
    assert citations.citation_dans("   \n\t", texte) is False


def test_c5_3_la_cle():
    cle = module().cle
    assert (
        cle("Le **Bail**  est\n[résilié](https://exemple.org/a)")
        == "le bail est résilié"
    )
    assert cle("  a\t\tb \n") == "a b"
    assert cle(unicodedata.normalize("NFD", "Été")) == cle("Été") == "été"
    assert cle("5\\% et `code` et ~barré~") == "5% et code et barré"
    assert cle("l’entreprise") != cle("l'entreprise")


def test_c5_3_une_citation_absente_de_sa_source_est_refusee(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [
            fait("present", "sources/chaudiere.md", CITATION_ENTRETIEN),
            fait("absent", "sources/chaudiere.md", CITATION_ABSENTE),
        ],
    )
    assert raisons(verifier(reg)) == {"present": [], "absent": ["citation_absente"]}


# ---------------------------------------------------------------- C5-4


def test_c5_4_le_seuil_vaut_trois_mots():
    assert module().MOTS_MIN == 3


def test_c5_4_une_citation_courte_est_refusee_meme_presente(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [
            fait("deux-mots", "sources/chaudiere.md", "octobre 2027."),
            fait("un-mot", "sources/chaudiere.md", "chaudière"),
            fait("courte-sans-source", "sources/absente.md", "octobre 2027."),
        ],
    )
    assert raisons(verifier(reg)) == {
        "deux-mots": ["citation_courte"],
        "un-mot": ["citation_courte"],
        "courte-sans-source": ["citation_courte"],
    }


def test_c5_4_trois_mots_suffisent(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [fait("trois-mots", "sources/chaudiere.md", "en octobre 2027.")],
    )
    assert raisons(verifier(reg)) == {"trois-mots": []}

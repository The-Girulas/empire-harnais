"""Paquet V2-11, V211-1 à V211-4 et V211-8 : la contraction de `{{appel}}`.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Les réglages passent par un
dictionnaire, jamais par le chargeur. Le module s'importe dans une fixture : s'il manque, chaque
test échoue seul. Les gardes (V211-1, V211-8, une part de V211-4) sont vertes aujourd'hui ; les
autres sont rouges pour la bonne cause : un blanc autre qu'une espace ASCII, entre le mot et le
jeton ou après l'article du titre, empêche la contraction.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
INSTANCE = RACINE / "src" / "empire_harnais" / "marechale" / "instance.py"
NB = chr(0xA0)  # espace insécable
FINE = chr(0x202F)  # espace fine insécable


@pytest.fixture
def instance():
    return importlib.import_module("empire_harnais.marechale.instance")


def reglages(
    titre: str | None = "le Monarque",
    nom: str | None = "Ada Martin",
    appels: dict[str, str | None] | None = None,
) -> dict:
    """Des réglages d'essai : le principal et les appels par général."""
    generaux = {g: {"appel": a} for g, a in (appels or {}).items()}
    return {
        "principal": {"nom": nom, "titre": titre},
        "generaux": generaux,
        "organisation": {"contexte_soul_pages": 1},
        "profils": {"orchestrateur": "default"},
    }


def rendu(instance, texte: str, regl: dict, general: str = "poste") -> str:
    r = instance.rendre(texte, regl, general)
    assert list(r.motifs) == [], r.motifs
    return r.texte


# ---------------------------------------------------------------- V211-1 : la garde


@pytest.mark.parametrize(
    ("texte", "titre", "attendu"),
    [
        ("le go de {{appel}}", "le Monarque", "le go du Monarque"),
        ("le go de {{appel}}", "les Associés", "le go des Associés"),
        ("je réponds à {{appel}}", "le Monarque", "je réponds au Monarque"),
        ("je réponds à {{appel}}", "les Associés", "je réponds aux Associés"),
        ("De {{appel}} vient le go.", "le Monarque", "Du Monarque vient le go."),
        ("De {{appel}} vient le go.", "les Associés", "Des Associés vient le go."),
        ("À {{appel}} de trancher.", "le Monarque", "Au Monarque de trancher."),
        ("À {{appel}} de trancher.", "les Associés", "Aux Associés de trancher."),
        ("le go de {{appel}}", "Le Monarque", "le go du Monarque"),
        ("le go de {{appel}}", "Les Associés", "le go des Associés"),
        ("jusqu'à {{appel}}", "le Monarque", "jusqu'au Monarque"),
        ("le go de {{appel}}", "la Patronne", "le go de la Patronne"),
        ("je réponds à {{appel}}", "la Patronne", "je réponds à la Patronne"),
        ("le go de {{appel}}", "l'Ancien", "le go de l'Ancien"),
        ("je réponds à {{appel}}", "l'Ancien", "je réponds à l'Ancien"),
        ("le monde {{appel}}", "le Monarque", "le monde le Monarque"),
        ("déjà {{appel}}", "les Associés", "déjà les Associés"),
        ("voilà {{appel}}", "le Monarque", "voilà le Monarque"),
        ("le go de {{appel}}", "Lebrun", "le go de Lebrun"),
        ("je réponds à {{appel}}", "Lesage", "je réponds à Lesage"),
    ],
)
def test_v211_1_contractions_gardees(instance, texte, titre, attendu):
    assert rendu(instance, texte, reglages(titre=titre)) == attendu


# ---------------------------------------------------------------- V211-2 : le blanc


@pytest.mark.parametrize(
    ("texte", "titre", "attendu"),
    [
        ("le go de\n{{appel}}", "le Monarque", "le go du\nMonarque"),
        ("le go de\n{{appel}}", "les Associés", "le go des\nAssociés"),
        ("je réponds à\n{{appel}}", "le Monarque", "je réponds au\nMonarque"),
        ("je réponds à\n{{appel}}", "les Associés", "je réponds aux\nAssociés"),
        ("le go de  {{appel}}", "le Monarque", "le go du  Monarque"),
        ("le go de" + NB + "{{appel}}", "le Monarque", "le go du" + NB + "Monarque"),
        (
            "le go de" + FINE + "{{appel}}",
            "les Associés",
            "le go des" + FINE + "Associés",
        ),
        ("je réponds à\t{{appel}}", "les Associés", "je réponds aux\tAssociés"),
        ("le go de \n {{appel}}", "le Monarque", "le go du \n Monarque"),
        (
            "Fait.\nDe\n{{appel}} vient le go.",
            "le Monarque",
            "Fait.\nDu\nMonarque vient le go.",
        ),
        ("À\n{{appel}} de trancher.", "les Associés", "Aux\nAssociés de trancher."),
    ],
)
def test_v211_2_blanc_entre_le_mot_et_le_jeton(instance, texte, titre, attendu):
    assert rendu(instance, texte, reglages(titre=titre)) == attendu


@pytest.mark.parametrize(
    ("texte", "titre", "attendu"),
    [
        ("le go de\n{{appel}}", "la Patronne", "le go de\nla Patronne"),
        ("je réponds à\n{{appel}}", "la Patronne", "je réponds à\nla Patronne"),
        ("le go de\n{{appel}}", "l'Ancien", "le go de\nl'Ancien"),
        ("le go de  {{appel}}", "la Patronne", "le go de  la Patronne"),
        ("le go de" + NB + "{{appel}}", "l'Ancien", "le go de" + NB + "l'Ancien"),
    ],
)
def test_v211_2_la_et_l_ne_sont_pas_touches(instance, texte, titre, attendu):
    """Ni contraction, ni majuscule : le jeton qui suit le mot n'est pas en tête de phrase."""
    assert rendu(instance, texte, reglages(titre=titre)) == attendu


def test_v211_2_elision_a_travers_le_blanc(instance):
    regl = reglages(nom="Ada Martin")
    assert rendu(instance, "le dossier de\n{{nom}}", regl) == "le dossier d'Ada Martin"
    assert rendu(instance, "le dossier de" + NB + "{{nom}}", regl) == (
        "le dossier d'Ada Martin"
    )


def test_v211_2_le_reste_du_texte_intact(instance):
    """Hors des jetons, le texte revient octet pour octet, blancs compris."""
    texte = (
        "# Titre\n\nUn mot de\nplus, à" + NB + "côté.\n- le go de\n{{appel}}, enfin.\n"
    )
    attendu = (
        "# Titre\n\nUn mot de\nplus, à" + NB + "côté.\n- le go du\nMonarque, enfin.\n"
    )
    assert rendu(instance, texte, reglages()) == attendu


# ---------------------------------------------------------------- V211-3 : l'article du titre


@pytest.mark.parametrize(
    ("texte", "titre", "admis"),
    [
        (
            "le go de {{appel}}",
            "le" + NB + "Monarque",
            ("le go du Monarque", "le go du" + NB + "Monarque"),
        ),
        (
            "je réponds à {{appel}}",
            "les" + FINE + "Associés",
            ("je réponds aux Associés", "je réponds aux" + FINE + "Associés"),
        ),
        (
            "jusqu'à {{appel}}",
            "le" + NB + "Monarque",
            ("jusqu'au Monarque", "jusqu'au" + NB + "Monarque"),
        ),
        (
            "De {{appel}} vient le go.",
            "les\tAssociés",
            ("Des Associés vient le go.", "Des\tAssociés vient le go."),
        ),
    ],
)
def test_v211_3_article_suivi_d_un_blanc_quelconque(instance, texte, titre, admis):
    assert rendu(instance, texte, reglages(titre=titre)) in admis


# ---------------------------------------------------------------- V211-4 : tout titre réglé


@pytest.mark.parametrize(
    ("titre", "simple", "replie"),
    [
        ("le Monarque", "Je réponds au Monarque.", "Je réponds au\nMonarque."),
        ("les Associés", "Je réponds aux Associés.", "Je réponds aux\nAssociés."),
    ],
)
def test_v211_4_principal_titre_deux_valeurs(instance, titre, simple, replie):
    regl = reglages(titre=titre)
    assert rendu(instance, "Je réponds à {{appel}}.", regl) == simple
    assert rendu(instance, "Je réponds à\n{{appel}}.", regl) == replie


@pytest.mark.parametrize(
    ("appel", "simple", "replie"),
    [
        (
            "le Grand Veneur",
            "Je réponds au Grand Veneur.",
            "Je réponds au\nGrand Veneur.",
        ),
        ("la Patronne", "Je réponds à la Patronne.", "Je réponds à\nla Patronne."),
    ],
)
def test_v211_4_appel_du_general_deux_valeurs(instance, appel, simple, replie):
    """`generaux.juriste.appel` l'emporte sur `principal.titre` ; la Poste garde le titre."""
    regl = reglages(titre="les Associés", appels={"juriste": appel})
    assert rendu(instance, "Je réponds à {{appel}}.", regl, "juriste") == simple
    assert rendu(instance, "Je réponds à\n{{appel}}.", regl, "juriste") == replie
    assert rendu(instance, "Je réponds à {{appel}}.", regl, "poste") == (
        "Je réponds aux Associés."
    )


# ---------------------------------------------------------------- V211-8 : l'agnosticisme


@pytest.mark.parametrize("mot", ["monarque", "dupont", "amadeus", "/users/"])
def test_v211_8_instance_agnostique(mot):
    assert mot not in INSTANCE.read_text(encoding="utf-8").lower()

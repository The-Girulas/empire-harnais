"""Paquet V2-11, V211-5 et V211-6 : le corpus du harnais rendu sous trois titres d'essai.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Chaque profil de `profils/`
est rendu par `instance.rendre_profil` sous un dossier temporaire ; les skills de `skills/` par
`instance.rendre`. Rien n'est écrit dans le harnais. Le corpus tel quel et les Contraintes Dures
sont des gardes, vertes aujourd'hui. Le corpus replié (un saut de ligne ou une espace insécable
entre le mot et le jeton) est rouge pour la bonne cause.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
PROFILS = RACINE / "profils"
SKILLS = RACINE / "skills"
TITRES = ("le Monarque", "la Patronne", "les Associés")
NB = chr(0xA0)
# Un blanc : espace, tabulation, saut de ligne, espace insécable, espace fine insécable.
_BLANC = "[ \t\n" + NB + chr(0x202F) + "]"
# Un mot entier `de` ou `à`, toute casse, sans lettre, chiffre, `_` ni apostrophe juste avant.
_MOT = r"(?<![\w'" + chr(0x2019) + r"])(?i:de|à)"
# Un mot entier suivi d'une espace puis du jeton, dans une source (V211-5, le corpus replié).
_MOT_ESPACE_JETON = re.compile(r"(?<!\w)(de|De|à|À) (\{\{appel\}\})")


@pytest.fixture
def instance():
    return importlib.import_module("empire_harnais.marechale.instance")


@pytest.fixture
def contraintes():
    return importlib.import_module("empire_harnais.marechale.contraintes")


def reglages(titre: str) -> dict:
    return {
        "principal": {"nom": "Ada Martin", "titre": titre},
        "generaux": {
            "poste": {"intervalle_releve": "5min"}
        },  # le jeton de la SOUL de la Poste
        "organisation": {"contexte_soul_pages": 1},
        "profils": {"orchestrateur": "default"},
    }


def profils() -> list[str]:
    return sorted(p.name for p in PROFILS.iterdir() if p.is_dir())


def sources_md() -> list[tuple[str, Path]]:
    """(général, fichier) de chaque `.md` des profils et des skills communes."""
    paires = [(g, p) for g in profils() for p in sorted((PROFILS / g).rglob("*.md"))]
    return paires + [("default", p) for p in sorted(SKILLS.rglob("*.md"))]


def formes_fautives(texte: str, titre: str) -> list[str]:
    """Les formes fautives du titre dans un texte rendu : `de` ou `à`, des blancs, puis
    l'article non contracté (`le`, `les`, toute casse) et la suite du titre ; ou `de` ou `à`,
    des blancs, puis le titre avec une majuscule."""
    article, _, suite = titre.partition(" ")
    motifs = [
        _MOT + _BLANC + "+" + re.escape(titre[:1].upper() + titre[1:]) + r"(?!\w)"
    ]
    if article in ("le", "les"):
        motifs.append(
            _MOT
            + _BLANC
            + "+(?i:"
            + article
            + ")"
            + _BLANC
            + "+"
            + re.escape(suite)
            + r"(?!\w)"
        )
    return [m.group(0) for motif in motifs for m in re.finditer(motif, texte)]


def test_v211_5_le_detecteur_juge_juste():
    """Le détecteur voit les fautes mesurées le 18/11 et laisse passer les formes justes."""
    assert formes_fautives("le go de le Monarque", "le Monarque")
    assert formes_fautives("le go de\nLe Monarque", "le Monarque")
    assert formes_fautives("À les Associés de trancher", "les Associés")
    assert formes_fautives("le go de\nLa Patronne", "la Patronne")
    assert not formes_fautives("le go du Monarque, je le dis à le faire", "le Monarque")
    assert not formes_fautives("le go de la Patronne", "la Patronne")
    assert not formes_fautives(
        "Les Associés tranchent. Aux Associés le go.", "les Associés"
    )


# ---------------------------------------------------------------- V211-5 : le corpus tel quel


@pytest.mark.parametrize("titre", TITRES)
def test_v211_5_profils_rendus_sans_forme_fautive(instance, tmp_path, titre):
    fautes: list[str] = []
    for general in profils():
        sortie = tmp_path / general
        motifs = instance.rendre_profil(
            PROFILS / general, sortie, reglages(titre), general
        )
        assert motifs == [], f"{general} : {motifs}"
        for rendu in sorted(sortie.rglob("*.md")):
            texte = rendu.read_text(encoding="utf-8")
            rel = rendu.relative_to(tmp_path).as_posix()
            fautes += [f"{rel} : {f!r}" for f in formes_fautives(texte, titre)]
    assert fautes == []


@pytest.mark.parametrize("titre", TITRES)
def test_v211_5_skills_communes_sans_forme_fautive(instance, titre):
    fautes: list[str] = []
    for chemin in sorted(SKILLS.rglob("*.md")):
        r = instance.rendre(
            chemin.read_text(encoding="utf-8"), reglages(titre), "default"
        )
        assert r.texte is not None, f"{chemin} : {r.motifs}"
        rel = chemin.relative_to(RACINE).as_posix()
        fautes += [f"{rel} : {f!r}" for f in formes_fautives(r.texte, titre)]
    assert fautes == []


# ---------------------------------------------------------------- V211-5 : le corpus replié


@pytest.mark.parametrize("titre", TITRES)
@pytest.mark.parametrize("blanc", ["\n", NB], ids=["saut-de-ligne", "insecable"])
def test_v211_5_corpus_replie_sans_forme_fautive(instance, titre, blanc):
    """Chaque `de {{appel}}` ou `à {{appel}}` du corpus, l'espace remplacée par ce blanc."""
    remplacements = 0
    fautes: list[str] = []
    for general, chemin in sources_md():
        source = chemin.read_text(encoding="utf-8")
        replie, n = _MOT_ESPACE_JETON.subn(
            lambda m: m.group(1) + blanc + m.group(2), source
        )
        if not n:
            continue
        remplacements += n
        r = instance.rendre(replie, reglages(titre), general)
        assert r.texte is not None, f"{chemin} : {r.motifs}"
        rel = chemin.relative_to(RACINE).as_posix()
        fautes += [f"{rel} : {f!r}" for f in formes_fautives(r.texte, titre)]
    assert remplacements >= 50, f"corpus replié trop maigre : {remplacements}"
    assert fautes == []


# ---------------------------------------------------------------- V211-6 : les Contraintes Dures


@pytest.mark.parametrize("titre", TITRES)
def test_v211_6_contraintes_dures_egales_a_la_reference(
    instance, contraintes, tmp_path, titre
):
    ecarts: dict[str, list[str]] = {}
    for general in profils():
        sortie = tmp_path / general
        motifs = instance.rendre_profil(
            PROFILS / general, sortie, reglages(titre), general
        )
        assert motifs == [], f"{general} : {motifs}"
        soul = (sortie / "SOUL.md").read_text(encoding="utf-8")
        trouves = contraintes.ecarts(soul, reglages(titre), general)
        if trouves:
            ecarts[general] = trouves
    assert ecarts == {}


@pytest.mark.parametrize(
    ("titre", "attendu"),
    [
        ("le Monarque", "le go du Monarque"),
        ("les Associés", "le go des Associés"),
        ("la Patronne", "le go de la Patronne"),
    ],
)
def test_v211_6_reference_rendue(contraintes, titre, attendu):
    reference = contraintes.reference(reglages(titre), "default")
    assert attendu in reference
    assert not formes_fautives(reference, titre)

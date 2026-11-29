"""H4-6 : l'offre sans TJM, à côté de la règle du plancher, dans la skill freelance-pipeline.

Spécification : [source privée], H4-6. Tests
d'acceptation de l'auteur neuf de la correction H4, écrits avant le code ; le soldat ne les
récrit pas. Source de la règle : la décision du Monarque du 19/11 ([source privée] de la campagne,
dernière entrée : « Si pas de tjm dans l'offre on postule quand même »), texte fixé par le pilote
([source privée], AS05).
"""

from __future__ import annotations

from pathlib import Path

HARNAIS = Path(__file__).resolve().parents[2]
SKILL = (
    HARNAIS
    / "profils"
    / "chasseur"
    / "skills"
    / "freelance"
    / "freelance-pipeline"
    / "SKILL.md"
)
PLANCHER = (
    "- Un TJM sous le plancher du profil : je le propose à {{appel}} en carte, "
    "je ne dépose pas."
)
SANS_TJM = (
    "- Une offre sans TJM : le plancher ne joue pas ; je juge le fit et je dépose comme pour "
    "toute autre offre."
)


def test_h4_6_la_regle_de_l_offre_sans_tjm_suit_celle_du_plancher():
    """H4-6 : la ligne de l'offre sans TJM figure une fois, dans la liste du fit, juste après
    la règle du plancher, qui reste telle quelle. Rouge au 19/11 : la ligne manque."""
    lignes = SKILL.read_text(encoding="utf-8").splitlines()
    assert lignes.count(PLANCHER) == 1, "la règle du plancher change ou manque"
    assert lignes.count(SANS_TJM) == 1, "la règle de l'offre sans TJM manque"
    assert lignes.index(SANS_TJM) == lignes.index(PLANCHER) + 1


def test_h4_6_la_skill_reste_agnostique():
    """H4-6 : aucune valeur de l'instance (plancher chiffré, chemin de l'hôte) n'entre dans la
    skill ; le plancher vit dans le profil du Chasseur. Vert au 19/11 (dit tel)."""
    texte = SKILL.read_text(encoding="utf-8")
    assert "/Users/" not in texte
    assert "550" not in texte and "tjm_floor: " not in texte

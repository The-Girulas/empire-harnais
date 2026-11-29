"""P2-14 et P2-15, les réglages du briefing par l'effet et la propreté du code.

Un essai à deux valeurs par clé, nommé `test_fin_p2_r39_<racine>__<cle>` (règle 5 des règles
communes) : le même cas, les deux valeurs, les deux comportements dits. Chaque clé neuve se lit
par son nom pointé entier, en littéral, hors docstring, dans `routines/effet.py` ou
`routines/briefings.py`. Une valeur hors de sa forme est refusée, la clé nommée.
Spécification : `[source privée]` de la campagne.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from .conftest import MODULE
from .test_fin_p2_montage import (
    ECHEC,
    HEURE,
    JOUR,
    T0,
    VERT,
    VERT_PARTIEL,
    bloc,
    briefer,
    ecrire_registre,
    effet,  # noqa: F401 (montage)
    fuseau,  # noqa: F401 (montage)
    gestes,
    ligne_de,
    ligne_flux,
    scene_effet,
    statuts,
    sur,
)

EFFET = "Effet :"
MAINTENANT = T0 + 3 * JOUR
FICHIERS = (MODULE / "effet.py", MODULE / "briefings.py")
CLES_P2 = [
    "effet.recette",
    "effet.statuts_verifies",
    "effet.burnup_points",
    "effet.brassage.activite_min",
    "effet.brassage.effet_max",
    "effet.campagne",
    "effet.fiches",
]


def _brassage(lignes: list[str]) -> bool:
    return any(x.startswith("- Brassage") for x in lignes)


def _parcours(routines, reglages, scene, maintenant) -> str:
    lignes = bloc(briefer(routines, reglages, scene, maintenant), EFFET)
    return ligne_de(lignes, "- Parcours vérifiés : ")


# ---------------------------------------------------------------- les essais à deux valeurs


def test_fin_p2_r39_effet__recette(routines, effet, tmp_path):
    """`effet.recette` : nul, le registre est dit non réglé ; un chemin relatif à
    `chemins.empire`, ses comptes."""
    scene, reglages, _ = scene_effet(tmp_path / "un", verifies=None)
    assert "- Registre de recette non réglé (effet.recette)" in bloc(
        briefer(routines, reglages, scene, T0), EFFET
    )
    scene, reglages, _ = scene_effet(tmp_path / "deux", verifies=None)
    ecrire_registre(scene.racine / "vault" / "Recette" / "r.md", statuts(2, 5))
    reglages = sur(reglages, {"effet": {"recette": "Recette/r.md"}})
    assert _parcours(routines, reglages, scene, T0) == (
        "- Parcours vérifiés : 2 sur 5 (premier relevé)"
    )


def test_fin_p2_r39_effet__statuts_verifies(routines, effet, tmp_path):
    """`effet.statuts_verifies` : « au vert » compte le vert partiel (3 sur 6) ; « au vert ( »
    ne compte que le vert entier (1 sur 6)."""
    liste = [VERT, VERT_PARTIEL, VERT_PARTIEL, ECHEC, ECHEC, ECHEC]
    for nom, prefixes, attendu in (
        ("un", ["au vert"], "3 sur 6"),
        ("deux", ["au vert ("], "1 sur 6"),
    ):
        scene, reglages, registre = scene_effet(tmp_path / nom, verifies=0)
        ecrire_registre(registre, liste)
        reglages = sur(reglages, {"effet": {"statuts_verifies": prefixes}})
        assert attendu in _parcours(routines, reglages, scene, T0)


def test_fin_p2_r39_effet__burnup_points(routines, effet, tmp_path):
    """`effet.burnup_points` : à 2, les deux derniers jours ; à 7, les trois jours."""
    for nom, points, attendu in (
        ("un", 2, "2026-11-02 2, 2026-11-03 3"),
        ("deux", 7, "2026-11-01 1, 2026-11-02 2, 2026-11-03 3"),
    ):
        scene, reglages, registre = scene_effet(tmp_path / nom, verifies=1)
        reglages = sur(reglages, {"effet": {"burnup_points": points}})
        briefer(routines, reglages, scene, T0)
        ecrire_registre(registre, statuts(2, 10))
        briefer(routines, reglages, scene, T0 + JOUR)
        ecrire_registre(registre, statuts(3, 10))
        sortie = briefer(routines, reglages, scene, T0 + 2 * JOUR)
        ligne = ligne_de(bloc(sortie, EFFET), "- Burn-up des vérifiés : ")
        assert ligne == f"- Burn-up des vérifiés : {attendu}"


def test_fin_p2_r39_effet__brassage__activite_min(routines, effet, tmp_path):
    """`effet.brassage.activite_min` : à 20, 30 gestes sans gain font un brassage ; à 50, non."""
    for nom, seuil, attendu in (("un", 20, True), ("deux", 50, False)):
        scene, reglages, _ = scene_effet(tmp_path / nom, verifies=3)
        reglages = sur(reglages, {"effet": {"brassage": {"activite_min": seuil}}})
        briefer(routines, reglages, scene, T0 + JOUR)
        gestes(scene, T0 + 2 * JOUR - HEURE, closes=4, outils=26)
        lignes = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
        assert _brassage(lignes) is attendu, (seuil, lignes)


def test_fin_p2_r39_effet__brassage__effet_max(routines, effet, tmp_path):
    """`effet.brassage.effet_max` : 30 gestes et un vérifié de plus ; à 0, pas de brassage ; à
    1, brassage, gain dit « +1 »."""
    for nom, plafond, attendu in (("un", 0, False), ("deux", 1, True)):
        scene, reglages, registre = scene_effet(tmp_path / nom, verifies=3)
        reglages = sur(reglages, {"effet": {"brassage": {"effet_max": plafond}}})
        briefer(routines, reglages, scene, T0 + JOUR)
        gestes(scene, T0 + 2 * JOUR - HEURE, closes=4, outils=26)
        ecrire_registre(registre, statuts(4, 10))
        lignes = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
        assert _brassage(lignes) is attendu, (plafond, lignes)
        if attendu:
            assert lignes[0] == (
                "- Brassage : activité forte (30 gestes), effet plat (+1 vérifiés)"
                " depuis le dernier briefing"
            )


def test_fin_p2_r39_effet__campagne(routines, effet, tmp_path):
    """`effet.campagne` : nulle, aucune prévision ; réglée, la fiche de délai."""
    scene, reglages, _ = scene_effet(tmp_path / "un", verifies=1, campagne=False)
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT) == []
    scene, reglages, _ = scene_effet(tmp_path / "deux", verifies=1, campagne=True)
    posees = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    assert [f["dimension"] for f in posees] == ["delai"]


def test_fin_p2_r39_effet__fiches(routines, effet, tmp_path):
    """`effet.fiches` : nul, la fiche va sous `<dossier d'état>/fiches` ; un dossier, elle y
    va, et rien sous l'état."""
    scene, reglages, _ = scene_effet(tmp_path / "un", verifies=1, campagne=True)
    (fiche,) = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    assert Path(fiche["fiche"]).parent == scene.etat / "fiches"
    scene, reglages, _ = scene_effet(tmp_path / "deux", verifies=1, campagne=True)
    ailleurs = tmp_path / "deux" / "Fiches"
    reglages = sur(reglages, {"effet": {"fiches": str(ailleurs)}})
    (fiche,) = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    assert Path(fiche["fiche"]).parent == ailleurs
    assert Path(fiche["fiche"]).is_file()
    assert not (scene.etat / "fiches").exists()


def test_fin_p2_r39_tolerances__ecart_delai_exception(routines, effet, tmp_path):
    """`tolerances.ecart_delai_exception`, lu par la prévision : échéance à 20 jours, fin
    projetée vers 35 jours ; à 0, limite à 20 jours, fiche ; à 1.0, limite à 40, rien."""
    for nom, ecart, attendu in (("un", 0, ["delai"]), ("deux", 1.0, [])):
        scene, reglages, _ = scene_effet(tmp_path / nom, verifies=1, campagne=True)
        reglages = sur(
            reglages,
            {
                "effet": {"campagne": {"echeance": "2026-11-21"}},
                "tolerances": {"ecart_delai_exception": ecart},
            },
        )
        posees = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
        assert [f["dimension"] for f in posees] == attendu, ecart


def test_fin_p2_r39_budget__campagne(routines, effet, tmp_path):
    """`budget.campagne`, lu par la prévision : nul, aucune prévision de budget ; à 10, 6 USD
    en 3.54 jours sur 10 prévus font la fiche de budget."""
    for nom, plafond, attendu in (("un", None, []), ("deux", 10.0, ["budget"])):
        scene, reglages, _ = scene_effet(
            tmp_path / nom,
            verifies=6,
            campagne=True,
            dessus={"budget": {"campagne": plafond}},
        )
        ligne_flux(scene, T0 + HEURE, type="appel_modele", cout_usd=6.0)
        posees = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
        assert [f["dimension"] for f in posees] == attendu, plafond


# ---------------------------------------------------------------- les refus


REFUS = [
    ("effet.recette", {"effet": {"recette": 12}}),
    ("effet.statuts_verifies", {"effet": {"statuts_verifies": []}}),
    ("effet.statuts_verifies", {"effet": {"statuts_verifies": ["", "au vert"]}}),
    ("effet.statuts_verifies", {"effet": {"statuts_verifies": "au vert"}}),
    ("effet.burnup_points", {"effet": {"burnup_points": 0}}),
    ("effet.burnup_points", {"effet": {"burnup_points": True}}),
    ("effet.burnup_points", {"effet": {"burnup_points": "7"}}),
    ("effet.brassage.activite_min", {"effet": {"brassage": {"activite_min": 0}}}),
    ("effet.brassage.effet_max", {"effet": {"brassage": {"effet_max": -1}}}),
    ("effet.brassage.effet_max", {"effet": {"brassage": {"effet_max": 0.5}}}),
    (
        "effet.campagne",
        {"effet": {"campagne": {"debut": "2026-11-11", "echeance": "2026-11-01"}}},
    ),
    (
        "effet.campagne",
        {"effet": {"campagne": {"debut": "hier", "echeance": "2026-11-11"}}},
    ),
    ("effet.campagne", {"effet": {"campagne": "2026-11-01"}}),
    ("effet.fiches", {"effet": {"fiches": 3}}),
]


@pytest.mark.parametrize(
    ("cle", "dessus"), REFUS, ids=[f"{c}-{i}" for i, (c, _) in enumerate(REFUS)]
)
def test_fin_p2_14_une_valeur_hors_de_sa_forme_est_refusee_la_cle_nommee(
    routines, effet, tmp_path, cle, dessus
):
    """P2-14 : le briefing refuse la valeur, `ValueError` dont le motif nomme la clé."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1, campagne=True)
    with pytest.raises(ValueError, match=re.escape(cle)):
        briefer(routines, sur(reglages, dessus), scene, MAINTENANT)


def test_fin_p2_14_une_cle_absente_vaut_son_defaut(routines, effet, tmp_path):
    """P2-14 : sans section `effet`, le briefing paraît ; registre non réglé, campagne non
    réglée."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=None)
    reglages = {k: v for k, v in reglages.items() if k != "effet"}
    lignes = bloc(briefer(routines, reglages, scene, T0), EFFET)
    assert "- Registre de recette non réglé (effet.recette)" in lignes
    assert "- Prévision : campagne non réglée (effet.campagne)" in lignes


def _litteraux(chemin: Path) -> set[str]:
    """Les chaînes littérales d'un fichier, docstrings exclues."""
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    docstrings = set()
    for noeud in ast.walk(arbre):
        if isinstance(
            noeud, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            corps = noeud.body
            if (
                corps
                and isinstance(corps[0], ast.Expr)
                and isinstance(corps[0].value, ast.Constant)
            ):
                docstrings.add(id(corps[0].value))
    return {
        n.value
        for n in ast.walk(arbre)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docstrings
    }


def test_fin_p2_14_chaque_cle_neuve_se_lit_en_litteral(effet):
    """P2-14 : chaque clé neuve, par son nom pointé entier, en littéral hors docstring."""
    vus = set().union(*(_litteraux(f) for f in FICHIERS))
    manquantes = [c for c in CLES_P2 if c not in vus]
    assert not manquantes, f"clés non lues en littéral : {manquantes}"


def test_fin_p2_15_le_code_est_agnostique_et_sans_tiret_long(effet):
    """P2-15 : aucun nom de l'instance, aucun chemin de la campagne, aucun fuseau en dur,
    aucun tiret cadratin ni demi-cadratin."""
    for chemin in FICHIERS:
        texte = chemin.read_text(encoding="utf-8")
        for interdit in ("Le Monarque", "[source privée]", "Europe/", chr(0x2014), chr(0x2013)):
            assert interdit not in texte, f"{chemin.name} porte {interdit!r}"

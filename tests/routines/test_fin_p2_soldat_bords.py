"""Les bords du briefing par l'effet que les tests de l'auteur ne nomment pas (soldat de P2)."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from .test_fin_p2_montage import (
    ENTETE,
    JOUR,
    T0,
    bloc,
    briefer,
    fiche_champs,
    fuseau,  # noqa: F401 (montage)
    ligne_de,
    scene_effet,
)

EFFET = "Effet :"


@pytest.fixture
def module_effet(request):
    request.getfixturevalue("fuseau")
    return importlib.import_module("empire_harnais.routines.effet")


def test_fin_p2_soldat_une_barre_echappee_ne_coupe_pas_la_cellule(
    module_effet, tmp_path
):
    chemin = tmp_path / "r.md"
    chemin.write_text(
        ENTETE + "| R1 | a \\| b | p | J1 | au vert (x) |\n| R2 | c | p | J1 | non |\n",
        encoding="utf-8",
    )
    assert module_effet.compter_recette(chemin, ["au vert"]) == (1, 2)


def test_fin_p2_soldat_sans_verifie_la_ligne_de_delai_le_dit(
    routines, module_effet, tmp_path
):
    scene, reglages, _ = scene_effet(tmp_path, verifies=0, campagne=True)
    lignes = bloc(briefer(routines, reglages, scene, T0 + 3 * JOUR), EFFET)
    assert ligne_de(lignes, "- Prévision de délai : ").endswith("pas de rythme")


def test_fin_p2_soldat_l_heure_limite_reste_apres_la_date_de_la_fiche(
    routines, module_effet, tmp_path
):
    """La limite tombe le jour même de la fiche : l'heure limite passe au lendemain."""
    scene, reglages, _ = scene_effet(
        tmp_path,
        verifies=1,
        campagne=True,
        dessus={
            "tolerances": {"ecart_delai_exception": 0.5},
            "effet": {"campagne": {"debut": "2026-11-01", "echeance": "2026-11-04"}},
        },
    )
    (fiche,) = module_effet.prevoir(
        reglages, scene.etat, maintenant=T0 + 4 * JOUR - 8 * 3600
    )
    champs = fiche_champs(Path(fiche["fiche"]))
    assert champs["Date"] == "2026-11-05"
    assert champs["Heure limite"] > champs["Date"]

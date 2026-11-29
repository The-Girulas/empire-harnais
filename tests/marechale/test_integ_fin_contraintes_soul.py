"""Intégration de la vague 1 de la fin : les Contraintes Dures de chaque SOUL (paquet I).

La référence (`marechale/contraintes_dures.md`) écrit `{{appel}}`, jamais le titre d'une
instance. Le SOUL de chaque général (les six) et celui d'Amadeus (`profils/default`) recopient
la section à l'identique : brute contre la référence brute, et rendue pour son général contre
la référence rendue (le contrôle `contraintes` du paquet I, `contraintes.ecarts`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.marechale import contraintes, instance

DEPOT = Path(__file__).resolve().parents[2]
PROFILS = ("default", "poste", "chasseur", "juriste", "forge", "tresorier", "eclaireur")
REGLAGES = {
    "principal": {"nom": "Ada Martin", "titre": "la Patronne"},
    "generaux": {
        "juriste": {"appel": "Maître"},
        "poste": {
            "intervalle_releve": "5min"
        },  # le jeton de la SOUL de la Poste (finition)
    },
}


def _soul(profil: str) -> str:
    return (DEPOT / "profils" / profil / "SOUL.md").read_text(encoding="utf-8")


def test_integ_fin_la_reference_ecrit_appel_et_aucun_titre():
    brute = contraintes.reference()
    assert "{{appel}}" in brute
    assert "Monarque" not in brute and "Le Monarque" not in brute


@pytest.mark.parametrize("profil", PROFILS)
def test_integ_fin_la_section_brute_est_la_reference(profil):
    assert contraintes.ecarts(_soul(profil)) == []


@pytest.mark.parametrize("profil", PROFILS)
def test_integ_fin_la_section_rendue_tient_pour_son_general(profil):
    rendu = instance.rendre(_soul(profil), REGLAGES, profil)
    assert rendu.texte is not None, rendu.motifs
    assert contraintes.ecarts(rendu.texte, REGLAGES, profil) == []
    attendu = "Maître" if profil == "juriste" else "la Patronne"
    assert attendu in rendu.texte

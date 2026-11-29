"""H3-8 (AP51) : les huit SOUL rendues et mesurées avec les valeurs de l'instance.

Tests d'acceptation de l'auteur neuf du paquet H3
([source privée], H3-8). Le soldat ne les
récrit pas. Verts aujourd'hui : la mesure tient au HEAD de l'auteur ; elle se rejoue sur le
commit du bloc.

Chaque SOUL de `profils/` est rendue par `instance.rendre_profil`, qui refuse une page au-delà
de la borne (`organisation.contexte_soul_pages` pages de 500 mots), puis mesurée : la borne
tient, aucun jeton ne reste, et la section des Contraintes Dures égale la référence rendue
(`contraintes.ecarts` vide). L'Empire est agnostique : le test ne porte aucune valeur de
l'instance. Il prend celles du fichier nommé par `EMPIRE_H3_INSTANCE` quand la variable est
posée (le pilote la pose sur le fichier de l'instance, au bloc) ; sinon, des valeurs neutres de
même forme que celles décidées le 19/11 : un nom d'un mot, un titre de deux mots qui commence
par « le », donc contracté en « du » et « au ».
"""

from __future__ import annotations

import copy
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais.marechale import contraintes, instance

DEPOT = Path(__file__).resolve().parents[2]
PROFILS = DEPOT / "profils"
EXEMPLE = DEPOT / "empire.yaml"
HUIT = (
    "default",
    "poste",
    "chasseur",
    "juriste",
    "forge",
    "tresorier",
    "eclaireur",
    "controleur",
)
VARIABLE = "EMPIRE_H3_INSTANCE"
NEUTRES = {"nom": "Témoin", "titre": "le Témoin"}


def _reglages() -> dict:
    chemin = os.environ.get(VARIABLE)
    if chemin:
        return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))
    donnees = copy.deepcopy(yaml.safe_load(EXEMPLE.read_text(encoding="utf-8")))
    donnees["principal"] = dict(NEUTRES)
    return donnees


def _borne(reglages: dict) -> int:
    pages = (reglages.get("organisation") or {}).get("contexte_soul_pages") or 1
    return int(pages) * instance.MOTS_PAR_PAGE


def test_h3_8_les_huit_profils_sont_au_harnais():
    assert all((PROFILS / g / "SOUL.md").is_file() for g in HUIT)


def test_h3_8_les_valeurs_ont_la_forme_attendue():
    principal = _reglages().get("principal") or {}
    assert isinstance(principal.get("nom"), str) and principal["nom"].strip()
    assert isinstance(principal.get("titre"), str) and principal["titre"].strip()


@pytest.mark.parametrize("general", HUIT)
def test_h3_8_la_soul_rendue_tient_la_page_et_les_contraintes(tmp_path, general):
    reglages = _reglages()
    sortie = tmp_path / general
    motifs = instance.rendre_profil(PROFILS / general, sortie, reglages, general)
    assert motifs == [], motifs
    soul = (sortie / "SOUL.md").read_text(encoding="utf-8")
    assert len(soul.split()) <= _borne(reglages), len(soul.split())
    assert "{{" not in soul
    assert contraintes.ecarts(soul, reglages, general) == []

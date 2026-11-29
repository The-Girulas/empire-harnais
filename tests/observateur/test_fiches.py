"""Les fiches au registre des problèmes : forme du gabarit, contrôle des registres (A10),
écriture ancrée par le rédacteur réglé, une seule fiche par identifiant."""

from __future__ import annotations

from datetime import date

import pytest

from empire_harnais.observateur import fiches
from empire_harnais.registres.entrees import entrees
from empire_harnais.registres.probleme import controler

from .conftest import charger, ecrire_reglages, registre_de

JOUR = date(2026, 10, 28)
FICHE = fiches.Fiche(
    ident="P-OBS-default-t_1",
    titre="La carte t_1 (board default) a été close sans l'artefact de l'étape 3",
    ecart="La clôture devait laisser l'artefact ; le patron relève : sortie absente.",
    attenuations=("Carte fille t_2 ouverte pour reprendre le travail.",),
    liens=("kanban:default/t_1", "kanban:default/t_2"),
)


def test_le_texte_est_une_entree_que_les_registres_acceptent():
    texte = fiches.texte(FICHE, JOUR)
    assert texte.startswith("## P-OBS-default-t_1 · La carte t_1")
    assert "&id" not in texte and "*id" not in texte
    (entree,) = entrees(texte)
    assert entree.ident == FICHE.ident
    assert entree.donnees["attenuation"][0]["date"] == JOUR
    assert controler(entree.donnees, None) == []


def test_inscrire_une_seule_fois(reglages):
    assert fiches.inscrire(reglages, FICHE, JOUR) is True
    assert fiches.inscrire(reglages, FICHE, JOUR) is False
    assert registre_de(reglages).count("## P-OBS-default-t_1 ") == 1


def test_un_autre_redacteur_est_refuse(tmp_path, harnais):
    (tmp_path / "home").mkdir()
    reglages = charger(ecrire_reglages(tmp_path, redacteur="juriste"), harnais)
    with pytest.raises(fiches.FicheImpossible, match="rédacteur"):
        fiches.inscrire(reglages, FICHE, JOUR)
    assert "P-OBS" not in registre_de(reglages)


def test_un_registre_absent_est_dit(tmp_path, harnais):
    (tmp_path / "home").mkdir()
    absent = tmp_path / "absent.md"
    reglages = charger(
        ecrire_reglages(tmp_path, registre_problemes=str(absent)), harnais
    )
    with pytest.raises(fiches.FicheImpossible, match="absent"):
        fiches.inscrire(reglages, FICHE, JOUR)
    assert not absent.exists()

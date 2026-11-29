"""R39 pour A1 : les dix essais à deux valeurs (règle 5 des règles communes ; A1, « Les dix
clés de R39 »). Chaque essai part d'une copie d'empire.yaml du harnais où seule la clé change,
chargée par `config.charger`, et joue le même cas par `main`, jamais par l'API seule.
Plus la lecture de chaque clé par son nom pointé entier, en chaîne littérale hors docstring,
dans le code de src/empire_harnais/marechale/ ([source privée])."""

from __future__ import annotations

import ast
import re

import pytest

from empire_harnais import config

from .conftest import (
    CLES_R39,
    EMPIRE,
    MODULE,
    TITRES,
    allongee,
    elements_de_liste,
    nombres,
    section,
)

_, JAMAIS, OUTILS, _, ROUTAGE, REGLE, _, _ = TITRES


def _charge(copie, cle, valeur):
    """La copie se charge par `config.charger` et porte la valeur voulue."""
    assert config.valeur(config.charger(copie), cle) == valeur


def _copie(copie_empire, cle, valeur):
    chemin = copie_empire(cle, valeur)
    _charge(chemin, cle, valeur)
    return chemin


# ---------------------------------------------------------------- la copie et la lecture


def test_la_copie_sans_changement_se_charge_comme_l_exemple(copie_empire):
    """La fixture : une copie sans changement donne les mêmes réglages que l'exemple."""
    assert config.charger(copie_empire()) == config.charger(EMPIRE)


def _litteraux_hors_docstring(fichier) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    docstrings = set()
    for noeud in ast.walk(arbre):
        if isinstance(
            noeud, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            corps = noeud.body
            if (
                corps
                and isinstance(corps[0], ast.Expr)
                and isinstance(corps[0].value, ast.Constant)
                and isinstance(corps[0].value.value, str)
            ):
                docstrings.add(id(corps[0].value))
    return {
        n.value
        for n in ast.walk(arbre)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docstrings
    }


@pytest.mark.parametrize("cle", CLES_R39)
def test_les_dix_cles_lues_par_leur_nom_pointe_en_litteral(cle):
    """Les clés : chacune des dix clés se lit par son nom pointé entier, en chaîne littérale
    hors docstring, dans le code de src/empire_harnais/marechale/."""
    fichiers = [p for p in MODULE.rglob("*.py") if "__pycache__" not in p.parts]
    assert fichiers, "aucun code sous src/empire_harnais/marechale/"
    litteraux = set().union(*(_litteraux_hors_docstring(f) for f in fichiers))
    assert cle in litteraux


# ---------------------------------------------------------------- les dix essais


def test_r39_organisation__contexte_soul_pages(copie_empire, verifier, soul_livree):
    """A1-2, clé `organisation.contexte_soul_pages` : la SOUL livrée, allongée à 700 mots dans
    `## Mon rôle`, est refusée sous 1 (motif « page », avec le compte) et acceptée sous 2."""
    cle = "organisation.contexte_soul_pages"
    longue = allongee(soul_livree, 700)
    code, err = verifier(longue, _copie(copie_empire, cle, 1))
    assert code == 1
    assert "page" in err and "700" in err
    code, err = verifier(longue, _copie(copie_empire, cle, 2))
    assert code == 0, err


def test_r39_organisation__outils_noyau(copie_empire, verifier, soul_livree):
    """A1-4, clé `organisation.outils_noyau` : la SOUL livrée est acceptée sous la liste du
    harnais, refusée sous la même liste augmentée de `juger`, motif « noyau », `juger` nommé."""
    cle = "organisation.outils_noyau"
    liste = list(config.valeur(config.charger(EMPIRE), cle))
    assert "juger" not in liste
    code, err = verifier(soul_livree, _copie(copie_empire, cle, liste))
    assert code == 0, err
    code, err = verifier(soul_livree, _copie(copie_empire, cle, [*liste, "juger"]))
    assert code == 1
    assert "noyau" in err and "juger" in err


def test_r39_organisation__outils_permanents_max(copie_empire, verifier, soul_livree):
    """A1-4, clé `organisation.outils_permanents_max` : la SOUL livrée est acceptée sous 7,
    refusée sous une valeur plus petite que son nombre d'éléments (« plafond d'outils », le
    compte)."""
    cle = "organisation.outils_permanents_max"
    n = len(elements_de_liste(section(soul_livree, OUTILS)))
    assert 2 <= n <= 7
    code, err = verifier(soul_livree, _copie(copie_empire, cle, 7))
    assert code == 0, err
    code, err = verifier(soul_livree, _copie(copie_empire, cle, n - 1))
    assert code == 1
    assert "plafond d'outils" in err and str(n) in err


def test_r39_boards__campagne(copie_empire, rendre):
    """A1-6, clé `boards.campagne` : sous `chantier`, la section nomme le board `chantier` ; sous
    `null`, elle dit qu'aucune campagne n'est en cours et ne nomme aucun board."""
    cle = "boards.campagne"
    avec = section(rendre(_copie(copie_empire, cle, "chantier")), ROUTAGE)
    sans = section(rendre(_copie(copie_empire, cle, None)), ROUTAGE)
    assert "chantier" in avec
    assert "chantier" not in sans
    assert "aucune campagne" in sans.lower()


def _deux_valeurs_de_nombres(copie_empire, rendre, cle, titre, a, b, nombres_de):
    """Le même rendu sous deux valeurs : chaque section dit ses nombres, pas ceux de l'autre."""
    sections = {
        k: section(rendre(_copie(copie_empire, cle, v)), titre)
        for k, v in (("a", a), ("b", b))
    }
    propres = {"a": nombres_de(a), "b": nombres_de(b)}
    for k, autre in (("a", "b"), ("b", "a")):
        trouves = nombres(sections[k])
        assert propres[k] <= trouves, (k, propres[k], trouves)
        assert not (propres[autre] - propres[k]) & trouves, (k, trouves)
    return sections


def test_r39_organisation__salons(copie_empire, rendre):
    """A1-6, clé `organisation.salons` : sous `{bots: {min: 2, max: 6}, tours_max: 3}` et sous
    `{bots: {min: 2, max: 4}, tours_max: 2}`, la section dit chacune ses trois nombres, et pas
    ceux de l'autre."""
    a = {"bots": {"min": 2, "max": 6}, "tours_max": 3}
    b = {"bots": {"min": 2, "max": 4}, "tours_max": 2}

    def nombres_de(v):
        return {str(v["bots"]["min"]), str(v["bots"]["max"]), str(v["tours_max"])}

    _deux_valeurs_de_nombres(
        copie_empire, rendre, "organisation.salons", ROUTAGE, a, b, nombres_de
    )


def test_r39_organisation__resume_soldat_tokens(copie_empire, rendre):
    """A1-8, clé `organisation.resume_soldat_tokens` : `{min: 1000, max: 2000}` et
    `{min: 500, max: 800}` donnent deux consignes, chacune avec ses deux nombres et sans ceux
    de l'autre."""

    def nombres_de(v):
        return {str(v["min"]), str(v["max"])}

    _deux_valeurs_de_nombres(
        copie_empire,
        rendre,
        "organisation.resume_soldat_tokens",
        ROUTAGE,
        {"min": 1000, "max": 2000},
        {"min": 500, "max": 800},
        nombres_de,
    )


def test_r39_organisation__sorties_synthese(copie_empire, rendre):
    """A1-8, clé `organisation.sorties_synthese` : `{lignes: 10, pointeur: true}` demande dix
    lignes et un pointeur ; `{lignes: 5, pointeur: false}` demande cinq lignes et aucun
    pointeur."""
    sections = _deux_valeurs_de_nombres(
        copie_empire,
        rendre,
        "organisation.sorties_synthese",
        ROUTAGE,
        {"lignes": 10, "pointeur": True},
        {"lignes": 5, "pointeur": False},
        lambda v: {str(v["lignes"])},
    )
    avec, sans = sections["a"].lower(), sections["b"].lower()
    assert "pointeur" in avec
    assert "pointeur" not in sans or re.search(r"(aucun|sans|pas de) pointeur", sans)


def test_r39_organisation__marechale_seuil(copie_empire, rendre, verifier):
    """A1-9, clé `organisation.marechale_seuil` : 2 et 3 donnent deux règles, chacune avec son
    nombre et sans l'autre ; la SOUL rendue sous 2, acceptée sous 2, est refusée par
    `verifier` sous 3 (motif « contenu »)."""
    cle = "organisation.marechale_seuil"
    deux, trois = _copie(copie_empire, cle, 2), _copie(copie_empire, cle, 3)
    soul_deux, soul_trois = rendre(deux), rendre(trois)
    assert {"2"} <= nombres(section(soul_deux, REGLE))
    assert "3" not in nombres(section(soul_deux, REGLE))
    assert {"3"} <= nombres(section(soul_trois, REGLE))
    assert "2" not in nombres(section(soul_trois, REGLE))
    code, err = verifier(soul_deux, deux)
    assert code == 0, err
    code, err = verifier(soul_deux, trois)
    assert code == 1
    assert "contenu" in err

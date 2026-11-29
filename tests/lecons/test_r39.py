"""A8-4 et A8-5 (R39) : les deux clés d'A8, chacune à deux valeurs, deux comportements.

Aucune valeur n'est en dur (aucun defauts.yaml neuf, règle 3 de la vague A) : sans la clé dans
les réglages, la fonction lève une erreur qui la nomme, et la commande rend 2. Chaque clé est
lue par son nom pointé entier, en chaîne littérale hors docstring, dans
`src/empire_harnais/lecons/` (règle 5 ; [source privée] de la campagne).
"""

from __future__ import annotations

import ast

import pytest

from empire_harnais.cli import main

from .conftest import (
    MODULE,
    fichier_reglages,
    lecon,
    lecons,
    manques,
    registre_lecons,
    reglages,
)

CLES = ("lecons.max_par_mission", "lecons.verdicts")


def test_r39_lecons__max_par_mission():
    """A8-4 : le même registre (deux leçons conformes de la même mission) est refusé à 1, le
    manque nommant la mission, et accepté à 2."""
    texte = registre_lecons([lecon("L-un"), lecon("L-deux")])
    refus = manques(texte, reglages(max_par_mission=1))
    assert refus and any("mission-alpha" in m for m in refus), refus
    assert manques(texte, reglages(max_par_mission=2)) == []


def test_r39_lecons__verdicts():
    """A8-5 : la même entrée, au verdict `sans_effet`, est acceptée avec
    [aide, nui, sans_effet, confondu] et refusée avec [aide, nui, confondu], le manque
    nommant le verdict."""
    texte = registre_lecons([lecon("L-un", verdict="sans_effet")])
    assert (
        manques(texte, reglages(verdicts=["aide", "nui", "sans_effet", "confondu"]))
        == []
    )
    refus = manques(texte, reglages(verdicts=["aide", "nui", "confondu"]))
    assert refus and any("sans_effet" in m for m in refus), refus


@pytest.mark.parametrize("cle", ["max_par_mission", "verdicts"])
def test_a8_4_a8_5_sans_la_cle_la_fonction_leve_en_la_nommant(cle):
    """A8-4 et A8-5 : la clé absente des réglages lève une erreur qui la nomme en entier."""
    verifier = lecons().verifier_texte
    r = reglages()
    del r["lecons"][cle]
    with pytest.raises(Exception) as erreur:
        verifier(registre_lecons([lecon("L-un")]), r)
    assert f"lecons.{cle}" in str(erreur.value)


def test_a8_4_a8_5_sans_aucune_cle_la_fonction_leve():
    """A8-4 et A8-5 : des réglages sans table `lecons` lèvent, l'erreur nommant une des clés."""
    verifier = lecons().verifier_texte
    with pytest.raises(Exception) as erreur:
        verifier(registre_lecons([lecon("L-un")]), {})
    assert any(cle in str(erreur.value) for cle in CLES)


@pytest.mark.parametrize("cle", ["max_par_mission", "verdicts"])
def test_a8_4_a8_5_sans_la_cle_la_commande_rend_2(cle, tmp_path, capsys):
    """A8-4 et A8-5 : `controle-lecons` rend 2 si `--config` ne porte pas la clé, et 0 sur le
    même registre avec les deux clés."""
    registre = tmp_path / "lecons.md"
    registre.write_text(registre_lecons([lecon("L-un")]), encoding="utf-8")
    complet = fichier_reglages(tmp_path, reglages()["lecons"])
    args = ["registre", "controle-lecons", str(registre), "--config"]
    assert main([*args, str(complet)]) == 0
    valeurs = reglages()["lecons"]
    del valeurs[cle]
    partiel = fichier_reglages(tmp_path, valeurs)
    assert main([*args, str(partiel)]) == 2


def _docstrings(arbre: ast.AST) -> set[int]:
    ids = set()
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if isinstance(corps, list) and corps and isinstance(corps[0], ast.Expr):
            valeur = corps[0].value
            if isinstance(valeur, ast.Constant) and isinstance(valeur.value, str):
                ids.add(id(valeur))
    return ids


def _litteraux_du_module() -> set[str]:
    """Les chaînes littérales du code de `src/empire_harnais/lecons/`, docstrings exclues."""
    fichiers = sorted(p for p in MODULE.rglob("*.py") if "__pycache__" not in p.parts)
    assert fichiers, f"aucun fichier .py sous {MODULE}"
    vues = set()
    for fichier in fichiers:
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        exclus = _docstrings(arbre)
        vues |= {
            n.value
            for n in ast.walk(arbre)
            if isinstance(n, ast.Constant)
            and isinstance(n.value, str)
            and id(n) not in exclus
        }
    return vues


@pytest.mark.parametrize("cle", CLES)
def test_a8_4_a8_5_la_cle_est_lue_en_litteral_dans_le_module(cle):
    """A8-4 et A8-5 : le nom pointé entier est une chaîne littérale hors docstring du module."""
    assert cle in _litteraux_du_module()

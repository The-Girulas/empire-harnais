"""V2-4 · les bords des leçons que le soldat a tenus en plus des essais de l'auteur."""

from __future__ import annotations

import datetime as dt

from empire_harnais.lecons import regles
from empire_harnais.registres.entrees import entrees

from .conftest import lecon, lecons, registre_lecons, reglages


def _r(**cles) -> dict:
    r = reglages()
    r["lecons"].update(cles)
    return r


def test_soldat_une_date_yaml_est_une_date_iso():
    assert regles._date_iso(dt.date(2026, 11, 18))
    assert not regles._date_iso("2026-13-45")


def test_soldat_remplacement_dans_le_texte_exige_la_cible():
    texte = registre_lecons(
        [lecon("L-un"), lecon("L-deux", remplace="L-x", date="2026-11-18")]
    )
    manques = lecons().verifier_texte(texte, _r(remplacement_seul=True))
    assert any("L-deux" in m and "L-x" in m for m in manques), manques
    assert entrees(texte)


def test_soldat_remplacement_seul_non_booleen_est_refuse():
    texte = registre_lecons([lecon("L-un")])
    try:
        lecons().verifier_texte(texte, _r(remplacement_seul="oui"))
    except lecons().ReglageRefuse as e:
        assert "lecons.remplacement_seul" in str(e)
    else:
        raise AssertionError("un refus attendu")

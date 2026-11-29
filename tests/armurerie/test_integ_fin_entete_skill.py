"""Intégration de la vague 1 de la fin : le cas semblable du bloquant de L2, côté armurerie.

`armurerie/sources.py` (`entete_skill`) lit l'en-tête d'un SKILL.md comme Hermes le lit
(`agent/skill_utils.py`, `parse_frontmatter`, sur un texte lu en `utf-8-sig`). Ces essais
fixent qu'un SKILL.md en fins de ligne CRLF, ou avec un BOM, garde son en-tête.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.armurerie import sources

VARIANTES = {
    "lf": b"---\nname: nom-de-tete\nversion: 2\n---\ncorps\n",
    "crlf": b"---\r\nname: nom-de-tete\r\nversion: 2\r\n---\r\ncorps\r\n",
    "bom": b"\xef\xbb\xbf---\nname: nom-de-tete\nversion: 2\n---\ncorps\n",
    "bom_crlf": b"\xef\xbb\xbf---\r\nname: nom-de-tete\r\nversion: 2\r\n---\r\ncorps\r\n",
    "cr_seul": b"---\rname: nom-de-tete\rversion: 2\r---\rcorps\r",
}


@pytest.mark.parametrize("variante", sorted(VARIANTES))
def test_integ_fin_l_en_tete_se_lit_en_crlf_et_avec_bom(tmp_path: Path, variante: str):
    fichier = tmp_path / "SKILL.md"
    fichier.write_bytes(VARIANTES[variante])
    releve = sources.Releve()
    assert sources.entete_skill(fichier, releve) == {
        "name": "nom-de-tete",
        "version": 2,
    }
    assert releve.anomalies == []


def test_integ_fin_un_blanc_avant_l_en_tete_est_refuse_comme_par_hermes(tmp_path: Path):
    fichier = tmp_path / "SKILL.md"
    fichier.write_bytes(b"\n---\nname: nom-de-tete\n---\n")
    assert sources.entete_skill(fichier, sources.Releve()) == {}

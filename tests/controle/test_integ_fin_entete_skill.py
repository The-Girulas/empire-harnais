"""Intégration de la vague 1 de la fin : le cas semblable du bloquant de L2, côté contrôle.

`controle/generaux_soul.py` lit le `name` de l'en-tête d'un SKILL.md comme Hermes le lit
(`agent/skill_utils.py`, `parse_frontmatter`, sur un texte lu en `utf-8-sig`). Ces essais
fixent qu'un SKILL.md en fins de ligne CRLF, ou avec un BOM, garde son nom, par la voie réelle
de lecture (`skills_installees`), et que la fonction suit Hermes sur ce qu'il refuse.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.controle.generaux_soul import nom_de_l_entete, skills_installees

VARIANTES = {
    "lf": b"---\nname: nom-de-tete\n---\ncorps\n",
    "crlf": b"---\r\nname: nom-de-tete\r\n---\r\ncorps\r\n",
    "bom": b"\xef\xbb\xbf---\nname: nom-de-tete\n---\ncorps\n",
    "bom_crlf": b"\xef\xbb\xbf---\r\nname: nom-de-tete\r\n---\r\ncorps\r\n",
    "cr_seul": b"---\rname: nom-de-tete\r---\rcorps\r",
}


@pytest.mark.parametrize("variante", sorted(VARIANTES))
def test_integ_fin_le_nom_se_lit_par_la_voie_reelle(tmp_path: Path, variante: str):
    dossier = tmp_path / "skills" / "dossier-autre"
    dossier.mkdir(parents=True)
    (dossier / "SKILL.md").write_bytes(VARIANTES[variante])
    assert "nom-de-tete" in skills_installees(tmp_path / "skills")


@pytest.mark.parametrize("variante", ["lf", "crlf", "bom", "bom_crlf"])
def test_integ_fin_le_nom_se_lit_sur_le_texte(variante: str):
    texte = VARIANTES[variante].decode("utf-8")
    assert nom_de_l_entete(texte) == "nom-de-tete"


def test_integ_fin_un_blanc_avant_l_en_tete_est_refuse_comme_par_hermes():
    """Hermes ne lit pas d'en-tête qui ne commence pas par `---` : le contrôle non plus."""
    assert nom_de_l_entete("\n---\nname: nom-de-tete\n---\n") is None

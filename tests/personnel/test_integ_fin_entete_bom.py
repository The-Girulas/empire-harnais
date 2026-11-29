"""Le cas semblable de L2 dans `personnel/jugements.py` (intégration de la fin, vague 1).

`controler_anti_complaisance` sépare l'en-tête du corps par `startswith("---\\n")`. Hermes lit un
SKILL.md en utf-8-sig (`agent/skill_utils.py:777`) : le BOM est retiré avant l'en-tête. Le
contrôle doit lire le même corps : sous un BOM, l'en-tête ne compte pas dans le corps, et une
phrase écrite dans l'en-tête seul ne fait pas passer le skill.
"""

from __future__ import annotations

import pytest

from empire_harnais.personnel import jugements as J

from .donnees import SKILL_ANTI_COMPLAISANCE

REGLAGES = {"personnel": {"complaisance": {"regles": 12}}}
PHRASE = J.PHRASE
BOM = b"\xef\xbb\xbf"
FORMES = {
    "lf": lambda t: t.encode("utf-8"),
    "crlf": lambda t: t.replace("\n", "\r\n").encode("utf-8"),
    "cr": lambda t: t.replace("\n", "\r").encode("utf-8"),
    "bom": lambda t: BOM + t.encode("utf-8"),
    "bom-crlf": lambda t: BOM + t.replace("\n", "\r\n").encode("utf-8"),
}


def _source() -> tuple[str, str]:
    texte = (SKILL_ANTI_COMPLAISANCE / "SKILL.md").read_text(encoding="utf-8")
    fin = texte.index("\n---\n", 4)
    return texte[: fin + 5], texte[fin + 5 :]


def _piege() -> str:
    """La phrase dans l'en-tête seul, retirée du corps."""
    entete, corps = _source()
    entete = entete[:-4] + f"note: {PHRASE}\n---\n"
    corps = corps.replace(PHRASE, "X").replace(PHRASE.capitalize(), "X")
    assert PHRASE not in corps.replace("’", "'").lower()
    return entete + corps


@pytest.mark.parametrize("forme", sorted(FORMES))
def test_integ_fin_le_skill_reel_passe_sous_chaque_forme(tmp_path, forme):
    entete, corps = _source()
    fichier = tmp_path / "SKILL.md"
    fichier.write_bytes(FORMES[forme](entete + corps))
    assert J.controler_anti_complaisance(fichier, REGLAGES)["verdict"] == "passe"


@pytest.mark.parametrize("forme", sorted(FORMES))
def test_integ_fin_la_phrase_de_l_entete_seule_ne_suffit_pas(tmp_path, forme):
    fichier = tmp_path / "SKILL.md"
    fichier.write_bytes(FORMES[forme](_piege()))
    rendu = J.controler_anti_complaisance(fichier, REGLAGES)
    assert rendu["verdict"] == "refusé", forme
    assert any(PHRASE in m for m in rendu["motifs"]), rendu

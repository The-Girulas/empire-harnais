"""C12-8 et C12-9 : le compte des crochets dans les tests qui tournent hors du bac, et la doc.

Spécification : `[source privée]`.

Les tests du vrai Hermes (test_branchement.py, test_hermes_reel.py, test_multi_profil.py) ne
tournent pas sous le bac : leur source se lit ici, et ils se rejouent hors du bac.
"""

from __future__ import annotations

import re

from .montage_c12 import DEPOT, MODULE

PORTES = DEPOT / "tests" / "portes"
QUALNOM = f"{MODULE}.Crochet.pre_tool_call"


def _lire(chemin) -> str:
    return chemin.read_text(encoding="utf-8")


def _comptes(texte: str) -> list[int]:
    return [
        int(n) for n in re.findall(r"""\[\s*["']hooks["']\s*\]\s*==\s*(\d+)""", texte)
    ]


def _section(texte: str, debut: str, fin_motif: str = r"^## ") -> str:
    lignes = texte.splitlines()
    for i, ligne in enumerate(lignes):
        if ligne.startswith(debut):
            suite = []
            for autre in lignes[i + 1 :]:
                if re.match(fin_motif, autre):
                    break
                suite.append(autre)
            return "\n".join([ligne, *suite])
    raise AssertionError(f"aucune section « {debut} »")


# ---------------------------------------------------------------- C12-8, le compte


def test_c12_8_test_branchement_compte_sept_crochets():
    texte = _lire(PORTES / "test_branchement.py")
    comptes = _comptes(texte)
    # Vingt-deux crochets depuis la correction de la vague 2 (vingt depuis son intégration,
    # neuf depuis celle de la fin).
    assert len(comptes) >= 2 and set(comptes) == {22}, comptes
    assert QUALNOM in texte, "le rappel de la porte figure dans la liste des rappels"
    assert "PanneZones" in texte, "la panne de la porte figure dans la liste de panne"


def test_c12_8_test_hermes_reel_compte_sept_crochets_et_cinq_rappels():
    texte = _lire(PORTES / "test_hermes_reel.py")
    comptes = _comptes(texte)
    assert len(comptes) >= 2 and set(comptes) == {22}, comptes
    rappels = re.findall(r"""rapport\[\s*["']rappels["']\s*\]\s*==\s*(\d+)""", texte)
    assert rappels and set(rappels) == {"10"}, rappels


def test_c12_8_test_multi_profil_nomme_la_porte():
    texte = _lire(PORTES / "test_multi_profil.py")
    assert QUALNOM in texte
    assert "PanneZones" in texte


# ---------------------------------------------------------------- C12-9, la doc


def _section_8() -> str:
    return _section(_lire(DEPOT / "docs" / "INTERFACES.md"), "## 8.")


def test_c12_9_le_paragraphe_8_dit_sept_crochets():
    s = _section_8()
    assert "sept crochets" in s
    assert "six crochets pour ce plugin depuis" not in s, (
        "le compte d'avant reste écrit"
    )


def test_c12_9_le_paragraphe_8_nomme_la_porte_et_sa_panne():
    s = _section_8()
    for mot in (MODULE, "PanneZones", "chemins.personnel", "chemins.banc_cache", "R20"):
        assert mot in s, mot


def _section_porte() -> str:
    return _section(_lire(DEPOT / "docs" / "portes.md"), "## La porte de lecture")


def test_c12_9_portes_md_a_sa_section():
    s = _section_porte()
    for mot in ("R20", "chemins.personnel", "chemins.banc_cache", "profils.orchestrateur",
                "profils.controleur"):  # fmt: skip
        assert mot in s, mot


def test_c12_9_portes_md_nomme_chaque_outil_a_chemin():
    s = _section_porte()
    for outil in (
        "read_file",
        "search_files",
        "write_file",
        "patch",
        "vision_analyze",
        "video_analyze",
        "image_generate",
        "text_to_speech",
        "yb_send_dm",
        "desktop_project",
        "cronjob_manage",
    ):
        assert outil in s, outil


def test_c12_9_portes_md_dit_la_voie_ouverte_du_terminal_du_juriste():
    s = _section_porte()
    assert "terminal" in s and "Juriste" in s and "B4" in s


def test_c12_9_portes_md_dit_la_panne():
    s = _section_porte()
    assert "PanneZones" in s and "socle" in s


def test_c12_9_le_plugin_dit_sept_crochets():
    texte = _lire(DEPOT / "plugins" / "empire" / "__init__.py")
    assert "sept crochets" in texte and "PanneZones" in texte

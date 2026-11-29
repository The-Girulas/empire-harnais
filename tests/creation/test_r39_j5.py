"""R39, part de J5 (lot L1) : l'essai à deux valeurs de `generaux.*.max_turns` et
`generaux.*.terminal`, lues par la pose de la création."""

from __future__ import annotations

from pathlib import Path

from empire_harnais.creation import pose


def test_r39_generaux__max_turns():
    # Lecteur : src/empire_harnais/creation/pose.py:34 (`generaux.<général>.max_turns`).
    fiche = {"agent.max_turns": 30}

    def refus(tours: int) -> list[str]:
        reglages = {"generaux": {"juriste": {"max_turns": tours}}}
        return pose.refus(reglages, "juriste", "juriste", fiche)

    assert refus(30) == []
    (motif,) = refus(60)
    assert "generaux.juriste.max_turns" in motif and "une seule source" in motif


def test_r39_generaux__terminal():
    # Lecteur : src/empire_harnais/creation/pose.py:82 (`generaux.<général>.terminal`).
    def posee(delai: int) -> dict:
        reglages = {"generaux": {"juriste": {"terminal": {"timeout": delai}}}}
        return pose.geste(reglages, "juriste", "juriste", Path("/foyer"))["terminal"]

    assert posee(30) == {"timeout": 30}
    assert posee(90) == {"timeout": 90}

"""R39, part de J5 (lot L1) : l'essai à deux valeurs de `citations.registres`."""

from __future__ import annotations

import os
from pathlib import Path

from empire_harnais.citations import crochet


def test_r39_citations__registres(tmp_path: Path):
    # Lecteur : src/empire_harnais/citations/crochet.py:34 (les motifs de `citations.registres`).
    ecrit = tmp_path / "registre" / "faits.md"
    ecrit.parent.mkdir()
    ecrit.write_text("x\n", encoding="utf-8")
    chemin = os.path.realpath(ecrit)

    def a_verifier(motifs: list[str]) -> list[str]:
        reglages = {"citations": {"registres": motifs}}
        return crochet.registres_a_verifier(reglages, [str(ecrit)])

    assert a_verifier([os.path.realpath(tmp_path) + "/registre/*.md"]) == [chemin]
    assert a_verifier([os.path.realpath(tmp_path) + "/autre/*.md"]) == []

"""Correction d'A1 : une carte ouverte à l'assigné vide se range de même côté instantané et côté comparateur."""

from __future__ import annotations

from . import montage_fin_a1 as M


def test_fin_a1_correction_assigne_vide_instantane_frais_sans_ecart(tmp_path):
    reg = M.reglages(tmp_path)
    ch = M.board(tmp_path)
    M.carte(ch, "t1", assigne="", cree=M.epoque(5))
    inst = M.instant(reg)
    assert inst["sources"]["tableau:default"]["valeur"]["par_assigne"] == {
        "sans_assigne": 1
    }
    assert M.module("comparer").comparer(inst, reg) == []

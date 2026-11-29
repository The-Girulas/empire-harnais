"""Correction de V2-0, bloquant 1 (V20-6) : effet.campagne nul, la dépense s'arrête au jour
de l'instantané. Un fichier du flux daté du lendemain n'entre ni dans l'instantané ni dans
le comparateur, qui rend alors sans écart."""

from __future__ import annotations

import json
from datetime import timedelta

from empire_harnais.flux import reglages as rg

from . import montage_fin_a1 as M
from . import test_v2_0_montage as V


def _lendemain(reg: dict) -> None:
    jour = (M.JOUR + timedelta(days=1)).isoformat()
    ligne = {"type": "appel_modele", "ts": f"{jour}T10:00:00+01:00", "cout_usd": 1.0}
    (rg.dossier_flux(reg) / f"{jour}.jsonl").write_text(
        json.dumps(ligne) + "\n", encoding="utf-8"
    )


def test_campagne_nulle_la_depense_s_arrete_au_jour_de_l_instantane(
    tmp_path, monkeypatch
):
    reg = V.scene(tmp_path, monkeypatch)
    attendu = M.instant(reg)["sources"]["effet"]["valeur"]
    _lendemain(reg)
    valeur = M.instant(reg)["sources"]["effet"]["valeur"]
    assert valeur["depense_usd"] == attendu["depense_usd"] == 2.5
    assert valeur["cout_par_element_usd"] == attendu["cout_par_element_usd"]


def test_campagne_nulle_le_comparateur_ne_voit_pas_d_ecart(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    _lendemain(reg)
    inst = M.instant(reg)
    ecarts = M.module("comparer").comparer(inst, reg)
    assert [e for e in ecarts if e["source"] == "effet"] == []

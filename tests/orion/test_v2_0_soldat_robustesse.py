"""Essais du soldat de V2-0 : cas que les tests de l'auteur ne nomment pas."""

from __future__ import annotations

import pytest

from . import montage_fin_a1 as M
from . import test_v2_0_montage as V


def test_souhait_qui_n_est_pas_un_texte_refuse(tmp_path):
    appels = []
    with pytest.raises(ValueError):
        M.module("demande").creer(
            M.reglages(tmp_path),
            {"titre": "T", "souhaits": [None]},
            creer_carte=lambda **k: appels.append(k),
        )
    assert appels == []


def test_une_quete_sans_table_de_liens_coupe_le_board(tmp_path, monkeypatch):
    V.poser_etat(monkeypatch, tmp_path)
    M.board(tmp_path)  # le schéma réduit, sans task_links
    inst = M.instant(V.reglages(tmp_path))
    assert inst["sources"]["tableau:default"]["statut"] == "coupee"
    assert inst["sources"]["flux"]["statut"] != "x"


def test_un_cycle_sans_racine_n_est_pas_une_quete(tmp_path, monkeypatch):
    V.poser_etat(monkeypatch, tmp_path)
    db = V.board(tmp_path)
    for ident in ("a", "b"):
        M.carte(db, ident, corps=V.entete("quete"))
    V.lien(db, "a", "b")
    V.lien(db, "b", "a")
    valeur = M.instant(V.reglages(tmp_path))["sources"]["tableau:default"]["valeur"]
    assert valeur["quetes"] == []

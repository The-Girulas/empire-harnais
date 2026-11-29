"""Essais du soldat d'A1 : une table des prix illisible coupe le flux, des réglages refusés font 503."""

from __future__ import annotations

import pytest

from empire_harnais import config

from . import montage_fin_a1 as M
from .test_fin_a1_sources import scene_flux


def test_table_des_prix_illisible_coupe_le_flux_sans_lever(tmp_path):
    scene_flux(tmp_path)
    mauvaise = tmp_path / "prix.yaml"
    mauvaise.write_text("pas: une table\n", encoding="utf-8")
    src = M.instant(M.reglages(tmp_path, {"prix": str(mauvaise)}))["sources"]["flux"]
    assert src["statut"] == "coupee"
    assert src["valeur"] is None
    assert len(src["raison"]) <= 200


def test_demande_avec_reglages_refuses_503(tmp_path, monkeypatch):
    M.installer_hermes(monkeypatch)
    reg = M.reglages(tmp_path, {"demande": {"titre_max": 0}})
    monkeypatch.setattr(M.module("api"), "reglages", lambda chemin=None: reg)
    mod = M.charger_plugin_api(monkeypatch)
    with pytest.raises(M.HTTPException) as exc:
        M.appeler(M.route(mod, "POST", "/demande"), {"titre": "X"})
    assert exc.value.status_code == 503
    assert issubclass(config.ReglagesInvalides, ValueError)

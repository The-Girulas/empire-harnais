"""`empire releve preparer|appliquer|defaire|cloturer|liste` : codes 0, 1, 2 (INTERFACES § 3)."""

from __future__ import annotations

import json

from empire_harnais.cli import main

from .test_procedure import CIBLES


def _empire(capsys, *argv) -> tuple[int, str]:
    code = main(["releve", *argv])
    return code, capsys.readouterr().out


def test_la_procedure_par_la_ligne_de_commande(
    tmp_path, source, reglages, autoriser, capsys
):
    cfg = str(tmp_path / "empire.yaml")
    code, sortie = _empire(
        capsys, "preparer", "poste", "--source", str(source), "--config", cfg
    )
    assert code == 0 and "à blanc" in sortie
    code, _ = _empire(
        capsys,
        "preparer",
        "poste",
        "--source",
        str(source),
        "--config",
        cfg,
        "--executer",
    )
    assert code == 0
    code, sortie = _empire(capsys, "appliquer", "poste", "--config", cfg)
    assert code == 1 and "profil:poste" in sortie
    autoriser(CIBLES)
    code, sortie = _empire(
        capsys,
        "appliquer",
        "poste",
        "--config",
        cfg,
        "--executer",
        "--sans-redemarrage",
    )
    assert code == 0, sortie
    assert "témoin" in sortie and "ms" in sortie
    code, sortie = _empire(capsys, "liste", "poste", "--config", cfg)
    assert code == 0 and "[x] " in sortie and "[ ] " in sortie and "[t] " in sortie
    code, sortie = _empire(
        capsys, "defaire", "poste", "--config", cfg, "--executer", "--json"
    )
    assert code == 0
    assert json.loads(sortie)["donnees"]["ecarts"] == []


def test_une_erreur_d_usage_rend_2(tmp_path, capsys):
    code, _ = _empire(
        capsys, "appliquer", "poste", "--config", str(tmp_path / "absent.yaml")
    )
    assert code == 2
    code, _ = _empire(
        capsys, "preparer", "poste", "--source", str(tmp_path / "nulle-part")
    )
    assert code == 2

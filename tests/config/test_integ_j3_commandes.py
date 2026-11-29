"""Intégration de J3, vague 2 : les commandes neuves de `empire` (C5, C6, C7).

`citations` et `diagnostics` sont des modules : ils entrent dans `MODULES`, et
`tests/config/test_interfaces.py` comme `test_j2_integration.py` (I1) les gardent. `generaux`
n'est pas un module : c'est une commande du module `controle`, posée par `COMMANDES`. Aucun de
ces deux tests ne la voit (controleur-c7.json, rapport) : ce fichier la garde.
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais import cli


def _sous_commandes() -> dict:
    return cli.construire()._subparsers._group_actions[0].choices


def test_citations_et_diagnostics_sont_des_modules_de_la_ligne_de_commande():
    assert {"citations", "diagnostics"} <= set(cli.MODULES)
    assert {"citations", "diagnostics"} <= set(_sous_commandes())


def test_generaux_est_une_commande_hors_des_modules():
    assert "generaux" not in cli.MODULES
    assert cli.COMMANDES == {"generaux": "empire_harnais.controle.generaux_cli"}
    assert "generaux" in _sous_commandes()


@pytest.mark.parametrize(
    "argv",
    [
        ["generaux", "--help"],
        ["generaux", "soul", "--help"],
        ["generaux", "outils", "--help"],
        ["generaux", "echanges", "--help"],
        ["generaux", "scripts", "--help"],
        ["citations", "verifier", "--help"],
        ["diagnostics", "verifier", "--help"],
    ],
)
def test_chaque_action_neuve_rend_0_a_help(argv, capsys):
    with pytest.raises(SystemExit) as fin:
        cli.main(argv)
    assert fin.value.code == 0
    assert capsys.readouterr().out.strip()


def test_empire_generaux_scripts_passe_par_le_point_d_entree(tmp_path, capsys):
    hermes = tmp_path / "hermes"
    (hermes / "scripts").mkdir(parents=True)
    (hermes / "config.yaml").write_text("model: {}\n", encoding="utf-8")
    cfg = tmp_path / "empire.yaml"
    cfg.write_text(
        yaml.safe_dump({"chemins": {"hermes": str(hermes)}}), encoding="utf-8"
    )
    assert cli.main(["generaux", "scripts", "--config", str(cfg)]) == 0
    assert "scripts : 0 fichier(s) lu(s)" in capsys.readouterr().out

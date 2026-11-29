"""C10-13 · Le périmètre : aucun défaut, aucune clé neuve, la commande de la simulation.

Le paquet ne pose aucun `defauts.yaml` sous `controle/` et n'ajoute aucune clé sous `controle:`,
ni au schéma ni à l'exemple. La liste des clés est celle du schéma au commit 340baeb
(`src/empire_harnais/schema/empire.schema.json`, section `controle`), écrite ici en littéral.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import yaml

from .aides import EXEMPLE, MODULE, RACINE
from .test_c10_montage import carte_simulee, ecrire_sequence

CLES_CONTROLE = {
    "adverse",
    "audit",  # V2-4, posée à l'intégration de la vague 2
    "couches_actives",
    "criteres_intensite",
    "echantillon",
    "intensite_defaut",
    "intensite_initiale_general",
    "intensite_max_bot_non_releve",
    "observation",
    "passage",
    "routine",
    "selection_aveugle",
    "zone_dangereuse",
}


def test_c10_13_aucun_defaut_ni_cle_neuve():
    """C10-13 : aucun `defauts.yaml` sous `controle/` ; les clés de `controle` au schéma et à
    l'exemple sont celles d'avant le paquet."""
    assert sorted(MODULE.rglob("defauts.yaml")) == []
    schema = json.loads(
        (RACINE / "src" / "empire_harnais" / "schema" / "empire.schema.json").read_text(
            encoding="utf-8"
        )
    )
    assert set(schema["properties"]["controle"]["properties"]) == CLES_CONTROLE
    exemple = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    assert set(exemple["controle"]) == CLES_CONTROLE


def test_c10_13_la_simulation_se_lance_par_python_m(banc, tmp_path):
    """C10-8 et C10-13 : `python -m empire_harnais.controle.simulation` joue une séquence sans
    passer par `cli.py` ; code 0, un objet JSON sur la sortie, l'historique écrit."""
    sequence = ecrire_sequence(tmp_path, {"pas": [{"tirage": [carte_simulee("p1")]}]})
    h = tmp_path / "simule.jsonl"
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("HERMES_", "EMPIRE_"))
    }
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "empire_harnais.controle.simulation",
            "--config",
            str(banc.config),
            "--sequence",
            str(sequence),
            "--historique",
            str(h),
        ],  # fmt: skip
        capture_output=True,
        text=True,
        cwd=tmp_path,
        timeout=120,
        env={**env, "PYTHONDONTWRITEBYTECODE": "1"},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert isinstance(json.loads(proc.stdout), dict)
    assert h.is_file()

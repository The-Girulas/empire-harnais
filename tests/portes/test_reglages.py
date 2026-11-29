"""Les réglages des portes par le vrai chargeur (A1) : changer empire.yaml change le comportement,
sans redémarrer ; une clé hors du schéma ferme les portes (règle 2 du chargeur, INTERFACES § 2).
"""

from __future__ import annotations

import os

import yaml

from empire_harnais import config
from empire_harnais.portes import Portes, SourceReglages

from . import kanban_hermes as kh
from .test_cloture import ENTETE_9


def _ecrire(espace, portes: dict) -> str:
    donnees = {
        "chemins": espace.reglages["chemins"],
        "garde": espace.reglages["garde"],
        "portes": portes,
    }
    chemin = espace.racine / "empire.yaml"
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    stat = chemin.stat()
    os.utime(chemin, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
    return str(chemin)


def test_les_defauts_sont_au_schema_et_charges():
    reglages = config.charger_detail(None)
    assert reglages.erreurs == []
    assert reglages.reglages["portes"]["cloture"] == [
        "kanban_complete",
        "kanban_request_review",
    ]


def test_empire_yaml_relu_quand_il_change(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    chemin = _ecrire(espace, {"cloture": ["kanban_complete"]})
    portes = Portes(espace.hermes, SourceReglages(chemin), environ={})
    args = {"task_id": "t_p9", "summary": "x"}
    assert portes.pre_tool_call(tool_name="kanban_request_review", args=args) is None
    _ecrire(espace, {"cloture": ["kanban_complete", "kanban_request_review"]})
    verdict = portes.pre_tool_call(tool_name="kanban_request_review", args=args)
    assert verdict["action"] == "block" and "sortie absente" in verdict["message"]


def test_une_cle_hors_schema_ferme_les_portes(espace):
    chemin = _ecrire(espace, {"porte_inventee": True})
    portes = Portes(espace.hermes, SourceReglages(chemin), environ={})
    verdict = portes.pre_tool_call(tool_name="kanban_complete", args={"task_id": "t"})
    assert (
        "Porte de l'Empire fermée : réglages illisibles (ReglagesInvalides"
        in verdict["message"]
    )


def test_un_fichier_nomme_absent_ferme_les_portes(espace):
    portes = Portes(
        espace.hermes, SourceReglages(espace.racine / "absent.yaml"), environ={}
    )
    verdict = portes.pre_tool_call(tool_name="write_file", args={"path": "/tmp/x"})
    assert "FileNotFoundError" in verdict["message"]

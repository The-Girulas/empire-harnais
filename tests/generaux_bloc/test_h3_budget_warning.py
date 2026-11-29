"""H3-4 (AP47) : agent.budget_warning_ratio posé, ou son absence écrite avec sa raison.

Test d'acceptation de l'auteur neuf du paquet H3, écrit avant le code
([source privée], H3-4). Le soldat ne le récrit
pas.

La clé est dans l'exemple, `hermes.agent.budget_warning_ratio: null`, sans un mot. La relève
pousse la section `hermes.agent` dans chaque profil (`releve.cles_hermes.POUSSEES_PARTOUT`) ;
une feuille nulle n'est pas posée. Le pilote tranche : une valeur dans ]0, 1[ dans l'exemple,
ou dans chaque manifeste de relève, ou la valeur nulle gardée avec sa raison écrite en
commentaire sur la ligne de la clé, dans l'exemple. Les trois issues sont acceptées ici ; aucune
n'est tenue aujourd'hui.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import yaml

DEPOT = Path(__file__).resolve().parents[2]
EXEMPLE = DEPOT / "empire.yaml"
PROFILS = DEPOT / "profils"
CLE = "budget_warning_ratio"
MOTS_DE_RAISON = 5


def _ratio_valide(valeur) -> bool:
    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and math.isfinite(valeur)
        and 0 < valeur < 1
    )


def _valeur_de_l_exemple():
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    return donnees["hermes"]["agent"].get(CLE)


def _commentaire_de_la_ligne() -> str:
    lignes = [
        ligne
        for ligne in EXEMPLE.read_text(encoding="utf-8").splitlines()
        if re.match(rf"^\s+{CLE}\s*:", ligne)
    ]
    assert len(lignes) == 1, lignes
    _, _, commentaire = lignes[0].partition("#")
    return commentaire.strip()


def _manifestes_qui_le_posent() -> tuple[list[str], list[str]]:
    poses, tous = [], []
    for chemin in sorted(PROFILS.glob("*/releve.yaml")):
        tous.append(chemin.parent.name)
        donnees = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
        reglages = donnees.get("reglages") or {}
        if _ratio_valide(reglages.get(f"agent.{CLE}")):
            poses.append(chemin.parent.name)
    return poses, tous


def test_h3_4_la_cle_est_posee_ou_son_absence_a_sa_raison():
    valeur = _valeur_de_l_exemple()
    if _ratio_valide(valeur):
        return
    poses, tous = _manifestes_qui_le_posent()
    if tous and poses == tous:
        return
    assert valeur is None, f"hermes.agent.{CLE} : {valeur!r}, ni nul ni dans ]0, 1["
    raison = _commentaire_de_la_ligne()
    assert len(raison.split()) >= MOTS_DE_RAISON, (
        f"hermes.agent.{CLE} reste nul sans sa raison écrite sur sa ligne "
        f"(commentaire : {raison!r}) ; manifestes qui le posent : {poses} sur {tous}"
    )

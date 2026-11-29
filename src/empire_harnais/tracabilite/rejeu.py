"""R95 : le rejeu. L'état tenu se compare à l'état recalculé ; `tenir` écrit l'état calculé."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg

from . import explications as ex
from . import reglages as rt
from .etat import calculer, comparer


def _cible(reglages: dict[str, Any]) -> Path:
    brut = rt.chemin_ou_nul(reglages, rt.CLE_TENU)
    if brut is None:
        raise ValueError(f"{rt.CLE_TENU} : fichier de l'état tenu non réglé")
    return rt.resoudre(reglages, brut)


def _lire_tenu(chemin: Path) -> Any:
    if not chemin.is_file():
        raise ValueError(f"{rt.CLE_TENU} : fichier de l'état tenu introuvable")
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erreur:
        raise ValueError(f"{rt.CLE_TENU} : état tenu illisible") from erreur


def rejouer(reglages: dict[str, Any]) -> dict[str, Any]:
    """Compare l'état tenu à l'état recalculé ; il n'écrit rien."""
    tenu = _lire_tenu(_cible(reglages))
    table = ex.charger(reglages)["rejeu"]
    calcule, illisibles = calculer(reglages)
    ecarts = comparer(tenu, calcule)
    cles = ["/".join(e["chemin"]) for e in ecarts]
    restantes, expliques, sans_objet = ex.appliquer("rejeu", cles, table)
    gardees = set(restantes)
    return {
        "calcule": calcule,
        "ecarts": [e for e, c in zip(ecarts, cles) if c in gardees],
        "expliques": expliques,
        "explications_sans_objet": sans_objet,
        "lignes_illisibles": illisibles,
    }


def tenir(reglages: dict[str, Any]) -> Path:
    """Écrit l'état calculé au fichier de `tracabilite.rejeu.tenu` ; rend ce chemin."""
    cible = _cible(reglages)
    if rt.sous(cible, rg.dossier_hermes(reglages).resolve()):
        raise ValueError(f"{rt.CLE_TENU} : une cible sous chemins.hermes est refusée")
    etat, _ = calculer(reglages)
    texte = json.dumps(etat, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    cible.parent.mkdir(parents=True, exist_ok=True)
    temporaire = cible.with_name(f".{cible.name}.tmp")
    temporaire.write_text(texte, encoding="utf-8")
    os.replace(temporaire, cible)
    return cible

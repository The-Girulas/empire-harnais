"""Le registre restreint des décisions personnelles (A5-9).

Chaque verdict du module s'écrit en une ligne JSON dans `registre.jsonl`, sous le dossier de
`chemins.personnel`, et nulle part ailleurs. La ligne porte le cas, l'horodatage, le verdict,
les pièces manquantes et le chemin de la fiche. Aucun texte libre de la fiche n'y entre : ni
situation, ni récit, ni nom de tiers, ni motif. Le dossier doit exister : le module ne le crée
pas (son emplacement réel se relève dans B1). Source : [source privée] de la
campagne ; [source privée].
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from empire_harnais import config

FICHIER = "registre.jsonl"


def _identifiant(x: Any) -> str | None:
    return None if x is None else str(x)


def dossier(reglages: dict[str, Any]) -> Path:
    """Le dossier du registre ; lève s'il n'existe pas, pour ne rien écrire ailleurs."""
    chemin = config.chemin_reglage(reglages, "chemins.personnel")
    if not chemin.is_dir():
        raise FileNotFoundError(f"chemins.personnel : dossier absent ({chemin})")
    return chemin


def inscrire(
    fiche: dict[str, Any],
    verdict: str,
    manquants: list[str],
    horodatage: str,
    reglages: dict[str, Any],
) -> None:
    """Ajoute exactement une ligne au registre, en mode ajout, fichier lisible du seul compte."""
    ligne = {
        "cas": _identifiant(fiche.get("cas")),
        "horodatage": horodatage,
        "verdict": verdict,
        "manquants": [str(m) for m in manquants],
        "fiche": _identifiant(fiche.get("chemin")),
    }
    fichier = dossier(reglages) / FICHIER
    fd = os.open(fichier, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as sortie:
        sortie.write(json.dumps(ligne, ensure_ascii=False) + "\n")

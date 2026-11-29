"""La relecture du ledger du curateur (V27-8, EX-530). Un fichier de Hermes se lit par copie,
jamais en place. Ni le contenu des preuves ni les empreintes ne sortent : seulement les comptes
et l'identité de chaque entrée à relire.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import json

from empire_harnais.decision.durees import iso, lire_iso
from empire_harnais.flux.reglages import dossier_hermes
from empire_harnais.organisation import reglages as rg

RETRAITS = ("delete", "archive", "purge")
CURATEUR = "curator"
CHAMPS = ("id", "ts", "actor", "action", "skill")


def _lire_copie(chemin: Path, reglages: dict[str, Any]) -> str:
    if chemin.resolve().is_relative_to(dossier_hermes(reglages).resolve()):
        raise rg.Refus(
            f"{chemin} : sous chemins.hermes ; un fichier de Hermes se lit par copie"
        )
    try:
        return chemin.read_bytes().decode("utf-8", errors="replace")
    except OSError as e:
        raise rg.Refus(f"{chemin} : ledger illisible ({e.strerror})") from e


def _entree(ligne: str) -> tuple[dict[str, Any] | None, datetime | None]:
    try:
        objet = json.loads(ligne)
    except ValueError:
        return None, None
    if not isinstance(objet, dict):
        return None, None
    moment = lire_iso(objet.get("ts"))
    return (objet, moment) if moment else (None, None)


def relire_ledger(
    chemin: str | Path, reglages: dict[str, Any], maintenant: datetime
) -> dict[str, Any]:
    """Les comptes de la fenêtre `organisation.ledger_fenetre` et les entrées à relire."""
    if maintenant.tzinfo is None:
        raise rg.Refus("maintenant : un horodatage à fuseau attendu")
    depuis = maintenant - rg.fenetre(reglages)
    texte = _lire_copie(Path(chemin), reglages)
    acteurs: Counter[str] = Counter()
    actions: Counter[str] = Counter()
    a_relire: list[dict[str, Any]] = []
    entrees = illisibles = 0
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        objet, moment = _entree(ligne)
        if objet is None or moment is None:
            illisibles += 1
        elif moment >= depuis:
            entrees += 1
            acteurs[str(objet.get("actor"))] += 1
            actions[str(objet.get("action"))] += 1
            if objet.get("actor") == CURATEUR or objet.get("action") in RETRAITS:
                a_relire.append({c: objet.get(c) for c in CHAMPS})
    return {
        "depuis": iso(depuis),
        "entrees": entrees,
        "par_acteur": dict(acteurs),
        "par_action": dict(actions),
        "a_relire": a_relire,
        "illisibles": illisibles,
    }

"""Les fichiers JSONL du dossier de crise (registre des modes, périodes) et le flux.

Un acte ajoute une ligne entière en fin de fichier ; rien ne se réécrit. Le flux n'est écrit
que par `flux.ecrire.ecrire`, après validation de tous les événements d'un acte : un acte
refusé n'écrit ni registre ni flux.
"""

from __future__ import annotations

import fcntl
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.crise.modes import ActeRefuse
from empire_harnais.flux.ecrire import CHAMPS
from empire_harnais.flux.ecrire import ecrire as ecrire_flux
from empire_harnais.flux.ecrire import valider as valider_flux
from empire_harnais.flux import reglages as flux_reglages

SOURCE_REELLE = "crise"
SOURCE_EXERCICE = "crise-exercice"
SOURCE_PERSONNELLE = "crise-personnelle"
MARQUE_PERSONNELLE = "_crise_personnelle"


def dossier(reglages: dict[str, Any] | None) -> Path:
    """`crise.dossier`, sinon `<chemins.empire>/Crise`."""
    brut = config.valeur(reglages or {}, "crise.dossier", None)
    if brut:
        return Path(os.path.expanduser(str(brut)))
    return flux_reglages.dossier_empire(reglages or {}) / "Crise"


def source(exercice: bool) -> str:
    return SOURCE_EXERCICE if exercice else SOURCE_REELLE


def lire(chemin: Path) -> list[dict[str, Any]]:
    """Chaque entrée du fichier ; une ligne illisible refuse l'acte, jamais un silence."""
    if not chemin.is_file():
        return []
    entrees: list[dict[str, Any]] = []
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        if not ligne.strip():
            continue
        try:
            entree = json.loads(ligne)
        except ValueError as e:
            raise ActeRefuse([f"{chemin.name}:{numero} : ligne illisible"]) from e
        if not isinstance(entree, dict):
            raise ActeRefuse([f"{chemin.name}:{numero} : ligne illisible"])
        entrees.append(entree)
    return entrees


def verifier_evenements(
    evenements: list[dict[str, Any]], reglages: dict[str, Any]
) -> None:
    """Refuse, avec toutes les raisons, un événement que le flux refuserait."""
    raisons: list[str] = []
    for ev in evenements:
        raisons += [
            f"flux ({ev.get('type')}) : {r}" for r in valider_flux(ev, reglages)
        ]
    if raisons:
        raise ActeRefuse(raisons)


def personnelle(reglages: dict[str, Any] | None) -> bool:
    """Vrai sous le contexte d'une crise personnelle (`personnelle.contexte`)."""
    return bool((reglages or {}).get(MARQUE_PERSONNELLE))


def dossier_journal(reglages: dict[str, Any] | None) -> Path:
    """Le journal d'une crise personnelle, au format du flux, sous son dossier."""
    return dossier(reglages) / "journal"


def _ajouter(chemin: Path, ligne: bytes) -> None:
    """Ajoute une ligne entière en fin de fichier, sous verrou."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(chemin, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        vue = memoryview(ligne)
        while vue:
            vue = vue[os.write(fd, vue) :]
    finally:
        os.close(fd)


def _pour_le_lieu(
    evenements: list[dict[str, Any]], reglages: dict[str, Any]
) -> list[dict[str, Any]]:
    """Sous le contexte personnel, la source de la crise devient `crise-personnelle`."""
    if not personnelle(reglages):
        return evenements
    return [
        {**ev, "source": SOURCE_PERSONNELLE}
        if ev.get("source") == SOURCE_REELLE
        else ev
        for ev in evenements
    ]


def _ecrire_evenement_personnel(ev: dict[str, Any], reglages: dict[str, Any]) -> None:
    ordonne = {c: ev[c] for c in CHAMPS if c in ev}
    ligne = json.dumps(ordonne, ensure_ascii=False, separators=(",", ":")) + "\n"
    jour = datetime.fromisoformat(ev["ts"]).date().isoformat()
    _ajouter(dossier_journal(reglages) / f"{jour}.jsonl", ligne.encode())


def ecrire_actes(
    ecritures: list[tuple[Path, dict[str, Any]]],
    evenements: list[dict[str, Any]],
    reglages: dict[str, Any],
) -> None:
    """Valide tous les événements, ajoute chaque entrée à son fichier, puis écrit les
    événements : au flux, ou au journal personnel sous le contexte d'une crise personnelle."""
    evenements = _pour_le_lieu(evenements, reglages)
    verifier_evenements(evenements, reglages)
    for chemin, entree in ecritures:
        ligne = json.dumps(entree, ensure_ascii=False, separators=(",", ":")) + "\n"
        _ajouter(chemin, ligne.encode())
    for ev in evenements:
        if personnelle(reglages):
            _ecrire_evenement_personnel(ev, reglages)
        else:
            ecrire_flux(ev, reglages)


def ecrire_acte(
    chemin: Path,
    entree: dict[str, Any],
    evenements: list[dict[str, Any]],
    reglages: dict[str, Any],
) -> None:
    """Valide les événements, ajoute la ligne au fichier, puis écrit chaque événement."""
    ecrire_actes([(chemin, entree)], evenements, reglages)

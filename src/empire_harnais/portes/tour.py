"""Le tour réel d'une porte (EX-058, reste d'A2) : compté par carte et par porte.

Tour réel = 1 + les changements demandés sur la carte (`changes_requested`,
hermes_cli/kanban_db.py:3459-3469) + les refus de la porte elle-même. Un refus du crochet ne
laisse aucun `task_event` qui le marque comme tel : il se tient au flux (ligne `type: porte`,
`statut: bloque`) et se relit ici, depuis le jour où la carte est née (`tasks.created_at`).
Chaque refus compte un tour : la boucle de retour est repassée.

Une sortie dont `tour` diffère du tour réel est refusée ; au-delà de la borne du patron
(`patron.boucle_max_tours`, ou `patron.p4_tours_max` à P4 : patron/controle_etape.py, `_boucle`),
la porte refuse et le dit : la carte remonte à l'orchestrateur.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from empire_harnais.flux.reglages import dossier_flux
from empire_harnais.patron.documents import ErreurDocument, lire_document
from empire_harnais.patron.passation import chemin_sortie
from empire_harnais.patron.reglages import lire as lire_patron

from .carte import Carte
from .refus import STATUT_FLUX, TYPE_FLUX


def _jour(nom: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(nom)
    except ValueError:
        return None


def refus_au_flux(reglages: dict[str, Any], carte: str, porte: str, depuis: int) -> int:
    """Les refus de cette porte pour cette carte, relus au flux depuis la naissance de la carte."""
    dossier = dossier_flux(reglages)
    if not dossier.is_dir():
        return 0
    premier = dt.date.fromtimestamp(depuis) - dt.timedelta(days=1)
    total = 0
    for fichier in sorted(dossier.glob("*.jsonl")):
        jour = _jour(fichier.stem)
        if jour is None or jour < premier:
            continue
        total += _compter(fichier, carte, porte)
    return total


def _compter(fichier: Path, carte: str, porte: str) -> int:
    total = 0
    with open(fichier, encoding="utf-8") as f:
        for brute in f:
            try:
                ligne = json.loads(brute)
            except ValueError:
                continue
            if (
                isinstance(ligne, dict)
                and ligne.get("carte") == carte
                and ligne.get("porte") == porte
                and ligne.get("type") == TYPE_FLUX
                and ligne.get("statut") == STATUT_FLUX
            ):
                total += 1
    return total


def _tour_declare(arguments: dict[str, Any]) -> int | None:
    chemin = chemin_sortie(arguments)
    if chemin is None:
        return None
    try:
        tour = lire_document(chemin).get("tour")
    except ErreurDocument:
        return None  # la passation dit déjà que la sortie est illisible
    return tour if isinstance(tour, int) and not isinstance(tour, bool) else None


def borne(reglages: dict[str, Any], porte: str) -> Any:
    cle = "patron.p4_tours_max" if porte == "P4" else "patron.boucle_max_tours"
    return lire_patron(reglages, cle)


def manques(
    reglages: dict[str, Any], carte: Carte, porte: str, arguments: dict[str, Any]
) -> list[str]:
    """Ce qui manque au tour : un tour déclaré qui ment, ou la borne de boucle dépassée."""
    refus = refus_au_flux(reglages, carte.id, porte, carte.cree_le)
    reel = 1 + carte.changements + refus
    sortie = []
    declare = _tour_declare(arguments)
    if declare is not None and declare != reel:
        sortie.append(
            f"tour déclaré {declare}, tour réel {reel} à la porte {porte} "
            f"({carte.changements} changement(s) demandé(s), {refus} refus de la porte) ; "
            f"un refus compte un tour : au prochain passage : tour {reel + 1}"
        )
    limite = borne(reglages, porte)
    if isinstance(limite, int) and not isinstance(limite, bool) and reel > limite:
        sortie.append(
            f"boucle bornée : tour réel {reel} au-delà de {limite} à la porte {porte}, "
            "remonter à l'orchestrateur (kanban_block)"
        )
    return sortie

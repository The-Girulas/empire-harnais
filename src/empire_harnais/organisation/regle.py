"""La règle de la Maréchale : l'événement, le compte par domaine, la carte à ouvrir
(V27-4 à V27-6, EX-147). Le module ne lance rien : la routine de suivi joue l'argv.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux.reglages import dossier_flux
from empire_harnais.organisation import reglages as rg

TETE = 2000  # le juge du goal mode lit les 2000 premiers caractères d'une carte
_DOMAINE = re.compile(r"\[domaine:([a-z0-9][a-z0-9_-]{0,63})\]")
OUTILS = "[outils]"
TYPE = "coordination"
SOURCE = "marechale"


def evenement_coordination(
    corps: str, carte: str, profil: str, reglages: dict[str, Any]
) -> dict[str, str] | None:
    """L'événement d'une carte que l'orchestrateur a traitée lui-même, ou `None`."""
    if profil != rg.orchestrateur(reglages) or not isinstance(corps, str):
        return None
    tete = corps[:TETE]
    trouve = _DOMAINE.search(tete)
    if trouve is None:
        return None
    return {
        "type": TYPE,
        "source": SOURCE,
        "profil": profil,
        "carte": carte,
        "etape": trouve.group(1),
        "statut": "outils" if OUTILS in tete else "main",
    }


def _lignes(fichier: Path) -> list[dict[str, Any]]:
    try:
        texte = fichier.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    evenements = []
    for ligne in texte.splitlines():
        try:
            objet = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(objet, dict) and objet.get("type") == TYPE:
            evenements.append(objet)
    return evenements


def lire_coordinations(reglages: dict[str, Any]) -> list[dict[str, Any]]:
    """Les événements `coordination` de chaque `*.jsonl` du flux ; `[]` sans dossier."""
    dossier = dossier_flux(reglages)
    if not dossier.is_dir():
        return []
    evenements: list[dict[str, Any]] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        evenements += _lignes(fichier)
    return evenements


def _titre(sorte: str, domaine: str, compte: int) -> str:
    if sorte == "general":
        return (
            f"Recruter un général pour le domaine {domaine} : {compte} cartes "
            "traitées à la main, revenues avec leurs outils"
        )
    return (
        f"Écrire un playbook pour le domaine {domaine} : {compte} cartes "
        "traitées à la main"
    )


def propositions(
    evenements: list[dict[str, Any]], reglages: dict[str, Any]
) -> list[dict[str, Any]]:
    """Une proposition par domaine dont le compte atteint `organisation.marechale_seuil`."""
    seuil = rg.entier(reglages, rg.CLE_SEUIL)
    chef = rg.orchestrateur(reglages)
    cartes: dict[str, set[str]] = {}
    outils: set[str] = set()
    for e in evenements:
        domaine, carte = e.get("etape"), e.get("carte")
        if e.get("type") != TYPE or e.get("profil") != chef:
            continue
        if not isinstance(domaine, str) or not isinstance(carte, str):
            continue
        cartes.setdefault(domaine, set()).add(carte)
        if e.get("statut") == "outils":
            outils.add(domaine)
    resultat = []
    for domaine in sorted(cartes):
        compte = len(cartes[domaine])
        if compte < seuil:
            continue
        sorte = "general" if domaine in outils else "playbook"
        resultat.append(
            {
                "domaine": domaine,
                "compte": compte,
                "sorte": sorte,
                "titre": _titre(sorte, domaine, compte),
                "cle": f"marechale-{sorte}-{domaine}",
            }
        )
    return resultat


def commande_carte(proposition: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    """L'argv de `hermes kanban create` de la carte de la proposition ; rien n'est lancé."""
    boards = config.valeur(reglages, "boards.production", None)
    if not boards:
        boards = config.du_socle("boards.production")
    return [
        *config.commande_hermes(reglages),
        "kanban",
        "--board",
        str(boards[0]),
        "create",
        str(proposition["titre"]),
        "--assignee",
        rg.orchestrateur(reglages),
        "--idempotency-key",
        str(proposition["cle"]),
    ]

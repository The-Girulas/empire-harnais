"""Le rendu de la SOUL : le gabarit `gabarit.md`, rempli avec les réglages chargés.

Le rendu exige ses onze clés (`cles.CLES_DU_RENDU`) ; un manque est nommé, rien n'est rendu.
La SOUL rendue passe ensuite les contrôles de `verifier` sous les mêmes réglages : une SOUL que
`verifier` refuserait n'est jamais rendue.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from string import Template
from typing import Any

from empire_harnais.marechale import cles
from empire_harnais.marechale.soul import Bornes, motifs_de_refus

GABARIT = Path(__file__).resolve().with_name("gabarit.md")
# Les destinations des niveaux d'alerte, par clé.
DESTINATIONS = (
    (cles.ALERTES_DISCORD, "Discord, par la Vigie"),
    (cles.ALERTES_BRIEFING, "le briefing"),
    (cles.ALERTES_REGISTRE, "le registre"),
)


@dataclass(frozen=True)
class Rendu:
    """Le texte de la SOUL, ou les motifs qui l'ont refusée."""

    texte: str | None
    motifs: tuple[str, ...]


def bornes(valeurs: dict[str, Any]) -> Bornes:
    """Les bornes de `verifier`, tirées des valeurs lues."""
    return Bornes(
        pages=valeurs[cles.PAGES],
        noyau=tuple(valeurs[cles.NOYAU]),
        plafond=valeurs[cles.PLAFOND],
        seuil=valeurs[cles.SEUIL],
    )


def _campagne(board: str | None) -> str:
    if board is None:
        return "Aucune campagne n'est en cours : aucun board de campagne."
    return f"Les cartes de la campagne vont au board `{board}`."


def _niveaux(valeurs: dict[str, Any]) -> str:
    return "\n".join(
        f"- {niveau} : {destination}."
        for cle, destination in DESTINATIONS
        for niveau in valeurs[cle]
    )


def _champs(valeurs: dict[str, Any]) -> dict[str, str]:
    salons = valeurs[cles.SALONS]
    resume = valeurs[cles.RESUME]
    synthese = valeurs[cles.SYNTHESE]
    pointeur = synthese["pointeur"] is True
    return {
        "plafond": str(valeurs[cles.PLAFOND]),
        "noyau": ", ".join(valeurs[cles.NOYAU]),
        "salons_min": str(salons["bots"]["min"]),
        "salons_max": str(salons["bots"]["max"]),
        "salons_tours": str(salons["tours_max"]),
        "campagne": _campagne(valeurs[cles.CAMPAGNE]),
        "resume_min": str(resume["min"]),
        "resume_max": str(resume["max"]),
        "lignes": str(synthese["lignes"]),
        "pointeur": "avec le chemin de l'artefact en pointeur"
        if pointeur
        else "sans pointeur",
        "seuil": str(valeurs[cles.SEUIL]),
        "niveaux": _niveaux(valeurs),
    }


def rendre(reglages: dict[str, Any]) -> Rendu:
    """La SOUL rendue des réglages chargés, ou les motifs du refus."""
    valeurs, manques = cles.lire(reglages, cles.CLES_DU_RENDU)
    if manques:
        return Rendu(None, tuple(manques))
    gabarit = Template(GABARIT.read_text(encoding="utf-8"))
    texte = gabarit.substitute(_champs(valeurs))
    motifs = motifs_de_refus(texte, bornes(valeurs))
    return Rendu(None if motifs else texte, tuple(motifs))

"""R-6 : le dossier qui va au Monarque."""

from __future__ import annotations

from typing import Any

from empire_harnais.controle._commun import masquer, motifs

from .commun import DOSSIER, Refus
from .etat import etat

PHASES = ("dossier", "go_demande", "go_donne")


def premiere_ligne(e: dict) -> str:
    n = len(e["non_levees"])
    ligne = (
        f"{DOSSIER} carte {e['carte']} ; tours {e['tours_faits']}/{e['tours_max']} ; "
        f"objections non levées : {n}"
    )
    if n:
        ligne += f" ({', '.join(e['non_levees'])})"
    return ligne


def dossier(show: dict[str, Any], reglages: dict[str, Any]) -> str:
    e = etat(show, reglages)
    if e["phase"] not in PHASES:
        raise Refus(f"phase {e['phase']} : le dossier attend la fin des tours")
    lignes = [premiere_ligne(e), "", "## Objections non levées"]
    for o in e["objections"]:
        if not o["levee"]:
            lignes.append(f"- [{o['id']}] (tour {o['tour']}) {o['texte']}")
            lignes.append(
                f"  Réponse de l'exécutant : {o['reponse'] or 'aucune réponse'}"
            )
    lignes += ["", "## Objections levées"]
    for o in e["objections"]:
        if o["levee"]:
            lignes.append(f"- [{o['id']}] (tour {o['tour']}) {o['texte']}")
    lignes += [
        "",
        "## Les tours",
        f"- {e['tours_faits']} faits sur {e['tours_max']} ; relecteur {e['controleur']} ; exécutant {e['executant']}",
    ]
    return masquer("\n".join(lignes) + "\n", motifs(reglages))

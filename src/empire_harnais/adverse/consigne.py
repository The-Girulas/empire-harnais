"""R-10 : la consigne de chaque rôle, rendue avec les réglages."""

from __future__ import annotations

from typing import Any

from . import reglages as rg

CONTROLEUR = (
    "Revue adverse d'une carte sensible, <N> tours au plus. Tu es le Contrôleur : tu objectes, "
    "tu ne produis rien. À chaque tour, lis la carte, l'artefact et les réponses de "
    "l'exécutant. Écris tes objections par kanban_comment, une par ligne : "
    "[objection:<id>] <texte>. Lève une objection résolue par une ligne [levee:<id>]. Puis rends "
    "la carte par kanban_request_changes, même sans objection et même au dernier tour ; jamais "
    "kanban_complete. Aucune objection est une réponse valide. Après le dernier tour, les "
    "objections non levées vont à {{appel}} avec le dossier, pour le go."
)
EXECUTANT = (
    "Revue adverse d'une carte sensible, <N> tours au plus. Tu es l'exécutant : tu prépares, tu "
    "n'agis pas avant le go. Prépare, puis kanban_request_review(reviewer=<C>). Au retour, "
    "réponds à chaque objection par kanban_comment, une ligne par objection : "
    "[reponse:<id>] <texte> ; corrige ; redemande la revue s'il reste des tours et des "
    "objections. Revue finie, forme le dossier par empire adverse dossier (sans terminal : "
    "l'outil empire_adverse, action dossier), poste-le tel quel "
    "par kanban_comment (première ligne [adverse:dossier]), puis kanban_block avec "
    "kind needs_input et le marqueur du go. Le go vient de {{appel}} seul."
)


def consigne(role: str, reglages: dict[str, Any]) -> str:
    if role == "controleur":
        gabarit = CONTROLEUR
    elif role == "executant":
        gabarit = EXECUTANT
    else:
        raise ValueError(f"rôle inconnu : {role} ; controleur ou executant attendu")
    texte = gabarit.replace("<N>", str(rg.tours(reglages)))
    return texte.replace("<C>", rg.controleur(reglages))

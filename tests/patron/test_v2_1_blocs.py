"""V2-1 : les blocs valides partagés par les tests du paquet (aucun test ici).

Spécification : [source privée] (campagne).
Chaque essai part d'une sortie complète (les sorties valides de `exemples.py`, plus les blocs
neufs de V2-1, posés ici par-dessus ce que portent les exemples) et n'en retire ou n'en fausse
qu'un élément : le refus ne tient qu'à lui.
"""

from __future__ import annotations

import copy
import importlib
from types import ModuleType

from .exemples import REGLAGES

PORTES = [f"P{i}" for i in range(10)]

# Les réglages d'essai de V2-1 : le Monarque (P8), le Contrôleur (V21-11) et l'orchestrateur
# (V21-5) nommés, des noms neutres.
REGLAGES_V21 = {
    **REGLAGES,
    "profils": {"controleur": "controleur", "orchestrateur": "orchestrateur"},
}

CONTRAT_FIN = {
    "resultat": "un rythme écrit et essayé",
    "verification": ["le fichier rythme.md existe", "sept jours notés au journal"],
    "contraintes": ["deux heures par jour au plus"],
    "perimetre": "le trimestre, sans les rôles",
    "arret": "dès que les deux critères tiennent, ou au bout d'une semaine",
}

PASSATION = {
    "etat": "termine",
    "resume": "le rythme est écrit et essayé une semaine",
    "fichiers_changes": ["rythme.md", "journal.md"],
    "verification": "test -f rythme.md, vu rouge puis vert",
    "dependances": [],
    "notes_reprise": "relire rythme.md, puis le journal de la semaine",
    "risque_residuel": "la tenue au delà d'une semaine n'est pas mesurée",
}

ESTIMATION = {
    "conclusions": ["le rythme tient"],
    "recommandations": ["le garder un mois"],
    "faits": [{"enonce": "sept jours notés", "preuve": "journal.md, lignes 1 à 7"}],
    "hypotheses": [
        {
            "enonce": "le rythme tient un mois",
            "proprietaire": "pilote",
            "expire_le": "2026-12-31",
            "origine": "compte rendu du soldat",
        }
    ],
    "etat_reference": {
        "reference": "le plan du 28",
        "ecart": "conforme",
        "detail": "aucun écart",
    },
    "risques": ["la fatigue en fin de mois"],
    "mise_a_jour": {"le": "2026-11-29", "motif": "porte"},
}

CLASSEMENT = {
    "forme": "sequentielle",
    "moteur": "expert",
    "portes": list(PORTES),
    "roles_decision": {
        "recommande": "pilote",
        "consent": [],
        "decide": "orchestrateur",
    },
}

VERSION_REVERSIBLE = {
    "cherchee": "un essai d'une semaine avant l'engagement",
    "retenue": False,
}

ARRET = {"regle": "saturation", "constat": "deux passes sans option neuve"}

QUESTIONS = {
    "par": "controleur",
    "reponses": [
        {"question": "qui tient le registre ?", "sort": "ticket", "ticket": "Q3"},
        {
            "question": "faut-il un budget ?",
            "sort": "refus",
            "raison": "hors du périmètre",
        },
    ],
}


def c(v):
    """Une copie profonde : aucun essai ne touche un bloc partagé."""
    return copy.deepcopy(v)


def complete(n: int, sorties: dict[int, dict], niveau: str | None = None) -> dict:
    """La sortie valide de l'étape `n`, avec les blocs neufs de V2-1 ; `niveau` la déplace."""
    s = c(sorties[n])
    if niveau is not None:
        s["niveau"] = niveau
    if n == 1:
        s.update(c(CLASSEMENT))
    elif n == 4:
        s["questions_manquantes"] = c(QUESTIONS)
    elif n == 6:
        s["version_reversible"] = c(VERSION_REVERSIBLE)
        s["arret"] = c(ARRET)
    elif n == 7:
        for carte in s["cartes"]:
            carte["contrat_fin"] = c(CONTRAT_FIN)
    elif n == 9:
        s["passation"] = c(PASSATION)
        s["estimation"] = c(ESTIMATION)
    elif n == 12:
        s["passation"] = c(PASSATION)
    return s


def nomme(manques: list[str], fragment: str) -> bool:
    return any(fragment in m for m in manques)


def module(nom: str) -> ModuleType:
    """Le module neuf du patron, importé au test : son absence rougit le test, pas le fichier."""
    return importlib.import_module(f"empire_harnais.patron.{nom}")

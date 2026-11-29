"""H3-3 (AP46) : l'outil `empire_adverse`, la revue adverse pour un profil sans terminal.

Un profil sans terminal (la Poste), ou un conteneur sans le harnais, ne peut pas lancer
`empire adverse dossier` ni `empire adverse consigne`. Le plugin `empire` enregistre cet outil
dans la passerelle, où le harnais se charge : il rend le même objet JSON que la ligne de
commande. L'action `dossier` lit la carte du worker dans la base du Tableau, en lecture seule,
comme la porte du go. L'outil ne lève jamais : toute panne rend un objet qui porte `erreur`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from empire_harnais.controle._commun import masquer, motifs
from empire_harnais.irreversible.carte import base_du_worker

from .commun import Refus
from .consigne import consigne
from .dossier import dossier
from .porte import lire_carte

NOM = "empire_adverse"
ACTIONS = ("dossier", "consigne")
ROLES = ("controleur", "executant")


def _dossier(params: dict, reglages: dict, environ: Mapping[str, str]) -> dict:
    carte = str(params.get("carte") or environ.get("HERMES_KANBAN_TASK") or "").strip()
    if not carte:
        return {"erreur": "carte absente : ni `carte`, ni HERMES_KANBAN_TASK"}
    base = base_du_worker(reglages, environ)
    show = lire_carte(reglages, base, carte)
    try:
        return {"carte": carte, "dossier": dossier(show, reglages)}
    except Refus as refus:
        return {"refus": str(refus)}


def _faire(params: Any, reglages: dict, environ: Mapping[str, str]) -> dict:
    if not isinstance(params, dict) or not params:
        return {"erreur": "demande vide : action dossier ou consigne attendue"}
    action = params.get("action")
    if action == "consigne":
        role = params.get("role")
        if role not in ROLES:
            return {"erreur": f"rôle inconnu : {role!r} ; controleur ou executant"}
        return {"role": role, "consigne": consigne(role, reglages)}
    if action == "dossier":
        return _dossier(params, reglages, environ)
    return {"erreur": f"action inconnue : {action!r} ; dossier ou consigne"}


def appeler(params: Any, source: Any, environ: Mapping[str, str]) -> str:
    """Le texte JSON de la réponse. `source()` rend les réglages ; ne lève jamais."""
    compiles: list = []
    try:
        reglages = source()
        compiles = motifs(reglages)
        objet = _faire(params, reglages, environ)
    except Refus as refus:
        objet = {"refus": str(refus)}
    except Exception as e:  # noqa: BLE001 (un outil qui lève laisse l'agent sans réponse)
        objet = {"erreur": f"{type(e).__name__} : {str(e)[:400]}"}
    return masquer(json.dumps(objet, ensure_ascii=False, indent=2), compiles)

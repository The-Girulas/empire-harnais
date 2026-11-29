"""Les réglages des gardes : la table `gardes` fusionnée sur les défauts, puis validée.

Aucun `defauts.yaml` tant que le schéma partagé n'a pas la clé `gardes` : l'intégration la pose
(`config.defauts_modules` refuserait le fichier sinon). Aucune énumération ni nom d'instance ici :
les statuts, les profils et le programme viennent d'`empire.yaml`.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

NATURES_DE_HERMES = ["dependency", "needs_input", "capability", "transient"]

DEFAUTS: dict[str, Any] = {
    "flux": True,
    "delai_s": 5,
    "fin_sans_action": {
        "hors_actions": [
            "kanban_complete",
            "kanban_request_review",
            "kanban_block",
            "kanban_heartbeat",
            "kanban_comment",
        ]
    },
    "carte_finie": {
        "etats": ["done", "archived"],
        "outils": [
            "kanban_complete",
            "kanban_block",
            "kanban_request_review",
            "kanban_request_changes",
            "kanban_schedule",
            "kanban_unblock",
            "kanban_heartbeat",
            "kanban_attach",
            "kanban_attach_url",
            "kanban_link",
        ],
        "verbes": [
            "complete",
            "block",
            "unblock",
            "schedule",
            "request-review",
            "request-changes",
            "reopen-review",
            "edit",
            "assign",
            "reassign",
            "promote",
            "claim",
            "heartbeat",
            "link",
        ],
    },
    "blocage": {"natures": list(NATURES_DE_HERMES)},
    "avant_p5": {"derniere_etape": 8},
    "skill_manage": {"permis": None},
    "enumerations": [],
    "carte_neuve": {"intention": ["But", "État final", "Ce qu'on ne fait pas"]},
}

_TEXTES = {"type": "array", "items": {"type": "string"}}
_TEXTES_PLEINS = {"type": "array", "items": {"type": "string", "pattern": ".+"}}

FRAGMENT: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "description": "Les gardes du plugin empire (V2-2).",
    "properties": {
        "flux": {"type": "boolean"},
        # Le validateur partagé n'a pas de minimum exclusif : 0.001 borne par le bas ce que
        # `lire` refuse à zéro.
        "delai_s": {"type": "number", "minimum": 0.001, "maximum": 25},
        "fin_sans_action": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"hors_actions": _TEXTES},
        },
        "carte_finie": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "etats": {**_TEXTES, "minItems": 1},
                "outils": _TEXTES,
                "verbes": _TEXTES,
            },
        },
        "blocage": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "natures": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"type": "string", "enum": NATURES_DE_HERMES},
                }
            },
        },
        "avant_p5": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "derniere_etape": {"type": "integer", "minimum": 0, "maximum": 12}
            },
        },
        "skill_manage": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "permis": {
                    "type": ["array", "null"],
                    "items": {"type": "string", "pattern": ".+"},
                }
            },
        },
        "enumerations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["outil", "champ", "valeurs"],
                "properties": {
                    "outil": {"type": "string", "pattern": ".+"},
                    "quand": {"type": "object"},
                    "champ": {"type": "string", "pattern": ".+"},
                    "valeurs": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string"},
                    },
                },
            },
        },
        "carte_neuve": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"intention": _TEXTES_PLEINS},
        },
    },
}


class ReglageRefuse(ValueError):
    """Un réglage `gardes.*` refusé ; le texte nomme la clé pointée."""


def _refuser(cle: str, attendu: str, trouve: Any) -> None:
    raise ReglageRefuse(f"{cle} : {attendu} attendu, reçu {trouve!r}")


def _fusion(base: Mapping[str, Any], dessus: Mapping[str, Any]) -> dict[str, Any]:
    """Fusion clé à clé, tables imbriquées comprises ; les listes se remplacent."""
    sortie = copy.deepcopy(dict(base))
    for cle, valeur in dessus.items():
        if isinstance(valeur, Mapping) and isinstance(sortie.get(cle), dict):
            sortie[cle] = _fusion(sortie[cle], valeur)
        else:
            sortie[cle] = copy.deepcopy(valeur)
    return sortie


def _table(valeur: Any, cle: str, permises: Any) -> None:
    if not isinstance(valeur, dict):
        _refuser(cle, "une table", valeur)
    for nom in valeur:
        if nom not in permises:
            raise ReglageRefuse(f"{cle}.{nom} : clé inconnue")


def _liste_de_textes(valeur: Any, cle: str, *, vide: bool, pleins: bool) -> None:
    if not isinstance(valeur, list):
        _refuser(cle, "une liste de textes", valeur)
    if not vide and not valeur:
        _refuser(cle, "une liste non vide", valeur)
    for x in valeur:
        if not isinstance(x, str) or (pleins and not x.strip()):
            _refuser(cle, "une liste de textes" + (" non vides" if pleins else ""), x)


def _entier(valeur: Any) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _regle(regle: Any, cle: str) -> None:
    _table(regle, cle, {"outil", "quand", "champ", "valeurs"})
    for nom in ("outil", "champ"):
        v = regle.get(nom)
        if not isinstance(v, str) or not v.strip():
            _refuser(f"{cle}.{nom}", "un texte non vide", v)
    if "valeurs" not in regle:
        _refuser(f"{cle}.valeurs", "une liste de textes non vide", None)
    _liste_de_textes(regle["valeurs"], f"{cle}.valeurs", vide=False, pleins=False)
    quand = regle.get("quand")
    if "quand" in regle and (
        not isinstance(quand, dict) or any(not isinstance(k, str) for k in quand)
    ):
        _refuser(f"{cle}.quand", "une table de clés de texte", quand)


def _valider(g: dict[str, Any]) -> None:
    _table(g, "gardes", DEFAUTS)
    if not isinstance(g["flux"], bool):
        _refuser("gardes.flux", "un booléen", g["flux"])
    d = g["delai_s"]
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not 0 < d <= 25:
        _refuser("gardes.delai_s", "un nombre de 0 (exclu) à 25", d)
    _table(g["fin_sans_action"], "gardes.fin_sans_action", {"hors_actions"})
    _liste_de_textes(
        g["fin_sans_action"]["hors_actions"],
        "gardes.fin_sans_action.hors_actions",
        vide=True,
        pleins=False,
    )
    cf = g["carte_finie"]
    _table(cf, "gardes.carte_finie", {"etats", "outils", "verbes"})
    for nom, vide in (("etats", False), ("outils", True), ("verbes", True)):
        _liste_de_textes(cf[nom], f"gardes.carte_finie.{nom}", vide=vide, pleins=False)
    _table(g["blocage"], "gardes.blocage", {"natures"})
    natures = g["blocage"]["natures"]
    _liste_de_textes(natures, "gardes.blocage.natures", vide=False, pleins=False)
    for n in natures:
        if n not in NATURES_DE_HERMES:
            _refuser(
                "gardes.blocage.natures", f"une de {', '.join(NATURES_DE_HERMES)}", n
            )
    _table(g["avant_p5"], "gardes.avant_p5", {"derniere_etape"})
    e = g["avant_p5"]["derniere_etape"]
    if not _entier(e) or not 0 <= e <= 12:
        _refuser("gardes.avant_p5.derniere_etape", "un entier de 0 à 12", e)
    _table(g["skill_manage"], "gardes.skill_manage", {"permis"})
    permis = g["skill_manage"]["permis"]
    if permis is not None:
        _liste_de_textes(permis, "gardes.skill_manage.permis", vide=True, pleins=True)
    if not isinstance(g["enumerations"], list):
        _refuser("gardes.enumerations", "une liste de règles", g["enumerations"])
    for i, regle in enumerate(g["enumerations"]):
        _regle(regle, f"gardes.enumerations[{i}]")
    _table(g["carte_neuve"], "gardes.carte_neuve", {"intention"})
    _liste_de_textes(
        g["carte_neuve"]["intention"],
        "gardes.carte_neuve.intention",
        vide=True,
        pleins=True,
    )


def lire(reglages: Any) -> dict[str, Any]:
    """La table `gardes` des réglages, fusionnée sur `DEFAUTS` et validée.

    Lève `ReglageRefuse`, qui nomme la clé pointée.
    """
    if not isinstance(reglages, Mapping):
        _refuser("reglages", "une table", reglages)
    brut = reglages.get("gardes")
    if brut is None:
        brut = {}
    if not isinstance(brut, Mapping):
        _refuser("gardes", "une table", brut)
    fusionne = _fusion(DEFAUTS, brut)
    _valider(fusionne)
    return fusionne

"""Le brief de soldat au gabarit, et les soldats en parallèle sur des brouillons isolés (V2-1).

Hermes valide lui même le résultat d'un soldat contre `output_schema`
(tools/delegate_tool_child_run.py:530 et :675) : le patron exige le schéma et lit le verdict.
Hermes n'offre aucun argument d'outils par tâche (tools/delegate_tool.py:97) : les outils et les
limites du brief vont dans `context`, comme consigne. Fonctions pures.
"""

from __future__ import annotations

import copy
import os
import posixpath
import re
from typing import Any

from .formes import est_vide, g

CHAMPS = ("objectif", "format_sortie", "outils", "limites", "angle", "brouillon")
FORMES = ("parallele", "sequentielle")

_BROUILLON = re.compile(r"^Brouillon : (.+?)\s*$", re.MULTILINE)
_ANGLE = re.compile(r"^Angle : (.+?)\s*$", re.MULTILINE)


def _texte(brief: dict, champ: str) -> list[str]:
    v = brief[champ]
    if not isinstance(v, str) or est_vide(v):
        return [f"champ vide ou mal formé : {champ} (un texte attendu)"]
    return []


def _ligne(brief: dict, champ: str) -> list[str]:
    manques = _texte(brief, champ)
    if not manques and "\n" in brief[champ].strip():
        return [f"champ sur plusieurs lignes : {champ} (une seule ligne attendue)"]
    return manques


def _liste(brief: dict, champ: str) -> list[str]:
    v = brief[champ]
    if not isinstance(v, list) or not v:
        return [f"liste vide ou mal formée : {champ} (un élément au moins)"]
    return [
        f"élément vide ou mal formé : {champ}[{i}]"
        for i, e in enumerate(v)
        if not isinstance(e, str) or est_vide(e)
    ]


def manques_schema(schema: Any, champ: str = "format_sortie") -> list[str]:
    """La forme d'un schéma JSON d'objet : un dictionnaire, `type` égal à `object`, `properties`
    non vide, chaque nom de `required` dans `properties`. Jugée sans jsonschema."""
    if not isinstance(schema, dict):
        return [
            f"{champ} : un schéma JSON d'objet (un dictionnaire) attendu, lu {g(schema)}"
        ]
    manques = []
    if schema.get("type") != "object":
        manques.append(f"{champ} : `type` doit valoir object")
    props = schema.get("properties")
    if not isinstance(props, dict) or not props:
        manques.append(f"{champ} : `properties` non vide attendu")
        props = {}
    requis = schema.get("required", [])
    if not isinstance(requis, list):
        manques.append(f"{champ} : `required` doit être une liste")
    else:
        manques += [
            f"{champ} : `required` nomme {g(n)}, absent de `properties`"
            for n in requis
            if not isinstance(n, str) or n not in props
        ]
    return manques


def verifier_brief(brief: Any) -> list[str]:
    """Les manques d'un brief de soldat ; chacun nomme son champ ; vide si le brief est complet."""
    if not isinstance(brief, dict):
        return ["brief illisible : un dictionnaire attendu"]
    manques = []
    for champ in CHAMPS:
        if champ not in brief:
            manques.append(f"champ absent : {champ}")
    presents = [c for c in CHAMPS if c in brief]
    for champ in presents:
        if champ == "objectif" or champ == "angle":
            manques += (
                _ligne(brief, champ) if champ == "angle" else _texte(brief, champ)
            )
        elif champ in ("outils", "limites"):
            manques += _liste(brief, champ)
        elif champ == "format_sortie":
            manques += manques_schema(brief[champ])
        else:
            manques += _brouillon(brief)
    return manques


def _brouillon(brief: dict) -> list[str]:
    manques = _ligne(brief, "brouillon")
    if manques:
        return manques
    if not os.path.isabs(brief["brouillon"].strip()):
        return [f"brouillon : un chemin absolu attendu, lu {g(brief['brouillon'])}"]
    return []


def tache_hermes(brief: dict) -> dict[str, Any]:
    """Une tâche de `delegate_task` (tools/delegate_tool.py:790-830) : `goal`, `context`,
    `output_schema`. Lève ValueError sur un brief incomplet."""
    manques = verifier_brief(brief)
    if manques:
        raise ValueError("brief refusé : " + " ; ".join(manques))
    contexte = (
        ["Outils :"]
        + [f"- {o}" for o in brief["outils"]]
        + ["Limites :"]
        + [f"- {x}" for x in brief["limites"]]
        + [
            f"Angle : {brief['angle'].strip()}",
            f"Brouillon : {brief['brouillon'].strip()}",
        ]
    )
    return {
        "goal": brief["objectif"].strip(),
        "context": "\n".join(contexte),
        "output_schema": copy.deepcopy(brief["format_sortie"]),
    }


def resultat_valide(entree: Any) -> list[str]:
    """Le verdict de Hermes sur l'entrée d'un résultat de `delegate_task` : `schema_valid`."""
    if not isinstance(entree, dict) or not isinstance(entree.get("schema_valid"), bool):
        return [
            "schema non vérifié : `schema_valid` absent du résultat (output_schema exigé)"
        ]
    if entree["schema_valid"]:
        return []
    erreurs = entree.get("schema_errors")
    detail = [str(e) for e in erreurs] if isinstance(erreurs, list) else []
    return ["schema invalide : le résultat n'est pas conforme à output_schema"] + [
        f"schema : {e}" for e in detail
    ]


def _chemin(brouillon: str) -> str:
    return posixpath.normpath(brouillon.strip())


def _sous(a: str, b: str) -> bool:
    """`a` est `b` ou se trouve sous `b` (par composants : `x-bis` n'est pas sous `x`)."""
    return a == b or a.startswith(b.rstrip("/") + "/")


def _isolement(
    brouillons: list[str | None], angles: list[str | None], cible: str
) -> list[str]:
    """Deux brouillons égaux ou imbriqués, deux angles égaux (sans casse ni espaces de bord)."""
    manques = []
    for j in range(len(brouillons)):
        for i in range(j):
            a, b = brouillons[i], brouillons[j]
            if a is not None and b is not None:
                a, b = _chemin(a), _chemin(b)
                if _sous(a, b) or _sous(b, a):
                    manques.append(
                        f"{cible}[{j}].brouillon : égal ou imbriqué avec {cible}[{i}] "
                        f"({g(b)} et {g(a)}) : chaque soldat a son brouillon isolé"
                    )
            x, y = angles[i], angles[j]
            if (
                x is not None
                and y is not None
                and x.strip().casefold() == y.strip().casefold()
            ):
                manques.append(
                    f"{cible}[{j}].angle : le même angle que {cible}[{i}] ({g(y.strip())}) : "
                    "deux soldats ne partent jamais du même angle"
                )
    return manques


def _valeur(brief: Any, champ: str) -> str | None:
    v = brief.get(champ) if isinstance(brief, dict) else None
    return v if isinstance(v, str) and not est_vide(v) else None


def verifier_lot(briefs: list[dict], forme: str) -> list[str]:
    """Chaque brief jugé seul (`briefs[i]`) ; en forme parallèle, brouillons isolés et angles distincts."""
    if forme not in FORMES:
        return [f"forme inconnue : {g(forme)} (permis : {', '.join(FORMES)})"]
    manques = [
        f"briefs[{i}] : {m}" for i, b in enumerate(briefs) for m in verifier_brief(b)
    ]
    if forme == "parallele":
        manques += _isolement(
            [_valeur(b, "brouillon") for b in briefs],
            [_valeur(b, "angle") for b in briefs],
            "briefs",
        )
    return manques


def _ligne_de(motif: re.Pattern[str], contexte: Any) -> str | None:
    m = motif.search(contexte) if isinstance(contexte, str) else None
    return m.group(1) if m else None


def verifier_taches(taches: Any) -> list[str]:
    """Les tâches d'un `delegate_task` : un `goal` non vide et un `output_schema` valide chacune ;
    dès deux tâches, des lignes `Brouillon :` et `Angle :`, brouillons isolés, angles distincts."""
    if not isinstance(taches, list):
        return ["taches : une liste de tâches attendue"]
    manques = []
    brouillons: list[str | None] = []
    angles: list[str | None] = []
    for i, t in enumerate(taches):
        if not isinstance(t, dict):
            manques.append(f"taches[{i}] : un dictionnaire attendu")
            brouillons.append(None)
            angles.append(None)
            continue
        if _valeur(t, "goal") is None:
            manques.append(f"taches[{i}].goal : un texte non vide attendu")
        if "output_schema" not in t:
            manques.append(
                f"taches[{i}].output_schema : absent, un schéma d'objet exigé"
            )
        else:
            manques += [
                f"taches[{i}].{m}"
                for m in manques_schema(t["output_schema"], "output_schema")
            ]
        brouillons.append(_ligne_de(_BROUILLON, t.get("context")))
        angles.append(_ligne_de(_ANGLE, t.get("context")))
    if len(taches) >= 2:
        for i, t in enumerate(taches):
            if brouillons[i] is None:
                manques.append(
                    f"taches[{i}].brouillon : ligne `Brouillon :` absente de context"
                )
            elif not os.path.isabs(brouillons[i]):
                manques.append(f"taches[{i}].brouillon : un chemin absolu attendu")
            if angles[i] is None:
                manques.append(
                    f"taches[{i}].angle : ligne `Angle :` absente de context"
                )
        manques += _isolement(brouillons, angles, "taches")
    return manques

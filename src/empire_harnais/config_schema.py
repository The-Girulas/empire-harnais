"""Le petit validateur de schéma des réglages, en bibliothèque standard.

Sous-ensemble de JSON Schema compris : `type` (un nom ou une liste), `enum`, `required`,
`properties`, `additionalProperties`, `items`, `minimum`, `maximum`, `minItems` (S1), plus
`pattern` et les `$ref` locaux (`#/$defs/nom`). Tout autre mot est refusé à la lecture du
schéma, jamais ignoré.
Chaque écart rend un refus nommé : chemin de la clé, valeur trouvée, ce qui était attendu.
La valeur d'une clé au nom sensible et une chaîne à préfixe de secret sortent « (masquée) ».

Le schéma est une ressource du paquet (`empire_harnais/schema/empire.schema.json`), lue par
`importlib.resources` : une installation depuis la roue le trouve comme une installation
éditable. Aucune clé n'est inférée : une clé absente du schéma est refusée, d'où qu'elle vienne.
"""

from __future__ import annotations

import difflib
import json
import math
import os
import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

# La ressource du paquet : un chemin sur disque pour une installation éditable comme pour la roue.
SCHEMA = resources.files("empire_harnais").joinpath("schema", "empire.schema.json")

MOTS_DU_SCHEMA = frozenset(
    {
        "type",
        "enum",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "minimum",
        "maximum",
        "minItems",
        "pattern",
        "$ref",
        # annotations, sans effet sur la validation
        "$schema",
        "$id",
        "$defs",
        "$comment",
        "title",
        "description",
        "default",
        "examples",
    }
)
NOMS_TYPES = {
    "null": "null",
    "boolean": "booléen",
    "integer": "entier",
    "number": "nombre",
    "string": "texte",
    "array": "liste",
    "object": "table",
}


def _est_nombre(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


TESTS_TYPES = {
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": _est_nombre,
    "string": lambda v: isinstance(v, str),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}


@dataclass(frozen=True)
class Marque:
    """Une valeur qui n'en est pas une (clé absente, YAML illisible), montrée telle quelle."""

    texte: str


ABSENTE = Marque("(absente)")
ILLISIBLE = Marque("(YAML illisible)")


def montrer(v: Any) -> str:
    """Une valeur en une courte ligne de JSON."""
    if isinstance(v, Marque):
        return v.texte
    texte = json.dumps(v, ensure_ascii=False, default=str)
    return texte if len(texte) <= 80 else texte[:79] + "…"


# Un refus montre la valeur trouvée : ce qui peut être un secret n'en sort jamais.
MASQUE = "(masquée)"
MOTS_SENSIBLES = (
    "key",
    "token",
    "secret",
    "password",
    "passwd",
    "credential",
    "jeton",
    "mot_de_passe",
)
PREFIXES_DE_SECRET = ("sk-", "ghp_", "github_pat_", "xox", "AKIA", "eyJ")


def _sensible(nom: Any) -> bool:
    """Vrai si un nom de clé, ou un chemin pointé, contient un mot sensible (casse ignorée)."""
    bas = str(nom).lower()
    return any(mot in bas for mot in MOTS_SENSIBLES)


def _masquer_dedans(v: Any) -> Any:
    """Une copie de `v` : chaque chaîne à préfixe de secret et chaque valeur d'une clé
    sensible y sont remplacées par le masque, à toute profondeur."""
    if isinstance(v, str):
        return MASQUE if v.startswith(PREFIXES_DE_SECRET) else v
    if isinstance(v, dict):
        return {
            _masquer_dedans(cle): MASQUE if _sensible(cle) else _masquer_dedans(x)
            for cle, x in v.items()
        }
    if isinstance(v, (list, tuple, set, frozenset)):
        return type(v)(_masquer_dedans(x) for x in v)
    return v


def masquer(v: Any, chemin: str = "") -> Any:
    """La valeur telle qu'un refus peut la montrer. Sous un chemin dont un segment est
    sensible, le masque seul ; ailleurs une copie masquée en dedans. Une valeur ordinaire
    revient égale à elle-même."""
    if isinstance(v, Marque):
        return v
    return MASQUE if _sensible(chemin) else _masquer_dedans(v)


@dataclass(frozen=True)
class Erreur:
    """Un refus nommé : chemin de la clé, valeur trouvée, ce qui était attendu, et sa source.

    `valeur` reste brute pour le code qui la juge ; `ligne()` et `en_dict()`, les deux seules
    sorties d'un refus, la passent par `masquer`."""

    chemin: str
    valeur: Any
    attendu: str
    origine: str = ""

    def ligne(self) -> str:
        v = masquer(self.valeur, self.chemin)
        montree = MASQUE if v == MASQUE else montrer(v)
        texte = f"{self.chemin or '(racine)'} : {montree} ; attendu : {self.attendu}"
        return f"{texte} ({self.origine})" if self.origine else texte

    def en_dict(self) -> dict[str, Any]:
        v = masquer(self.valeur, self.chemin)
        brut = None if isinstance(v, Marque) else v
        return {
            "chemin": self.chemin,
            "valeur": json.loads(json.dumps(brut, default=str)),
            "attendu": self.attendu,
            "origine": self.origine,
        }


# ---------------------------------------------------------------- le schéma lui-même


def lire_schema(chemin: str | os.PathLike | None = None) -> dict[str, Any]:
    """Lit le schéma du paquet (ou `chemin`) et vérifie qu'il reste dans le sous-ensemble compris."""
    source = Path(chemin) if chemin is not None else SCHEMA
    schema = json.loads(source.read_text(encoding="utf-8"))
    verifier_schema(schema)
    return schema


def verifier_schema(schema: Any, ou: str = "#") -> None:
    """Refuse un mot hors du sous-ensemble : aucune règle du schéma n'est ignorée en silence."""
    if not isinstance(schema, dict):
        return
    for mot, x in schema.items():
        if mot not in MOTS_DU_SCHEMA:
            raise ValueError(f"{ou} : mot de schéma non pris en charge « {mot} »")
        if mot == "type" and not set([x] if isinstance(x, str) else x) <= set(
            TESTS_TYPES
        ):
            raise ValueError(f"{ou} : type inconnu {x!r}")
        if mot == "minItems" and not (
            isinstance(x, int) and not isinstance(x, bool) and x >= 0
        ):
            # JSON Schema : un entier positif ou nul ; autre chose ferait planter la validation.
            raise ValueError(
                f"{ou} : minItems attend un entier positif ou nul, pas {x!r}"
            )
        if mot in ("properties", "$defs"):
            for cle, sous in x.items():
                verifier_schema(sous, f"{ou}/{mot}/{cle}")
        elif mot in ("items", "additionalProperties"):
            verifier_schema(x, f"{ou}/{mot}")


def resoudre(schema: dict[str, Any], racine: dict[str, Any]) -> dict[str, Any]:
    """Suit les `$ref` locaux (`#/$defs/nom`)."""
    while "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"référence non locale : {ref}")
        noeud: Any = racine
        for partie in ref[2:].split("/"):
            noeud = noeud[partie]
        schema = noeud
    return schema


# ---------------------------------------------------------------- la validation


def joindre(chemin: str, cle: Any) -> str:
    """Le chemin pointé d'une clé dans sa table."""
    return f"{chemin}.{cle}" if chemin else str(cle)


def _egal(v: Any, e: Any) -> bool:
    return isinstance(v, bool) is isinstance(e, bool) and v == e


def _erreur_type(v: Any, s: dict[str, Any], chemin: str) -> Erreur | None:
    types = s.get("type")
    if types is None:
        return None
    types = [types] if isinstance(types, str) else types
    if any(TESTS_TYPES[t](v) for t in types):
        return None
    return Erreur(chemin, v, " ou ".join(NOMS_TYPES[t] for t in types))


def _au_moins_n_elements(n: int) -> str:
    """Ce qu'attend `minItems` : « au moins un élément », « au moins 2 éléments »."""
    return "au moins un élément" if n == 1 else f"au moins {n} éléments"


def _admet_number(s: dict[str, Any]) -> bool:
    types = s.get("type")
    return "number" in (types if isinstance(types, list) else [types])


def _erreur_domaine(v: Any, s: dict[str, Any], chemin: str) -> Erreur | None:
    # Un nombre non fini (NaN, +inf, -inf) passe toute comparaison de borne : refusé d'abord.
    # Seul un float peut l'être ; math.isfinite sur un très grand int lève OverflowError.
    if isinstance(v, float) and _admet_number(s) and not math.isfinite(v):
        return Erreur(chemin, v, "un nombre fini")
    if "enum" in s and not any(_egal(v, e) for e in s["enum"]):
        return Erreur(
            chemin, v, "une valeur parmi " + ", ".join(montrer(e) for e in s["enum"])
        )
    if _est_nombre(v) and "minimum" in s and v < s["minimum"]:
        return Erreur(chemin, v, f"une valeur au moins {s['minimum']}")
    if _est_nombre(v) and "maximum" in s and v > s["maximum"]:
        return Erreur(chemin, v, f"une valeur au plus {s['maximum']}")
    if isinstance(v, list) and "minItems" in s and len(v) < s["minItems"]:
        return Erreur(chemin, v, _au_moins_n_elements(s["minItems"]))
    if isinstance(v, str) and "pattern" in s and not re.fullmatch(s["pattern"], v):
        return Erreur(
            chemin, v, s.get("description") or f"un texte de la forme {s['pattern']}"
        )
    return None


def _cle_inconnue(cle: str, connues: dict[str, Any]) -> str:
    proches = difflib.get_close_matches(cle, list(connues), n=1)
    suite = f" ; la plus proche : {proches[0]}" if proches else ""
    return f"aucune clé de ce nom ici (clé inconnue{suite})"


def _valider_table(v: dict, s: dict, racine: dict, chemin: str) -> list[Erreur]:
    proprietes = s.get("properties", {})
    autres = s.get("additionalProperties", True)
    erreurs = [
        Erreur(joindre(chemin, c), ABSENTE, "une valeur (clé obligatoire)")
        for c in s.get("required", [])
        if c not in v
    ]
    for cle, x in v.items():
        ici = joindre(chemin, cle)
        if not isinstance(cle, str):
            erreurs.append(Erreur(ici, cle, "une clé de texte"))
        elif cle in proprietes:
            erreurs += valider(x, proprietes[cle], racine, ici)
        elif autres is False:
            erreurs.append(Erreur(ici, x, _cle_inconnue(cle, proprietes)))
        elif isinstance(autres, dict):
            erreurs += valider(x, autres, racine, ici)
    return erreurs


def valider(
    v: Any, schema: dict[str, Any], racine: dict | None = None, chemin: str = ""
) -> list[Erreur]:
    """Rend un refus nommé par écart ; une faute de type ne fait pas descendre plus bas."""
    racine = schema if racine is None else racine
    s = resoudre(schema, racine)
    erreur = _erreur_type(v, s, chemin) or _erreur_domaine(v, s, chemin)
    if erreur:
        return [erreur]
    if isinstance(v, dict):
        return _valider_table(v, s, racine, chemin)
    if isinstance(v, list) and "items" in s:
        return [
            e
            for i, x in enumerate(v)
            for e in valider(x, s["items"], racine, f"{chemin}[{i}]")
        ]
    return []

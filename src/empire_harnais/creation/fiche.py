"""La fiche de création : sa lecture, sa forme (code 2), ses valeurs à forme de secret.

Une recrue : `profil`, `description` (non vide), `source` et `fichiers` (facultatifs ;
`fichiers` exige `source`), `reglages`, `routines`. Un clone d'essai : `clone_de`,
`description` et `reglages` (facultatifs). Toute autre forme est refusée par `Forme`.

La fiche n'est jamais ouverte si elle porte un nom de secret (`.env`, `auth.json`...), et une
clé en double est une faute de forme : le YAML ordinaire garderait la dernière sans rien dire.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

CLES = frozenset({"profil", "clone_de", "description", "source", "fichiers", "reglages", "routines"})  # fmt: skip
CLES_CLONE = frozenset({"clone_de", "description", "reglages"})
CLES_ROUTINE = frozenset({"nom", "horaire", "prompt", "skills", "livraison"})
NOMS_SECRETS = frozenset({".env", "auth.json", "credentials.json", "token.json"})
PREFIXES_SECRETS = (".env.", "auth.json.")
MASQUE = "[valeur masquée]"


class Forme(ValueError):
    """La fiche sort de sa forme : code 2."""


class Refus(ValueError):
    """La fiche est refusée : code 1. Chaque motif est une ligne de `refus`."""

    def __init__(self, motifs: list[str] | str) -> None:
        self.motifs = [motifs] if isinstance(motifs, str) else list(motifs)
        super().__init__(" ; ".join(self.motifs))


@dataclass(frozen=True)
class Fiche:
    chemin: Path
    profil: str | None
    clone_de: str | None
    description: str | None
    source: str | None
    fichiers: tuple[str, ...]
    reglages: dict[str, Any]
    routines: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    brute: dict[str, Any] = field(default_factory=dict)


def nom_de_secret(nom: str) -> bool:
    """Un nom de fichier de secret : `.env`, `.env.*`, `auth.json`, `auth.json.*`,
    `credentials.json`, `token.json`."""
    return nom in NOMS_SECRETS or nom.startswith(PREFIXES_SECRETS)


class _ChargeurStrict(yaml.SafeLoader):
    """Le chargeur sûr de PyYAML, qui refuse une clé en double au lieu de garder la dernière."""


def _table_sans_doublon(chargeur: _ChargeurStrict, noeud: yaml.MappingNode) -> dict:
    cles = [k.value for k, _ in noeud.value if isinstance(k, yaml.ScalarNode)]
    if len(cles) != len(set(cles)):
        raise yaml.constructor.ConstructorError(
            None, None, "clé en double", noeud.start_mark
        )
    return chargeur.construct_mapping(noeud, deep=True)


_ChargeurStrict.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _table_sans_doublon
)


def _ouvrable(chemin: Path) -> None:
    """Refuse d'ouvrir une fiche dont le nom, ou celui de sa cible, est un nom de secret, ou
    qui vit sous un dossier `secrets`."""
    for p in (chemin, Path(os.path.realpath(chemin))):
        if nom_de_secret(p.name) or "secrets" in p.parts[:-1]:
            raise Refus("la fiche porte un nom de secret : elle n'est pas ouverte")


def _texte(v: Any, ou: str, non_vide: bool = False) -> str:
    if not isinstance(v, str):
        raise Forme(f"{ou} : un texte est attendu")
    if non_vide and not v.strip():
        raise Forme(f"{ou} : un texte non vide est attendu")
    return v


def _textes_liste(v: Any, ou: str) -> tuple[str, ...]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise Forme(f"{ou} : une liste de textes est attendue")
    return tuple(v)


def _routine(r: Any, i: int) -> dict[str, Any]:
    if not isinstance(r, dict):
        raise Forme(f"routine {i} : une table est attendue")
    hors = sorted(set(map(str, r)) - CLES_ROUTINE)
    if hors:
        raise Forme(f"routine {i} : clés inconnues : {', '.join(hors)}")
    _texte(r.get("nom"), f"routine {i}, nom", non_vide=True)
    _texte(r.get("horaire"), f"routine {i}, horaire", non_vide=True)
    for cle in ("prompt", "livraison"):
        if cle in r:
            _texte(r[cle], f"routine {i}, {cle}")
    if "skills" in r:
        _textes_liste(r["skills"], f"routine {i}, skills")
    return dict(r)


def _verifier_cles(donnees: dict[str, Any]) -> bool:
    """Les clés de premier niveau ; rend True pour une recrue, False pour un clone."""
    inconnues = sorted(set(map(str, donnees)) - CLES)
    if inconnues:
        raise Forme(f"clés inconnues : {', '.join(inconnues)}")
    recrue, clone = "profil" in donnees, "clone_de" in donnees
    if recrue == clone:
        raise Forme("la fiche nomme `profil` ou `clone_de`, l'un des deux exactement")
    if clone and set(donnees) - CLES_CLONE:
        hors = ", ".join(sorted(set(donnees) - CLES_CLONE))
        raise Forme(
            f"un clone ne prend ni `source`, ni `fichiers`, ni `routines` ({hors})"
        )
    if recrue and "fichiers" in donnees and "source" not in donnees:
        raise Forme("`fichiers` exige `source`")
    return recrue


def _charger(chemin: Path) -> dict[str, Any]:
    _ouvrable(chemin)
    try:
        texte = chemin.read_text(encoding="utf-8")
        donnees = yaml.load(texte, Loader=_ChargeurStrict)  # un SafeLoader strict
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise Forme(f"fiche illisible ({type(e).__name__})") from None
    if not isinstance(donnees, dict):
        raise Forme("la fiche n'est pas une table")
    return donnees


def lire(chemin: str | os.PathLike) -> Fiche:
    """Lit la fiche et juge sa forme ; lève `Forme` (code 2) ou `Refus` (nom de secret)."""
    p = Path(chemin)
    donnees = _charger(p)
    recrue = _verifier_cles(donnees)
    description = donnees.get("description")
    if recrue:
        _texte(description, "description", non_vide=True)
    elif description is not None:
        _texte(description, "description")
    reglages = donnees.get("reglages", {})
    if not isinstance(reglages, dict) or not all(isinstance(k, str) for k in reglages):
        raise Forme("reglages : une table de clés texte est attendue")
    routines = donnees.get("routines", [])
    if not isinstance(routines, list):
        raise Forme("routines : une liste est attendue")
    return Fiche(
        chemin=p,
        profil=_texte(donnees["profil"], "profil") if recrue else None,
        clone_de=None if recrue else _texte(donnees["clone_de"], "clone_de"),
        description=description,
        source=_texte(donnees["source"], "source") if "source" in donnees else None,
        fichiers=_textes_liste(donnees.get("fichiers", []), "fichiers"),
        reglages=dict(reglages),
        routines=tuple(_routine(r, i) for i, r in enumerate(routines)),
        brute=donnees,
    )


def _scalaires(v: Any) -> Iterator[str]:
    """Chaque clé et chaque valeur scalaire d'un arbre YAML, en texte."""
    if isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from _scalaires(x)
    elif isinstance(v, list):
        for x in v:
            yield from _scalaires(x)
    elif v is not None:
        yield str(v)


def compiler(motifs: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(m) for m in motifs]


def valeurs_secretes(fiche: Fiche, motifs: list[re.Pattern[str]]) -> list[str]:
    """C8-9 : les endroits de la fiche où un texte porte un motif de `secrets.motifs`. Le motif
    nomme la clé de premier niveau, jamais la valeur."""
    refus = []
    for cle, valeur in fiche.brute.items():
        if any(m.search(t) for t in _scalaires({cle: valeur}) for m in motifs):
            refus.append(f"{cle} : une valeur à forme de secret ({MASQUE})")
    return refus


def masquer(texte: str, motifs: list[re.Pattern[str]]) -> str:
    """Le texte d'une sortie, chaque motif de secret remplacé : aucune sortie ne recopie une
    valeur à forme de secret, pas même dans un message d'erreur."""
    for m in motifs:
        texte = m.sub(MASQUE, texte)
    return texte

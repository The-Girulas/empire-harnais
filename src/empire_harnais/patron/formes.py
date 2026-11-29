"""La forme d'une valeur contre la spécification de son champ (types de contrats.yaml).

Un manque est une ligne courte qui nomme le champ en cause. Rien ici ne juge le fond.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from pathlib import Path
from typing import Any

from . import jointes

# Une URL commence par son schéma (`https:`, `file:`…) ; une extension de fichier par une lettre.
_SCHEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,7}$")

TYPES = (
    "texte",
    "entier",
    "nombre",
    "booleen",
    "date",
    "choix",
    "liste",
    "objet",
    "sources",
    "chemin",
    "carte_brouillard",
    "outils",
)


def est_vide(v: Any) -> bool:
    """None, chaîne blanche, ou conteneur dont tout le contenu est vide (un gabarit laissé tel quel)."""
    if v is None:
        return True
    if isinstance(v, str):
        return not v.strip()
    if isinstance(v, dict):
        return all(est_vide(x) for x in v.values())
    if isinstance(v, list):
        return all(est_vide(x) for x in v)
    return False


def g(v: Any) -> str:
    """Une valeur entre guillemets français."""
    return f"« {v} »"


def sans_accents(texte: str) -> str:
    """Le texte sans accents ni casse, pour comparer des mentions (« à préciser » = « A PRECISER »)."""
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").casefold()


def resoudre(valeur: str, base: Path | None) -> Path:
    """Un chemin de sortie : `~` développé, relatif au dossier de la sortie."""
    p = Path(str(valeur)).expanduser()
    return p if p.is_absolute() else (base or Path.cwd()) / p


def verifier_objet(
    donnees: dict,
    champs: dict,
    conditions: list | None,
    prefixe: str,
    base: Path | None,
) -> list[str]:
    """Chaque champ présent et bien formé, puis les conditions (« si … alors exige … »)."""
    manques: list[str] = []
    for nom, spec in champs.items():
        chemin = f"{prefixe}{nom}"
        facultatif = spec.get("facultatif", False)
        if nom not in donnees or (facultatif and est_vide(donnees.get(nom))):
            if not facultatif:
                manques.append(f"champ absent : {chemin}")
            continue
        manques += verifier_valeur(donnees[nom], spec, chemin, base)
    manques += verifier_conditions(donnees, conditions or [], prefixe)
    return manques


def verifier_conditions(donnees: dict, conditions: list, prefixe: str) -> list[str]:
    manques: list[str] = []
    for cond in conditions:
        si = cond["si"]
        if not all(donnees.get(k) == attendu for k, attendu in si.items()):
            continue
        raison = ", ".join(f"{k} = {v}" for k, v in si.items())
        for champ in cond["exige"]:
            if est_vide(donnees.get(champ)):
                manques.append(f"champ exigé : {prefixe}{champ} ({raison})")
    return manques


def verifier_valeur(v: Any, spec: dict, chemin: str, base: Path | None) -> list[str]:
    """Les manques d'une valeur présente."""
    if v is None:
        return [f"champ vide : {chemin}"]
    return _VERIFS[spec["type"]](v, spec, chemin, base)


def _texte(v, spec, chemin, base) -> list[str]:
    if isinstance(v, bool) or not isinstance(v, (str, int, float, dt.date)):
        return [f"type attendu texte : {chemin} = {g(v)}"]
    return [f"champ vide : {chemin}"] if est_vide(v) else []


def _bornes(v, spec, chemin) -> list[str]:
    bas, haut = spec.get("min"), spec.get("max")
    if (bas is not None and v < bas) or (haut is not None and v > haut):
        if bas is not None and haut is not None:
            return [f"hors bornes : {chemin} = {v} (de {bas} à {haut})"]
        return [
            f"hors bornes : {chemin} = {v} ("
            + (f"au moins {bas})" if bas is not None else f"au plus {haut})")
        ]
    return []


def _entier(v, spec, chemin, base) -> list[str]:
    if isinstance(v, bool) or not isinstance(v, int):
        return [f"type attendu entier : {chemin} = {g(v)}"]
    return _bornes(v, spec, chemin)


def _nombre(v, spec, chemin, base) -> list[str]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return [f"type attendu nombre : {chemin} = {g(v)}"]
    return _bornes(v, spec, chemin)


def _permis(v, spec, chemin) -> list[str]:
    valeurs = spec.get("valeurs")
    if valeurs is not None and v not in valeurs:
        permis = ", ".join(str(x) for x in valeurs)
        return [f"valeur non permise : {chemin} = {g(v)} (permis : {permis})"]
    return []


def _booleen(v, spec, chemin, base) -> list[str]:
    if not isinstance(v, bool):
        return [f"type attendu booleen : {chemin} = {g(v)}"]
    return _permis(v, spec, chemin)


def _date(v, spec, chemin, base) -> list[str]:
    if isinstance(v, dt.date):
        return []
    if isinstance(v, str):
        for lecteur in (dt.date.fromisoformat, dt.datetime.fromisoformat):
            try:
                lecteur(v.strip())
                return []
            except ValueError:
                pass
    return [f"date attendue (AAAA-MM-JJ) : {chemin} = {g(v)}"]


def _choix(v, spec, chemin, base) -> list[str]:
    if isinstance(v, str) and not v.strip():
        return [f"champ vide : {chemin}"]
    return _permis(v, spec, chemin)


def _liste(v, spec, chemin, base) -> list[str]:
    if not isinstance(v, list):
        return [f"type attendu liste : {chemin} = {g(v)}"]
    if est_vide(v):
        return [] if spec.get("vide_permis") else [f"liste vide : {chemin}"]
    minimum = spec.get("min_elements", 1)
    manques = []
    if len(v) < minimum:
        mot = "élément" if len(v) == 1 else "éléments"
        manques.append(f"trop peu : {chemin} a {len(v)} {mot}, {minimum} au moins")
    element = spec.get("element", {"type": "texte"})
    for i, e in enumerate(v):
        manques += verifier_valeur(e, element, f"{chemin}[{i}]", base)
    return manques


def _objet(v, spec, chemin, base) -> list[str]:
    if not isinstance(v, dict):
        return [f"type attendu objet : {chemin} = {g(v)}"]
    return verifier_objet(
        v, spec.get("champs", {}), spec.get("conditions"), f"{chemin}.", base
    )


def est_chemin(texte: str) -> bool:
    """Une source qui se lit comme un chemin : absolue, `~`, ou relative avec un `/` ou une extension.

    Une URL (`schéma:`) et une référence en texte libre (« carte de la demande ») n'en sont pas.
    """
    if _SCHEMA.match(texte):
        return False
    return (
        texte.startswith(("/", "~")) or "/" in texte or bool(_EXTENSION.search(texte))
    )


def _sources(v, spec, chemin, base) -> list[str]:
    elements = [v] if isinstance(v, str) else v
    if not isinstance(elements, list):
        return [f"type attendu liste : {chemin} = {g(v)}"]
    if all(est_vide(e) for e in elements):
        return [f"source absente : {chemin} (au moins une)"]
    manques = []
    for i, e in enumerate(elements):
        if est_vide(e):
            manques.append(f"champ vide : {chemin}[{i}]")
            continue
        manques += _source_introuvable(str(e).strip(), base)
    return manques


def _source_introuvable(texte: str, base: Path | None) -> list[str]:
    """Un chemin de source doit exister ; un relatif se cherche dans le dossier de la sortie.
    Fichier cité (HQ-11, HQ-12) : il se lit par `jointes.cite`."""
    if not est_chemin(texte):
        return []
    p = jointes.cite(resoudre(texte, base))
    if p.exists():
        return []
    if texte.startswith(("/", "~")):
        return [f"source introuvable : {texte}"]
    return [f"source introuvable : {texte} ({p})"]


def _chemin(v, spec, chemin, base) -> list[str]:
    manques = _texte(v, spec, chemin, base)
    if manques:
        return manques
    p = jointes.cite(resoudre(str(v).strip(), base))
    return [] if p.exists() else [f"chemin introuvable : {chemin} = {p}"]


def _outils(v, spec, chemin, base) -> list[str]:
    return (
        []
        if isinstance(v, dict)
        else [f"type attendu dictionnaire : {chemin} = {g(v)}"]
    )


_VERIFS = {
    "texte": _texte,
    "entier": _entier,
    "nombre": _nombre,
    "booleen": _booleen,
    "date": _date,
    "choix": _choix,
    "liste": _liste,
    "objet": _objet,
    "sources": _sources,
    "chemin": _chemin,
    "carte_brouillard": _chemin,
    "outils": _outils,
}

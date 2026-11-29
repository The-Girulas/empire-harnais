"""Les modèles locaux (C3-2) : une déclaration YAML, chaque modèle sondé par un chemin.

Forme : `modeles: [{nom, preuve, description, profils}]` ; `nom` et `preuve` sont exigés. La
preuve est le chemin sondé : état `present` s'il existe, `absent` sinon. Un chemin relatif se lit
depuis le dossier de la déclaration. La déclaration du module est `armurerie/modeles.yaml` ;
`--modeles` la remplace. Leur profil est `commun`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from .commun import PROFIL_COMMUN, ErreurUsage, texte_non_vide
from .sources import arme

DECLARATION_DU_MODULE = "modeles.yaml"


@dataclass(frozen=True)
class Declaration:
    """Les entrées validées et le dossier d'où se lisent les preuves relatives."""

    entrees: tuple[dict[str, Any], ...]
    dossier: Path


def _texte_declaration(fichier: str | None) -> tuple[str, Path, str]:
    if fichier is None:
        ressource = resources.files("empire_harnais.armurerie") / DECLARATION_DU_MODULE
        dossier = Path(str(ressource)).parent
        return ressource.read_text(encoding="utf-8"), dossier, DECLARATION_DU_MODULE
    chemin = Path(fichier).expanduser()
    try:
        texte = chemin.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ErreurUsage(f"--modeles : {chemin} illisible ({type(e).__name__})") from e
    return texte, chemin.parent, str(chemin)


def _refus_entree(rang: int, entree: Any, vus: set[str]) -> list[str]:
    if not isinstance(entree, dict):
        return [f"modèle n° {rang + 1} : une table nom, preuve est attendue"]
    nom = entree.get("nom")
    qui = f"modèle « {nom} »" if texte_non_vide(nom) else f"modèle n° {rang + 1}"
    refus = []
    if not texte_non_vide(nom):
        refus.append(f"{qui} : nom absent")
    elif nom in vus:
        refus.append(f"{qui} : nom en double")
    if not texte_non_vide(entree.get("preuve")):
        refus.append(f"{qui} : preuve absente (le chemin sondé est exigé)")
    if "description" in entree and not isinstance(entree["description"], str):
        refus.append(f"{qui} : description, un texte est attendu")
    profils = entree.get("profils", [])
    if not isinstance(profils, list) or not all(texte_non_vide(p) for p in profils):
        refus.append(f"{qui} : profils, une liste de noms est attendue")
    return refus


def lire(fichier: str | None = None) -> Declaration:
    """La déclaration validée ; un manque rend une ErreurUsage qui nomme chaque entrée fautive."""
    texte, dossier, nom = _texte_declaration(fichier)
    try:
        donnees = yaml.safe_load(texte)
    except yaml.YAMLError as e:
        probleme = getattr(e, "problem", None) or "YAML invalide"
        raise ErreurUsage(f"{nom} : YAML illisible ({probleme})") from e
    entrees = donnees.get("modeles") if isinstance(donnees, dict) else None
    if not isinstance(entrees, list):
        raise ErreurUsage(f"{nom} : une liste « modeles » est attendue")
    refus: list[str] = []
    vus: set[str] = set()
    for rang, entree in enumerate(entrees):
        refus += _refus_entree(rang, entree, vus)
        if isinstance(entree, dict) and texte_non_vide(entree.get("nom")):
            vus.add(entree["nom"])
    if refus:
        raise ErreurUsage(f"{nom} : " + " ; ".join(refus))
    return Declaration(tuple(entrees), dossier)


def armes(declaration: Declaration) -> list[dict[str, Any]]:
    """Une arme par modèle déclaré, à l'état de son chemin sondé."""
    sortie = []
    for entree in declaration.entrees:
        chemin = Path(os.path.expanduser(str(entree["preuve"]).strip()))
        if not chemin.is_absolute():
            chemin = declaration.dossier / chemin
        etat = "present" if os.path.exists(chemin) else "absent"
        plus: dict[str, Any] = {}
        if texte_non_vide(entree.get("description")):
            plus["description"] = entree["description"].strip()
        if entree.get("profils"):
            plus["profils"] = [p.strip() for p in entree["profils"]]
        nom = entree["nom"].strip()
        sortie.append(arme("modele", PROFIL_COMMUN, nom, etat, chemin, **plus))
    return sortie

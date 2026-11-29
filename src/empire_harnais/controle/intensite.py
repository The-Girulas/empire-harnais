"""A3-1 · L'intensité d'une carte, de 0 à 3, lue dans sa fiche de contrôle.

La fiche vit dans l'en-tête YAML de tête du corps de la carte, sous la clé `controle:`, à côté
de `patron:` (convention de `patron/passation.py`). Amadeus l'écrit à la création de la carte.
Ses champs : `categorie`, `intensite` (facultatif), `phase` (pour une routine),
`zone_dangereuse`, `genre` (facultatif) et `criteres`.

Une intensité fixée au classement prime sur la table : l'exécutant ne choisit pas son contrôle.
Une fiche dont un critère manque de texte est « intensité non justifiée ».
"""

from __future__ import annotations

import re
from typing import Any

import yaml

from ._commun import RefusControle, reglage

# Lignes blanches et BOM avant l'en-tête : Hermes garde le corps tel quel (patron/passation.py).
_BLANCS_DE_TETE = re.compile(r"\A[\s﻿]+")
INTENSITES = range(0, 4)
NON_JUSTIFIEE = "intensité non justifiée"
ROUTINE = "routine"


class FicheInvalide(RefusControle):
    """La fiche de contrôle manque ou ne se lit pas."""


def lire_fiche(corps: str | None) -> dict[str, Any]:
    """La table `controle:` de l'en-tête YAML de tête du corps ; un refus si elle manque."""
    lignes = _BLANCS_DE_TETE.sub("", corps or "").splitlines()
    if not lignes or lignes[0].strip() != "---":
        raise FicheInvalide(
            "fiche de contrôle absente : aucun en-tête YAML en tête du corps"
        )
    fin = next((i for i, x in enumerate(lignes[1:], 1) if x.strip() == "---"), None)
    if fin is None:
        raise FicheInvalide("fiche de contrôle illisible : en-tête YAML non fermé")
    try:
        entete = yaml.safe_load("\n".join(lignes[1:fin]))
    except yaml.YAMLError as e:
        marque = getattr(e, "problem_mark", None)
        ou = f", ligne {marque.line + 2}" if marque is not None else ""
        raise FicheInvalide(
            f"fiche de contrôle illisible : YAML invalide{ou}"
        ) from None
    if not isinstance(entete, dict) or "controle" not in entete:
        raise FicheInvalide(
            "fiche de contrôle absente : aucune clé controle: dans l'en-tête"
        )
    fiche = entete["controle"]
    if not isinstance(fiche, dict):
        raise FicheInvalide(
            "fiche de contrôle illisible : controle: n'est pas une table"
        )
    return fiche


def intensite(
    fiche: dict[str, Any], reglages: dict[str, Any], *, releve: bool = True
) -> int:
    """L'intensité de la carte. `releve` faux : le profil qui la tient n'est pas relevé (EX-138)."""
    if not isinstance(fiche, dict):
        raise FicheInvalide("fiche de contrôle : une table attendue")
    _justifier(fiche, reglages)
    valeur = _valeur(fiche, reglages)
    if not releve:
        plafond = reglage(reglages, "controle.intensite_max_bot_non_releve")
        if valeur > plafond:
            raise RefusControle(
                f"intensité {valeur} refusée pour un profil non relevé : {plafond} au plus "
                "(controle.intensite_max_bot_non_releve ; EX-138, sans porte du patron)"
            )
    return valeur


def _justifier(fiche: dict[str, Any], reglages: dict[str, Any]) -> None:
    textes = fiche.get("criteres")
    textes = textes if isinstance(textes, dict) else {}
    manquants = [
        critere
        for critere in reglage(reglages, "controle.criteres_intensite")
        if not isinstance(textes.get(critere), str) or not textes[critere].strip()
    ]
    if manquants:
        raise RefusControle(
            f"{NON_JUSTIFIEE} : {', '.join(manquants)} sans texte dans criteres "
            "(controle.criteres_intensite)"
        )


def _valeur(fiche: dict[str, Any], reglages: dict[str, Any]) -> int:
    table = reglage(reglages, "controle.intensite_defaut")
    categorie = fiche.get("categorie")
    if not isinstance(categorie, str) or categorie not in table:
        raise RefusControle(
            f"catégorie « {categorie} » absente de controle.intensite_defaut"
        )
    fixee = fiche.get("intensite")
    if fixee is not None:
        return _bornee(fixee, "intensite de la fiche")
    if categorie == ROUTINE:
        phases = reglage(reglages, "controle.routine")
        phase = fiche.get("phase")
        if not isinstance(phase, str) or phase not in phases:
            raise RefusControle(
                f"phase « {phase} » d'une routine absente de controle.routine "
                f"({', '.join(phases)} attendu)"
            )
        return _bornee(phases[phase], f"controle.routine.{phase}")
    return _bornee(table[categorie], f"controle.intensite_defaut.{categorie}")


def _bornee(valeur: Any, nom: str) -> int:
    if (
        isinstance(valeur, bool)
        or not isinstance(valeur, int)
        or valeur not in INTENSITES
    ):
        raise RefusControle(f"{nom} = {valeur!r} : une intensité de 0 à 3 attendue")
    return valeur

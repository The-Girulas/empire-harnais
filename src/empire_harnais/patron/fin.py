"""La fin de carte : le contrat de fin, la passation, la clôture jugée hors de l'exécutant.

Fonctions pures (V2-1) : elles ne lisent ni Kanban ni session. Le compte des actions exécutées,
l'interdiction de rouvrir une carte finie et l'appel aux bons moments sont des crochets du plugin.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import yaml

from . import contrats, formes, passation
from .documents import extraire_frontmatter

# Le juge du goal mode ne lit que les 2000 premiers caractères d'une carte
# (/home/exemple/.hermes/hermes-agent/hermes_cli/goals.py:928) : un fait de Hermes, pas un réglage.
TETE_JUGE = 2000

ETATS = ("termine", "budget", "bloque")


@dataclass(frozen=True)
class Cloture:
    """Le jugement d'une clôture : `refus`, `reconfirmer` ou `accepte`, avec son message."""

    issue: str
    message: str


def _spec_contrat() -> dict:
    """Les cinq rubriques du contrat de fin, lues au contrat de l'étape 7 (une seule source)."""
    cartes = contrats.etape(7)["sortie"]["champs"]["cartes"]
    return cartes["element"]["champs"]["contrat_fin"]


def _spec_passation() -> dict:
    return contrats.etape(9)["sortie"]["champs"]["passation"]


def _manques_contrat(contrat: Any, chemin: str) -> list[str]:
    return formes.verifier_valeur(contrat, _spec_contrat(), chemin, None)


def _fermeture(corps: str) -> int | None:
    """La position, dans `corps`, qui suit la ligne fermante de l'en-tête de tête ; None sans en-tête."""
    debut = len(corps) - len(passation.BLANCS_DE_TETE.sub("", corps))
    lignes = corps[debut:].splitlines(keepends=True)
    if not lignes or lignes[0].strip() != "---":
        return None
    position = debut + len(lignes[0])
    for ligne in lignes[1:]:
        position += len(ligne)
        if ligne.strip() == "---":
            return position
    return None


def contrat_de_carte(corps: str | None) -> list[str]:
    """Les manques du contrat de fin dans le corps d'une carte ; vide s'il tient (V21-1)."""
    corps = corps or ""
    try:
        entete = passation.entete_de_carte(corps)
    except passation.EnteteInvalide as e:
        return [str(e)]
    if entete is None:
        return ["contrat de fin absent : la carte n'a pas d'en-tête patron"]
    texte = passation.BLANCS_DE_TETE.sub("", corps)
    patron = (extraire_frontmatter(texte) or {}).get("patron") or {}
    fin = patron.get("fin")
    if formes.est_vide(fin):
        return ["contrat de fin absent : patron.fin manque dans l'en-tête patron"]
    manques = _manques_contrat(fin, "patron.fin")
    fermeture = _fermeture(corps)
    if fermeture is not None and fermeture > TETE_JUGE:
        manques.append(
            f"en-tête trop long : il se ferme au caractère {fermeture}, au delà des "
            f"{TETE_JUGE} premiers caractères que lit le juge du goal mode"
        )
    return manques


def _corps(patron: dict[str, Any], recit: str) -> str:
    entete = yaml.safe_dump(
        {"patron": patron},
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=10**6,
    )
    corps = f"---\n{entete}---\n\n{recit.strip()}\n"
    manques = contrat_de_carte(corps)
    if manques:
        raise ValueError("corps de carte refusé : " + " ; ".join(manques))
    return corps


def corps_de_carte(
    *, etape: int, niveau: str, contrat_fin: dict[str, Any], recit: str = ""
) -> str:
    """Le corps d'une carte : l'en-tête patron, contrat de fin compris, en tête, puis le récit.

    Lève ValueError si le contrat est incomplet ou si l'en-tête dépasse les 2000 premiers caractères.
    """
    return _corps(
        {"etape": etape, "niveau": niveau, "fin": copy.deepcopy(contrat_fin)}, recit
    )


def etat_de_fin(sortie: Any) -> str | None:
    """`impossible` pour la forme `impossible: {raison, preuve}`, sinon `passation.etat`, sinon None."""
    if not isinstance(sortie, dict):
        return None
    if "impossible" in sortie:
        return "impossible"
    bloc = sortie.get("passation")
    etat = bloc.get("etat") if isinstance(bloc, dict) else None
    return etat if isinstance(etat, str) else None


def metadonnees(sortie: dict, *, etape: int, chemin: str) -> dict[str, Any]:
    """Les `metadata` de `kanban_complete` : `changed_files`, la clé native de Hermes
    (tools/kanban_tools_schemas.py:97-99), et `patron` (étape, sortie, état, passation)."""
    bloc = (
        sortie.get("passation") if isinstance(sortie.get("passation"), dict) else None
    )
    patron: dict[str, Any] = {
        "etape": etape,
        "sortie": chemin,
        "etat": etat_de_fin(sortie),
    }
    if bloc is not None:
        patron["passation"] = copy.deepcopy(bloc)
    fichiers = bloc.get("fichiers_changes") if bloc else None
    return {
        "changed_files": list(fichiers) if isinstance(fichiers, list) else [],
        "patron": patron,
    }


def juger_cloture(
    sortie: dict, *, actions_executees: int, preuve_montree: bool
) -> Cloture:
    """La fin jugée hors de l'exécutant (V21-4). Seul l'état `termine` dit « fini »."""
    if etat_de_fin(sortie) != "termine":
        return Cloture("accepte", "l'état déclaré ne dit pas « fini »")
    if not actions_executees:
        return Cloture(
            "refus",
            "clôture refusée : « terminé » déclaré sans action exécutée dans la session",
        )
    if preuve_montree:
        return Cloture("accepte", "fin reconfirmée, preuves montrées")
    preuves = sortie.get("preuves")
    references = [
        str(p["reference"])
        for p in (preuves if isinstance(preuves, list) else [])
        if isinstance(p, dict) and not formes.est_vide(p.get("reference"))
    ]
    montrer = "; ".join(references) if references else "aucune preuve nommée"
    return Cloture(
        "reconfirmer",
        "première déclaration de fin : montrer la preuve, puis reconfirmer. Preuves : "
        + montrer,
    )


def carte_fille(
    *,
    parent: str,
    titre: str,
    resume: str,
    passation: dict[str, Any],
    etape: int,
    niveau: str,
    contrat_fin: dict[str, Any],
) -> dict[str, Any]:
    """Les arguments de `kanban_create` d'une carte fille (V21-6) : la carte finie ne se rouvre
    pas, la suite est une carte liée par `parents` (tools/kanban_tools_schemas.py:395-440),
    dont l'en-tête porte le résumé et la passation du parent."""
    if formes.est_vide(resume):
        raise ValueError("carte fille refusée : resume vide")
    if formes.est_vide(parent):
        raise ValueError("carte fille refusée : parent vide")
    if formes.est_vide(titre):
        raise ValueError("carte fille refusée : titre vide")
    manques = formes.verifier_valeur(passation, _spec_passation(), "passation", None)
    if manques:
        raise ValueError("carte fille refusée : " + " ; ".join(manques))
    corps = _corps(
        {
            "etape": etape,
            "niveau": niveau,
            "fin": copy.deepcopy(contrat_fin),
            "parent": parent,
            "resume_parent": resume.strip(),
            "passation_parent": copy.deepcopy(passation),
        },
        "",
    )
    return {"title": titre.strip(), "parents": [parent], "body": corps}


__all__ = [
    "Cloture",
    "TETE_JUGE",
    "carte_fille",
    "contrat_de_carte",
    "corps_de_carte",
    "etat_de_fin",
    "juger_cloture",
    "metadonnees",
]

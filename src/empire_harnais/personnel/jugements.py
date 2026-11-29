"""Les jugements du module personnel : clôture, chaleur, rumination, fiche, plaidoyer, skill.

L'écran passe toujours d'abord : un signe relevé rend l'orientation vers une aide
professionnelle, même quand `personnel.actif` est faux, car « sécurité d'abord » est une règle
anti-complaisance tenue toujours. Chaque appel de `clore`, `juger_chaleur`, `juger_rumination`
et `juger_fiche` ajoute exactement une ligne au registre (`registre.py`). Source :
[source privée] de la campagne ; [source privée] ; [source privée].
"""

from __future__ import annotations

import copy
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from empire_harnais import config
from empire_harnais.decision.durees import duree, iso, lire_iso, maintenant
from empire_harnais.decision.p3 import dans, liste, rempli, table, texte

from . import registre
from .pieces import (
    ORIENTATION,
    chaleur_en_effet,
    juger_pieces,
    refroidissement,
    rejeu_valide,
    signes_releves,
)

Horloge = Callable[[], datetime]

INACTIF = "module personnel inactif"
# Une règle du skill : une ligne qui commence par son numéro et cite sa ligne source.
REGLE = re.compile(r"^(\d+)\.\s.*?doctrine\.txt:(\d+)", re.M)
PHRASE = "la satisfaction immédiate n'est jamais une mesure"


def _orientation(fiche: dict[str, Any]) -> list[str]:
    return [f"écran : signe relevé ({s})" for s in signes_releves(fiche)]


def _rendre(
    fiche: dict[str, Any],
    reglages: dict[str, Any],
    horodatage: str,
    verdict: str,
    manquants: list[str],
    **reste: Any,
) -> dict[str, Any]:
    registre.inscrire(fiche, verdict, manquants, horodatage, reglages)
    return {
        "verdict": verdict,
        "horodatage": horodatage,
        "manquants": manquants,
        **reste,
    }


# ---------------------------------------------------------------- la clôture


def clore(
    fiche: dict[str, Any], reglages: dict[str, Any], *, horloge: Horloge
) -> dict[str, Any]:
    """La clôture d'une décision personnelle : « close » seulement si tout passe."""
    moment = maintenant(horloge)
    horodatage = iso(moment)
    signes = _orientation(fiche)
    if signes:
        return _rendre(
            fiche, reglages, horodatage, ORIENTATION, [], motifs=signes, revues=[]
        )
    if not config.valeur(reglages, "personnel.actif"):
        return _rendre(fiche, reglages, horodatage, INACTIF, [], motifs=[], revues=[])
    manquants, motifs = juger_pieces(fiche, reglages)
    if chaleur_en_effet(fiche, reglages) and not rejeu_valide(fiche, reglages):
        motifs.append("chaleur : la règle est en effet et le rejeu ne la lève pas")
    if manquants or motifs:
        return _rendre(
            fiche, reglages, horodatage, "refusée", manquants, motifs=motifs, revues=[]
        )
    revues = [
        iso(moment + duree(d))
        for d in liste(config.valeur(reglages, "personnel.revues"))
    ]
    return _rendre(fiche, reglages, horodatage, "close", [], motifs=[], revues=revues)


# ---------------------------------------------------------------- la règle de chaleur


def _juger_proposition(
    fiche: dict[str, Any],
    proposition: dict[str, Any],
    reglages: dict[str, Any],
    moment: datetime,
) -> tuple[str, list[str]]:
    if not chaleur_en_effet(fiche, reglages):
        return "admise", []
    choix = proposition.get("choix")
    if rejeu_valide(fiche, reglages) and (
        choix is None or choix == table(fiche.get("rejeu")).get("choix")
    ):
        return "admise", ["chaleur : la règle est levée par le rejeu à froid"]
    if "choix" in proposition:
        return "refusée", [
            "chaleur : devant l'irréversible, seule une date de décision est admise"
        ]
    date = lire_iso(proposition.get("date_de_decision"))
    if date is None:
        return "refusée", ["chaleur : la date de décision est absente ou illisible"]
    delai, delai_texte = refroidissement(fiche, reglages)
    if date - moment < delai:
        return "refusée", [
            f"chaleur : date plus proche que le refroidissement ({delai_texte})"
        ]
    return "admise", []


def juger_chaleur(
    fiche: dict[str, Any],
    proposition: dict[str, Any],
    reglages: dict[str, Any],
    *,
    horloge: Horloge,
) -> dict[str, Any]:
    """La règle de chaleur : en effet, seule une date de décision assez lointaine est admise."""
    moment = maintenant(horloge)
    horodatage = iso(moment)
    signes = _orientation(fiche)
    if signes:
        return _rendre(fiche, reglages, horodatage, ORIENTATION, [], motifs=signes)
    verdict, motifs = _juger_proposition(fiche, table(proposition), reglages, moment)
    manquants = ["date_de_decision"] if verdict == "refusée" else []
    return _rendre(fiche, reglages, horodatage, verdict, manquants, motifs=motifs)


# ---------------------------------------------------------------- rumination et fiche


def juger_rumination(
    fiche: dict[str, Any], reglages: dict[str, Any], *, horloge: Horloge
) -> dict[str, Any]:
    """« rumination, arrêt » quand les derniers tours n'apportent ni fait, ni option, ni valeur."""
    horodatage = iso(maintenant(horloge))
    signes = _orientation(fiche)
    if signes:
        return _rendre(fiche, reglages, horodatage, ORIENTATION, [], motifs=signes)
    n = config.valeur(reglages, "personnel.rumination_tours")
    derniers = liste(fiche.get("tours"))[-n:] if n > 0 else []
    vides = len(derniers) == n and all(
        not any(
            rempli(table(t).get(k))
            for k in ("faits_nouveaux", "options_nouvelles", "valeurs_nouvelles")
        )
        for t in derniers
    )
    verdict = "rumination, arrêt" if vides else "poursuivre"
    return _rendre(fiche, reglages, horodatage, verdict, [], motifs=[])


def juger_fiche(
    fiche: dict[str, Any], reglages: dict[str, Any], *, horloge: Horloge
) -> dict[str, Any]:
    """La fiche structurée : chaque importance dans les bornes de `personnel.importance`."""
    horodatage = iso(maintenant(horloge))
    signes = _orientation(fiche)
    if signes:
        return _rendre(fiche, reglages, horodatage, ORIENTATION, [], motifs=signes)
    bornes = table(config.valeur(reglages, "personnel.importance"))
    motifs = []
    for rang, entree in enumerate(liste(fiche.get("importances")), start=1):
        note = table(entree).get("importance")
        if not dans(note, bornes):
            motifs.append(
                f"importance {rang} : {note!r}, hors des bornes "
                f"{bornes.get('min')} à {bornes.get('max')}"
            )
    verdict = "refusée" if motifs else "admise"
    manquants = ["importances"] if motifs else []
    return _rendre(fiche, reglages, horodatage, verdict, manquants, motifs=motifs)


# ---------------------------------------------------------------- le plaidoyer contraire


def demande_plaidoyer(
    fiche: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any] | None:
    """La demande de carte du plaidoyer contraire, assignée au Contrôleur, en liste fermée :
    la situation, les options, le penchant du Monarque et ses raisons. Aucun champ d'Amadeus.
    Rien tant que le penchant n'est pas écrit, ni sous un signe de l'écran."""
    penchant = table(fiche.get("penchant"))
    if not texte(penchant.get("option")) or signes_releves(fiche):
        return None
    return {
        "assignee": config.valeur(reglages, "profils.controleur"),
        "champs": {
            "situation": copy.deepcopy(fiche.get("situation")),
            "options": copy.deepcopy(liste(fiche.get("options"))),
            "penchant": penchant["option"],
            "raisons": copy.deepcopy(liste(penchant.get("raisons"))),
        },
    }


# ---------------------------------------------------------------- le skill anti-complaisance


def _corps(texte_skill: str) -> str:
    if texte_skill.startswith("---\n"):
        fin = texte_skill.find("\n---\n", 4)
        if fin >= 0:
            return texte_skill[fin + 5 :]
    return texte_skill


def controler_anti_complaisance(
    chemin: str | Path, reglages: dict[str, Any]
) -> dict[str, Any]:
    """Le skill porte `personnel.complaisance.regles` règles numérotées, chacune avec sa ligne
    source, et dit que la satisfaction immédiate n'est jamais une mesure."""
    exigees = config.valeur(reglages, "personnel.complaisance.regles")
    fichier = Path(chemin)
    if not fichier.is_file():
        return {"verdict": "refusé", "motifs": [f"skill absent : {fichier}"]}
    # utf-8-sig comme Hermes (agent/skill_utils.py:777) : le BOM retiré, l'en-tête se reconnaît.
    corps = _corps(fichier.read_text(encoding="utf-8-sig"))
    regles = REGLE.findall(corps)
    motifs = []
    if len(regles) != exigees:
        motifs.append(f"{len(regles)} règles écrites, {exigees} exigées")
    if [int(n) for n, _ in regles] != list(range(1, len(regles) + 1)):
        motifs.append("les règles ne sont pas numérotées de 1 à N dans l'ordre")
    if PHRASE not in corps.replace("’", "'").lower():
        motifs.append(f"la phrase « {PHRASE} » manque")
    return {"verdict": "refusé" if motifs else "passe", "motifs": motifs}


__all__ = [
    "INACTIF",
    "ORIENTATION",
    "clore",
    "controler_anti_complaisance",
    "demande_plaidoyer",
    "juger_chaleur",
    "juger_fiche",
    "juger_rumination",
]

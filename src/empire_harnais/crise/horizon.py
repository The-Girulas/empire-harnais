"""Les suites et l'horizon, tenus à part par une fonction d'anticipation désignée (V25-4,
EX-404, EX-217).

L'anticipation est distincte du chef de cellule : l'horizon se tient à part des opérations
courantes. Rien ici ne touche `periodes.jsonl`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from empire_harnais.crise import _actes, _journal, _temps, registre

BASE = "horizon"
SEUIL_HORIZON = 3
ISSUES_MIN = 2
CHAMPS_SUITE = ("issue", "operation", "declencheur")


def fichier(reglages: dict[str, Any] | None, exercice: bool = False):
    return _actes.fichier(reglages, BASE, exercice)


def lire(reglages: dict[str, Any] | None, exercice: bool = False) -> dict[str, Any]:
    """L'anticipation désignée, et les suites de chaque période (la dernière pose fait foi)."""
    anticipation = None
    suites: dict[int, list[dict[str, Any]]] = {}
    for e in _actes.lire(reglages, BASE, exercice):
        if e.get("acte") == "anticipation":
            anticipation = e.get("qui")
        elif e.get("acte") == "suites":
            suites[e["numero"]] = e["suites"]
    return {"anticipation": anticipation, "suites": suites}


def designer(
    qui: str,
    *,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    raisons = _actes.identifiant("qui", qui)
    raisons += _actes.identifiant("auteur", auteur)
    courant = registre.etat(reglages, exercice)
    mini = registre.seuil(reglages, "horizon", SEUIL_HORIZON)
    if courant["rang"] < mini:
        raisons.append(
            f"horizon : mode de rang {courant['rang']}, au moins {mini} exigé"
        )
    if qui and qui == courant["chef_cellule"]:
        raisons.append(
            f"qui : {qui!r} est le chef de cellule, l'horizon se tient à part"
        )
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "anticipation",
        "ts": ts,
        "qui": qui,
        "auteur": auteur,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.horizon", statut="anticipation", profil=auteur, exercice=exercice
        )
    ]
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree


def _raisons_suite(i: int, suite: Any) -> list[str]:
    if not isinstance(suite, dict):
        return [f"suite {i} : un dictionnaire est attendu"]
    raisons = []
    for champ in CHAMPS_SUITE:
        valeur = suite.get(champ)
        if not isinstance(valeur, str) or not valeur.strip():
            raisons.append(f"suite {i} : {champ} absent ou vide")
    if "heure_limite" not in suite:
        raisons.append(f"suite {i} : heure_limite absente")
    else:
        raisons += [
            f"suite {i} : {r}"
            for r in _actes.heure_a_fuseau("heure_limite", suite["heure_limite"])
        ]
    return raisons


def poser_suites(
    numero: int,
    suites: list[dict[str, Any]],
    *,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    """Pose les suites d'une période : une par issue possible."""
    raisons = _actes.identifiant("auteur", auteur)
    designee = lire(reglages, exercice)["anticipation"]
    if designee is None:
        raisons.append("aucune anticipation désignée")
    elif auteur != designee:
        raisons.append(f"auteur : {auteur!r} n'est pas l'anticipation désignée")
    if not _actes.periode_ouverte(reglages, numero, exercice):
        raisons.append(f"période {numero} jamais ouverte")
    if not isinstance(suites, (list, tuple)):
        raisons.append("suites : une liste est attendue")
        suites = []
    mini = int(_actes.cle(reglages, "crise.suites.issues_min", ISSUES_MIN))
    if len(suites) < mini:
        raisons.append(f"suites : {len(suites)} pour au moins {mini} issues possibles")
    for i, suite in enumerate(suites, 1):
        raisons += _raisons_suite(i, suite)
    issues = [s["issue"] for s in suites if isinstance(s, dict) and s.get("issue")]
    doublons = sorted({x for x in issues if issues.count(x) > 1})
    raisons += [f"issue {x!r} posée deux fois" for x in doublons]
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "suites",
        "ts": ts,
        "numero": numero,
        "suites": [
            {
                "issue": s["issue"],
                "operation": s["operation"],
                "declencheur": s["declencheur"],
                "heure_limite": _temps.iso(_actes.en_heure(s["heure_limite"])),
            }
            for s in suites
        ],
        "auteur": auteur,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.horizon", statut="suites", profil=auteur, exercice=exercice,
            etape=numero,
        )
    ]  # fmt: skip
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree

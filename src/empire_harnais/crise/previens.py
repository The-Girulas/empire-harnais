"""Le « préviens-moi si » lié à une décision en attente (V25-3, EX-221, EX-226).

Une courte liste, revue à chaque période, close avant la sortie. Une décision prise clôt les
siens : ils n'ont plus d'objet.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from empire_harnais.crise import _actes, _journal, _temps, attente

BASE = "previens"
MAX_PAR_DEFAUT = 5


def fichier(reglages: dict[str, Any] | None, exercice: bool = False):
    return _actes.fichier(reglages, BASE, exercice)


def lire(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    return _actes.lire(reglages, BASE, exercice)


def ouverts(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    """Les « préviens-moi si » ouverts, dans l'ordre de leur pose."""
    liste: dict[str, dict[str, Any]] = {}
    for e in lire(reglages, exercice):
        if e.get("acte") == "pose":
            liste[e["identifiant"]] = {
                "identifiant": e["identifiant"],
                "condition": e["condition"],
                "decision": e["decision"],
                "ts": e["ts"],
            }
        elif e.get("acte") == "clos":
            liste.pop(e.get("identifiant"), None)
    return list(liste.values())


def poser(
    identifiant: str,
    *,
    condition: str,
    decision: str,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    raisons = _actes.identifiant("identifiant", identifiant)
    raisons += _actes.identifiant("auteur", auteur)
    raisons += _actes.texte_plein("condition", condition)
    courants = ouverts(reglages, exercice)
    if any(o["identifiant"] == identifiant for o in courants):
        raisons.append(f"identifiant : {identifiant!r} est déjà ouvert")
    if not any(
        e["identifiant"] == decision for e in attente.en_attente(reglages, exercice)
    ):
        raisons.append(f"decision : {decision!r} n'est pas en attente")
    maxi = int(_actes.cle(reglages, "crise.previens.max", MAX_PAR_DEFAUT))
    if len(courants) >= maxi:
        raisons.append(
            f"liste pleine : {maxi} « préviens-moi si » ouverts, au plus {maxi}"
        )
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "pose",
        "ts": ts,
        "identifiant": identifiant,
        "condition": condition,
        "decision": decision,
        "auteur": auteur,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.previens", statut="pose", profil=auteur, exercice=exercice
        )
    ]
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree


def revoir(
    numero: int,
    identifiants: list[str],
    *,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    """Note la revue de ces « préviens-moi si » à la période `numero`."""
    raisons = _actes.identifiant("auteur", auteur)
    if not _actes.periode_ouverte(reglages, numero, exercice):
        raisons.append(f"période {numero} jamais ouverte")
    if not isinstance(identifiants, (list, tuple)) or not identifiants:
        raisons.append("identifiants : au moins un « préviens-moi si » est exigé")
        identifiants = []
    ouverts_ = {o["identifiant"] for o in ouverts(reglages, exercice)}
    raisons += [
        f"identifiant {i!r} : pas ouvert" for i in identifiants if i not in ouverts_
    ]
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "revu",
        "ts": ts,
        "numero": numero,
        "identifiants": list(identifiants),
        "auteur": auteur,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.previens", statut="revu", profil=auteur, exercice=exercice,
            etape=numero,
        )
    ]  # fmt: skip
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree


def a_revoir(
    numero: int, reglages: dict[str, Any] | None, exercice: bool = False
) -> list[str]:
    """Les ouverts, triés, qu'aucune revue de cette période ne nomme."""
    revus: set[str] = set()
    for e in lire(reglages, exercice):
        if e.get("acte") == "revu" and e.get("numero") == numero:
            revus.update(e.get("identifiants") or [])
    return sorted(
        o["identifiant"]
        for o in ouverts(reglages, exercice)
        if o["identifiant"] not in revus
    )


def clore(
    identifiant: str,
    *,
    auteur: str,
    raison: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    raisons = _actes.identifiant("auteur", auteur)
    raisons += _actes.texte_plein("raison", raison)
    if not any(o["identifiant"] == identifiant for o in ouverts(reglages, exercice)):
        raisons.append(f"identifiant : {identifiant!r} pas ouvert")
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "clos",
        "ts": ts,
        "identifiant": identifiant,
        "auteur": auteur,
        "raison": raison,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.previens", statut="clos", profil=auteur, exercice=exercice
        )
    ]
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree

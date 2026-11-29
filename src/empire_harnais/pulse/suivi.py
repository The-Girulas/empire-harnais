"""Le score de Brier par général et les retours mesurés par type (V2-3 ; EX-207, EX-249, EX-280).

Pulse part de l'existant (P97) : le score et son verdict sont ceux de
`decision.suivi.noter_previsions`, le taux d'approbation celui de
`marechale.approbation.taux_approbation`. Rien n'est recalculé à côté.
"""

from __future__ import annotations

import statistics
from datetime import datetime, timedelta
from typing import Any

from empire_harnais import config
from empire_harnais.decision.suivi import noter_previsions
from empire_harnais.marechale.approbation import taux_approbation
from empire_harnais.pulse.couts import moment, reglage

ISSUES = ("approuve", "corrige", "refuse")
SEMAINE = timedelta(days=7)


def _nombre(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def brier_par_general(
    previsions: list[dict[str, Any]], reglages: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Par profil : `score`, `verdict`, `notees`, `en_attente` (V23-12). Une prévision mal
    formée lève ValueError, avec son rang compté à partir de 1."""
    par_profil: dict[str, list[dict[str, Any]]] = {}
    for rang, p in enumerate(previsions, start=1):
        if not isinstance(p, dict):
            raise ValueError(f"prévision {rang} : une table est attendue")
        profil = p.get("profil")
        if not isinstance(profil, str) or not profil.strip():
            raise ValueError(f"prévision {rang} : le profil manque")
        proba = p.get("probabilite")
        if not _nombre(proba) or not 0 <= proba <= 1:
            raise ValueError(f"prévision {rang} : la probabilité doit aller de 0 à 1")
        if p.get("arrivee") not in (True, False, None):
            raise ValueError(f"prévision {rang} : arrivée vraie, fausse ou None")
        par_profil.setdefault(profil, []).append(p)
    notes = {}
    for profil, lot in par_profil.items():
        resolues = [p for p in lot if isinstance(p.get("arrivee"), bool)]
        if resolues:
            note = noter_previsions(resolues, reglages)
            score, verdict = note["score"], note["verdict"]
        else:
            score, verdict = None, "en_attente"
        notes[profil] = {
            "score": score,
            "verdict": verdict,
            "notees": len(resolues),
            "en_attente": len(lot) - len(resolues),
        }
    return notes


def _verifier_retour(rang: int, r: Any) -> dict[str, Any]:
    if not isinstance(r, dict):
        raise ValueError(f"retour {rang} : une table est attendue")
    type_ = r.get("type")
    if not isinstance(type_, str) or not type_.strip():
        raise ValueError(f"retour {rang} : le type manque")
    if r.get("issue") not in ISSUES:
        raise ValueError(f"retour {rang} : l'issue doit être {', '.join(ISSUES)}")
    allers = r.get("allers_retours")
    if isinstance(allers, bool) or not isinstance(allers, int) or allers < 1:
        raise ValueError(
            f"retour {rang} : allers_retours doit être un entier d'au moins 1"
        )
    try:
        demande = moment(r.get("demande"), "demande")
        reponse = moment(r.get("reponse"), "reponse")
    except ValueError as exc:
        raise ValueError(f"retour {rang} : {exc}") from None
    return {
        "type": type_,
        "issue": r["issue"],
        "demande": demande,
        "reponse": reponse,
        "allers_retours": allers,
    }


def _hausse_durable(
    lots: list[dict[str, Any]], maintenant: datetime, semaines: int
) -> bool:
    """Chacune des dernières `semaines` semaines a un retour, et la moyenne des allers-retours
    croît strictement de la plus ancienne à la plus récente."""
    if semaines < 2:
        return False
    moyennes = []
    for k in range(semaines):
        haut = maintenant - SEMAINE * k
        bas = maintenant - SEMAINE * (k + 1)
        dans = [x["allers_retours"] for x in lots if bas <= x["reponse"] < haut]
        if not dans:
            return False
        moyennes.append(sum(dans) / len(dans))
    chronologique = moyennes[::-1]
    return all(a < b for a, b in zip(chronologique, chronologique[1:]))


def mesurer_retours(
    retours: list[dict[str, Any]], reglages: dict[str, Any], *, maintenant: Any
) -> dict[str, dict[str, Any]]:
    """Les retours mesurés par type (V23-13). Un retour mal formé lève ValueError, avec son
    rang compté à partir de 1."""
    instant = moment(maintenant, "maintenant")
    lus = [_verifier_retour(rang, r) for rang, r in enumerate(retours, start=1)]
    taux = taux_approbation(
        {"type": x["type"], "approuve": x["issue"] == "approuve"} for x in lus
    )
    seuil = config.valeur(reglages, "long_cours.retours_conversion_notification", None)
    minimum = reglage(reglages, "pulse.retours.minimum")
    semaines = reglage(reglages, "pulse.retours.hausse_semaines")
    mesures = {}
    for type_, t in taux.items():
        lot = [x for x in lus if x["type"] == type_]
        delais = [(x["reponse"] - x["demande"]).total_seconds() for x in lot]
        mesures[type_] = {
            "nombre": t["nombre"],
            "taux_approbation": t["taux"],
            "taux_correction": sum(x["issue"] == "corrige" for x in lot) / len(lot),
            "delai_median_s": statistics.median(delais),
            "allers_retours_moyen": sum(x["allers_retours"] for x in lot) / len(lot),
            "vers_notification": bool(
                _nombre(seuil)
                and seuil > 0
                and t["nombre"] >= minimum
                and t["taux"] >= seuil
            ),
            "hausse_durable": _hausse_durable(lot, instant, semaines),
        }
    return mesures

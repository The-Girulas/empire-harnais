"""La logistique du chef : sommeil, repas, relèves, et la proposition de relève ou de report
au-delà du seuil de fatigue (V25-5, EX-223)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from empire_harnais.crise import _actes, _journal, _temps, attente, registre
from empire_harnais.crise.modes import ActeRefuse

QUOI = ("sommeil_debut", "sommeil_fin", "repas", "releve")
BASE = "logistique"
REPAS_PAR_DEFAUT = "6h"


def fichier(reglages: dict[str, Any] | None, exercice: bool = False):
    return _actes.fichier(reglages, BASE, exercice)


def noter(
    quoi: str,
    *,
    qui: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    raisons = _actes.hors_crise(reglages, exercice)
    if quoi not in QUOI:
        raisons.append(f"quoi : {quoi!r} hors de {', '.join(QUOI)}")
    raisons += _actes.identifiant("qui", qui)
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {"acte": quoi, "ts": ts, "quoi": quoi, "qui": qui, "exercice": exercice}
    evenements = [
        _actes.evenement(
            ts, "crise.logistique", statut=quoi, profil=qui, exercice=exercice
        )
    ]
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree


def _depart(reglages: dict[str, Any] | None, exercice: bool) -> datetime | None:
    """La première déclaration depuis le dernier retour au rang 0 ; None hors crise."""
    entrees = registre.lire(reglages, exercice)
    dernier_zero = -1
    for i, e in enumerate(entrees):
        if e.get("rang") == 0:
            dernier_zero = i
    for e in entrees[dernier_zero + 1 :]:
        if e.get("acte") == "declaration":
            return _temps.lire_iso(e.get("ts"))
    return None


def _secondes(de: datetime, a: datetime) -> int:
    return max(0, int((a - de).total_seconds()))


def bilan(
    qui: str,
    reglages: dict[str, Any] | None,
    maintenant: datetime,
    exercice: bool = False,
) -> dict[str, Any]:
    """L'éveil et le temps depuis le repas de `qui`, et ce qu'il faut proposer."""
    if maintenant.tzinfo is None:
        raise ActeRefuse(["maintenant : une heure à fuseau est exigée"])
    vide: dict[str, Any] = {
        "eveil": 0,
        "depuis_repas": 0,
        "endormi": False,
        "propositions": [],
        "a_reporter": [],
    }
    if registre.etat(reglages, exercice)["rang"] == 0:
        return vide
    depart = _depart(reglages, exercice)
    if depart is None:
        return vide
    actes: list[tuple[datetime, str]] = []
    for e in _actes.lire(reglages, BASE, exercice):
        moment = _temps.lire_iso(e.get("ts"))
        if (
            e.get("qui") == qui
            and moment is not None
            and depart <= moment <= maintenant
        ):
            actes.append((moment, e.get("quoi")))
    sommeils = [(m, q) for m, q in actes if q in ("sommeil_debut", "sommeil_fin")]
    repas = [m for m, q in actes if q == "repas"]
    endormi = bool(sommeils) and sommeils[-1][1] == "sommeil_debut"
    fins = [m for m, q in sommeils if q == "sommeil_fin"]
    eveil = 0 if endormi else _secondes(fins[-1] if fins else depart, maintenant)
    depuis_repas = _secondes(repas[-1] if repas else depart, maintenant)
    propositions: list[str] = []
    a_reporter: list[str] = []
    if not endormi:
        fatigue = _actes.cle(reglages, "crise.fatigue", {}) or {}
        seuil = _temps.duree(fatigue.get("min", registre.FATIGUE_MIN))
        if eveil >= seuil.total_seconds():
            propositions += ["releve", "report_sans_retour"]
            grave = attente.echelle(reglages)[-1]
            a_reporter = [
                e["identifiant"]
                for e in attente.en_attente(reglages, exercice)
                if e["reversibilite"] == grave
            ]
        repas_max = _temps.duree(
            _actes.cle(reglages, "crise.logistique.repas", REPAS_PAR_DEFAUT)
        )
        if depuis_repas >= repas_max.total_seconds():
            propositions.append("repas")
    return {
        "eveil": eveil,
        "depuis_repas": depuis_repas,
        "endormi": endormi,
        "propositions": propositions,
        "a_reporter": a_reporter,
    }

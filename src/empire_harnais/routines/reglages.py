"""Les réglages des routines d'Amadeus, lus chacun par son nom pointé entier.

Une clé se lit en littéral, hors docstring : c'est ainsi que le relevé de X39 reconnaît une clé
lue (règle 5 des règles communes de J2). Un refus lève `config.ReglagesInvalides` (un
`ValueError`), dont le motif nomme la clé. Les valeurs de l'exemple sont dans `empire.yaml`
(sections `canaux`, `alertes`, `briefings`, `suivi`, `enlisement`, `tolerances`).
"""

from __future__ import annotations

import re
from typing import Any, NoReturn

from empire_harnais import config
from empire_harnais.config import Erreur, ReglagesInvalides

CLE_DISCORD = "alertes.discord"
CLE_BRIEFING = "alertes.briefing"
CLE_REGISTRE = "alertes.registre"
CLE_NIVEAUX = "alertes.niveaux"
CLE_SEUIL_INCIDENT = "alertes.seuil_incident"
CLE_MOMENTS = "briefings.moments"
CLE_HEURES = "briefings.heures"
CLE_BOTS_DISCORD = "canaux.bots_discord"
CLE_QUOTIDIEN = "canaux.quotidien"
CLE_TELEGRAM = "canaux.telegram"
CLE_URGENT = "canaux.urgent"
CLE_INTERVALLE = "suivi.intervalle"
CLE_ECART_DELAI = "tolerances.ecart_delai_exception"
CLE_REPETITIONS = "enlisement.repetitions"
CLE_ECHECS = "enlisement.echecs_avant_releve"
CLE_RECONCEPTION = "enlisement.corrections_avant_reconception"
CLE_REFUS = "enlisement.refus"
CLE_PILOTE = "enlisement.pilote"
CLE_CAMPAGNE = "boards.campagne"
CLE_SECRETS = "secrets.motifs"

NIVEAUX = ("N1", "N2", "N3", "N4", "N5")
MOMENTS = ("matin", "midi", "soir")
# Un canal de l'Empire donne une cible de livraison de Hermes (cron.md:586, :589, :605).
CIBLES = {"desktop": "bot-chat", "discord": "discord", "telegram": "telegram"}
LISTES = (CLE_DISCORD, CLE_BRIEFING, CLE_REGISTRE)
# suivi.intervalle : l'unité de l'Empire, puis celle de Hermes (cron/jobs.py:673-682).
UNITES = {"min": "m", "h": "h", "j": "d"}
INTERVALLE = re.compile(r"([0-9]+)(min|h|j)")
HEURE = re.compile(r"([01]?[0-9]|2[0-3]):([0-5][0-9])")


def refuser(cle: str, valeur: Any, attendu: str) -> NoReturn:
    raise ReglagesInvalides([Erreur(cle, valeur, attendu)])


def _valeur(reglages: dict[str, Any], cle: str) -> Any:
    return config.valeur(reglages, cle, None)


def _entier(cle: str, valeur: Any) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        refuser(cle, valeur, "un entier, au moins 1")
    return valeur


# ---------------------------------------------------------------- les canaux et les briefings


def cible(reglages: dict[str, Any], cle: str) -> str:
    """La cible de livraison d'un canal (`canaux.urgent` ou `canaux.quotidien`)."""
    canal = _valeur(reglages, cle)
    if not isinstance(canal, str) or canal not in CIBLES:
        refuser(cle, canal, "desktop, discord ou telegram")
    return CIBLES[canal]


def verifier_plateformes(reglages: dict[str, Any], cibles: set[str]) -> None:
    """Une cible Discord exige un bot Discord ; une cible Telegram, `canaux.telegram` vrai."""
    if "discord" in cibles:
        bots = _valeur(reglages, CLE_BOTS_DISCORD)
        if isinstance(bots, bool) or not isinstance(bots, int) or bots < 1:
            refuser(CLE_BOTS_DISCORD, bots, "au moins 1 : un canal livre sur Discord")
    if "telegram" in cibles and _valeur(reglages, CLE_TELEGRAM) is not True:
        refuser(
            CLE_TELEGRAM,
            _valeur(reglages, CLE_TELEGRAM),
            "true : un canal livre sur Telegram",
        )


def cadence(reglages: dict[str, Any]) -> str:
    """Le `schedule` du suivi et de la Vigie : `every <n>m|h|d` (cron.md:64, :187)."""
    brut = _valeur(reglages, CLE_INTERVALLE)
    forme = INTERVALLE.fullmatch(brut) if isinstance(brut, str) else None
    if forme is None or int(forme.group(1)) < 1:
        refuser(CLE_INTERVALLE, brut, "une durée d'au moins une minute, en min, h ou j")
    return f"every {int(forme.group(1))}{UNITES[forme.group(2)]}"


def briefings(reglages: dict[str, Any]) -> list[tuple[str, str]]:
    """(moment, schedule) de chaque briefing : « M H * * * », sans zéro de tête (cron.md:160)."""
    moments = _valeur(reglages, CLE_MOMENTS)
    if (
        not isinstance(moments, list)
        or any(m not in MOMENTS for m in moments)
        or len(set(moments)) != len(moments)
    ):
        refuser(CLE_MOMENTS, moments, "une liste sans doublon de matin, midi et soir")
    heures = _valeur(reglages, CLE_HEURES)
    if not isinstance(heures, list) or len(heures) != len(moments):
        refuser(
            CLE_HEURES,
            heures,
            f"une heure HH:MM par moment de {CLE_MOMENTS} ({len(moments)})",
        )
    rendus = []
    for moment, heure in zip(moments, heures, strict=True):
        forme = HEURE.fullmatch(heure) if isinstance(heure, str) else None
        if forme is None:
            refuser(CLE_HEURES, heure, "une heure HH:MM, de 00:00 à 23:59")
        rendus.append((moment, f"{int(forme.group(2))} {int(forme.group(1))} * * *"))
    return rendus


# ---------------------------------------------------------------- les alertes


def routage(reglages: dict[str, Any]) -> dict[str, str]:
    """La liste de chaque niveau : chaque niveau dans une liste et une seule, sinon refusé."""
    places: dict[str, list[str]] = {n: [] for n in NIVEAUX}
    for cle in LISTES:
        liste = _valeur(reglages, cle)
        if not isinstance(liste, list):
            refuser(cle, liste, "une liste de niveaux, de N1 à N5")
        for niveau in liste:
            if niveau not in places:
                refuser(cle, niveau, "un niveau de N1 à N5")
            places[niveau].append(cle)
    for niveau, cles in places.items():
        if len(cles) != 1:
            refuser(
                f"{CLE_NIVEAUX}.{niveau}",
                cles,
                f"{niveau} dans une seule des listes {', '.join(LISTES)}",
            )
    return {niveau: cles[0] for niveau, cles in places.items()}


def _niveau(reglages: dict[str, Any], niveau: str) -> dict[str, Any]:
    table = _valeur(reglages, CLE_NIVEAUX)
    regle = table.get(niveau) if isinstance(table, dict) else None
    return regle if isinstance(regle, dict) else {}


def delai(reglages: dict[str, Any], niveau: str) -> str:
    return str(_niveau(reglages, niveau).get("delai") or "prochain_briefing")


def regroupe(reglages: dict[str, Any], niveau: str) -> bool:
    return _niveau(reglages, niveau).get("regroupe") is True


def seuil_incident(reglages: dict[str, Any]) -> int | None:
    brut = _valeur(reglages, CLE_SEUIL_INCIDENT)
    return None if brut is None else _entier(CLE_SEUIL_INCIDENT, brut)


def motifs_secrets(reglages: dict[str, Any]) -> list[str]:
    brut = config.valeur(reglages, CLE_SECRETS, config.du_socle(CLE_SECRETS))
    return [str(m) for m in brut or []]


# ---------------------------------------------------------------- le suivi


def boards(reglages: dict[str, Any]) -> list[tuple[str, bool]]:
    """(board, est de campagne) : ceux de `boards.production`, puis celui de `boards.campagne`."""
    production = _valeur(reglages, config.CLE_BOARDS_PRODUCTION) or []
    campagne = _valeur(reglages, CLE_CAMPAGNE)
    vus = [(str(b), b == campagne) for b in production]
    if campagne and campagne not in production:
        vus.append((str(campagne), True))
    return vus


def ecart_delai(reglages: dict[str, Any]) -> float:
    brut = _valeur(reglages, CLE_ECART_DELAI)
    if isinstance(brut, bool) or not isinstance(brut, (int, float)) or brut < 0:
        refuser(CLE_ECART_DELAI, brut, "un nombre, au moins 0")
    return float(brut)


def enlisement(reglages: dict[str, Any]) -> dict[str, int]:
    """Les seuils d'enlisement ; ceux d'`enlisement.pilote` valent sur le board de campagne."""
    refus = _valeur(reglages, CLE_REFUS)
    refus = refus if isinstance(refus, dict) else {}
    pilote = _valeur(reglages, CLE_PILOTE)
    pilote = pilote if isinstance(pilote, dict) else {}
    return {
        "repetitions": _entier(CLE_REPETITIONS, _valeur(reglages, CLE_REPETITIONS)),
        "echecs": _entier(CLE_ECHECS, _valeur(reglages, CLE_ECHECS)),
        "reconception": _entier(CLE_RECONCEPTION, _valeur(reglages, CLE_RECONCEPTION)),
        "refus_consecutifs": _entier(CLE_REFUS, refus.get("consecutifs")),
        "refus_total": _entier(CLE_REFUS, refus.get("total")),
        "pilote_gestes": _entier(CLE_PILOTE, pilote.get("gestes")),
        "pilote_corrections": _entier(CLE_PILOTE, pilote.get("corrections_ratees")),
    }

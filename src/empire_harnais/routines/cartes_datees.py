"""Les cartes datées (N03) : une carte créée par le suivi au créneau voulu.

Hermes a un statut `scheduled` sans heure de départ (`kanban_db.py:3868-3893`) et une routine
ne reçoit aucun argument (`cron/scheduler_script.py:400-428`) : une carte qui doit naître à
une heure ou à une date se crée par le suivi, qui tourne déjà à `suivi.intervalle`. Une carte
garée sans départ est signalée : l'alerte renvoie à `suivi.cartes_datees`.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any, NoReturn

from empire_harnais import config
from empire_harnais.flux.ecrire import IDENTIFIANT

from . import cles
from . import reglages as R
from .actes import Jeu, Prevu
from .enlisement import Executer, Passage
from .tableau import Board

SOURCE = "empire_cartes_datees"
SORTE = "carte_datee"
SORTE_GAREE = "garee"
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
CLES = ("nom", "board", "titre", "corps", "assigne", "heure", "date", "jours")
HEURE = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")
ATTENDU = "une liste d'entrées {nom, board, titre, corps, assigne, heure | date, jours}"


def _refuser(rang: int | None, valeur: Any, quoi: str) -> NoReturn:
    lieu = cles.CLE_CARTES_DATEES + ("" if rang is None else f"[{rang}]")
    R.refuser(lieu, valeur, quoi)


def _texte(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _date(valeur: Any) -> dt.datetime | None:
    try:
        lue = dt.datetime.fromisoformat(valeur) if isinstance(valeur, str) else None
    except ValueError:
        return None
    return lue if lue is not None and lue.tzinfo is not None else None


def _controler(
    rang: int, e: Any, production: list[str], vus: set[str]
) -> dict[str, Any]:
    if not isinstance(e, dict) or set(e) - set(CLES):
        _refuser(rang, e, "une entrée aux clés " + ", ".join(CLES))
    nom = e.get("nom")
    if not isinstance(nom, str) or not IDENTIFIANT.fullmatch(nom) or nom in vus:
        _refuser(rang, nom, "nom : un identifiant court, unique")
    vus.add(nom)
    if e.get("board") not in production:
        _refuser(rang, e.get("board"), "board : un board de boards.production")
    for champ in ("titre", "corps"):
        if not _texte(e.get(champ)):
            _refuser(rang, e.get(champ), f"{champ} : un texte non vide")
    assigne = e.get("assigne")
    if assigne is not None and not (_texte(assigne) and IDENTIFIANT.fullmatch(assigne)):
        _refuser(rang, assigne, "assigne : un profil ou null")
    if ("heure" in e) == ("date" in e):
        _refuser(
            rang, e, "exactement une de heure (HH:MM) et date (ISO 8601 avec fuseau)"
        )
    if "heure" in e and not (
        isinstance(e["heure"], str) and HEURE.fullmatch(e["heure"])
    ):
        _refuser(rang, e["heure"], "heure : HH:MM, de 00:00 à 23:59")
    if "date" in e and _date(e["date"]) is None:
        _refuser(rang, e["date"], "date : ISO 8601 avec fuseau")
    jours = e.get("jours")
    if "jours" in e and ("heure" not in e or not _jours(jours)):
        _refuser(
            rang, jours, "jours : une liste de lundi à dimanche, avec heure seulement"
        )
    return e


def _jours(jours: Any) -> bool:
    return isinstance(jours, list) and bool(jours) and all(j in JOURS for j in jours)


def entrees(reglages: dict[str, Any]) -> list[dict[str, Any]]:
    """Les entrées de `suivi.cartes_datees`, contrôlées ; `ReglagesInvalides` sinon."""
    brut = config.valeur(reglages, cles.CLE_CARTES_DATEES, [])
    if not isinstance(brut, list):
        _refuser(None, brut, ATTENDU)
    production = list(config.valeur(reglages, config.CLE_BOARDS_PRODUCTION, []) or [])
    vus: set[str] = set()
    return [_controler(i, e, production, vus) for i, e in enumerate(brut)]


def _creneaux(e: dict[str, Any], maintenant: float) -> list[dt.datetime]:
    """Les créneaux candidats d'une entrée : sa date, ou son heure du jour et de la veille."""
    if "date" in e:
        return [dt.datetime.fromisoformat(e["date"])]
    h, m = (int(x) for x in e["heure"].split(":"))
    aujourdhui = dt.datetime.fromtimestamp(maintenant).date()
    rendus = []
    for jour in (aujourdhui - dt.timedelta(days=1), aujourdhui):
        if "jours" in e and JOURS[jour.weekday()] not in e["jours"]:
            continue
        rendus.append(dt.datetime.combine(jour, dt.time(h, m)).astimezone())
    return rendus


def creer(
    reglages: dict[str, Any],
    memoire: dict[str, Any],
    maintenant: float,
    executer: Executer | None = None,
) -> Passage:
    """Un passage : crée la carte de chaque créneau échu depuis le dernier passage."""
    liste = entrees(reglages)
    jeu = Jeu(reglages, memoire, executer, SOURCE)
    depuis = jeu.memoire.get("depuis")
    if depuis is None:
        return Passage((), (), jeu.memoire | jeu.sections() | {"depuis": maintenant})
    for e in liste:
        for creneau in _creneaux(e, maintenant):
            if depuis < creneau.timestamp() <= maintenant:
                _carte(jeu, e, creneau.isoformat(timespec="minutes"))
    return Passage(tuple(jeu.actes), tuple(jeu.alertes), jeu.memoire | jeu.sections())


def _carte(jeu: Jeu, e: dict[str, Any], creneau: str) -> None:
    cle = f"carte-datee:{e['nom']}:{creneau}"
    if not jeu.a_faire(cle):
        return
    commande = jeu.creer(e["board"], e["titre"], e["corps"], cle, e.get("assigne"))
    texte = f"Carte datée : {e['nom']} ({e['board']}), créneau {creneau}"
    jeu.jouer(
        Prevu(
            SORTE,
            e["board"],
            e["nom"],
            e["nom"],
            cle,
            (commande,),
            "N5",
            texte,
            None,
            True,
        )
    )


def garees(
    reglages: dict[str, Any], lus: list[tuple[Board, bool]]
) -> list[tuple[str, dict]]:
    """(clé, alerte N3) de chaque carte au statut `scheduled`, sans heure de départ."""
    from .suivi import SOURCE_SUIVI

    rendues = []
    for board, _campagne in lus:
        for carte in board.cartes.values():
            if carte.statut != "scheduled":
                continue
            texte = (
                f"Carte garée sans départ : la carte {carte.ident} ({board.nom}) est au "
                "statut scheduled, que Hermes ne fait partir à aucune heure ; une carte à "
                "heure fixe se crée par suivi.cartes_datees."
            )
            alerte = {"niveau": "N3", "texte": texte, "source": SOURCE_SUIVI}
            alerte |= {"carte": carte.ident, "board": board.nom, "sorte": SORTE_GAREE}
            rendues.append((f"{board.nom}:{carte.ident}:{SORTE_GAREE}", alerte))
    return rendues

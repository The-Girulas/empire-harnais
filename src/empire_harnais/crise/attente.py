"""Les décisions en attente, classées sur trois axes (V25-2, EX-218).

Les trois axes : la réversibilité, le délai avant dommage, la demi-vie de l'information ; et
l'heure limite d'information. L'échéance d'une décision est la plus tôt du dommage et de
l'heure limite ; la demi-vie est signalée sans bloquer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from empire_harnais.crise import _actes, _journal, _temps
from empire_harnais.crise.modes import ActeRefuse

REVERSIBILITE_PAR_DEFAUT = ("reversible", "couteuse", "irreversible")
BASE = "attente"


def echelle(reglages: dict[str, Any] | None) -> list[str]:
    """`crise.classement.reversibilite`, de la moins grave à la plus grave."""
    brute = _actes.cle(
        reglages, "crise.classement.reversibilite", REVERSIBILITE_PAR_DEFAUT
    )
    return [str(x) for x in brute]


def fichier(reglages: dict[str, Any] | None, exercice: bool = False):
    return _actes.fichier(reglages, BASE, exercice)


def lire(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    return _actes.lire(reglages, BASE, exercice)


def en_attente(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    """Les entrées `attente` non décidées, dans l'ordre."""
    ouvertes: dict[str, dict[str, Any]] = {}
    for e in lire(reglages, exercice):
        if e.get("acte") == "attente":
            ouvertes[e["identifiant"]] = e
        elif e.get("acte") == "decidee":
            ouvertes.pop(e.get("identifiant"), None)
    return list(ouvertes.values())


def poser(
    identifiant: str,
    *,
    decision: str,
    reversibilite: str,
    delai_dommage: str,
    demi_vie: str,
    heure_limite: datetime,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    """Pose une décision en attente ; refuse avec toutes ses raisons, sans rien écrire."""
    raisons = _actes.hors_crise(reglages, exercice)
    raisons += _actes.identifiant("identifiant", identifiant)
    raisons += _actes.identifiant("auteur", auteur)
    if isinstance(identifiant, str) and any(
        e["identifiant"] == identifiant for e in en_attente(reglages, exercice)
    ):
        raisons.append(f"identifiant : {identifiant!r} est déjà en attente")
    raisons += _actes.texte_plein("decision", decision)
    echelle_ = echelle(reglages)
    if reversibilite not in echelle_:
        raisons.append(
            f"reversibilite : {reversibilite!r} hors de {', '.join(echelle_)}"
        )
    raisons += _actes.duree_lisible("delai_dommage", delai_dommage)
    raisons += _actes.duree_lisible("demi_vie", demi_vie)
    if not isinstance(heure_limite, datetime) or heure_limite.tzinfo is None:
        raisons.append("heure_limite : une heure à fuseau est exigée")
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "attente",
        "ts": ts,
        "identifiant": identifiant,
        "decision": decision,
        "reversibilite": reversibilite,
        "delai_dommage": delai_dommage,
        "demi_vie": demi_vie,
        "heure_limite": _temps.iso(heure_limite),
        "auteur": auteur,
        "exercice": exercice,
    }
    evenements = [
        _actes.evenement(
            ts, "crise.attente", statut="posee", profil=auteur, exercice=exercice
        )
    ]
    _journal.ecrire_actes([(fichier(reglages, exercice), entree)], evenements, reglages)
    return entree


def decider(
    identifiant: str,
    *,
    auteur: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    """Décide une décision en attente et clôt les « préviens-moi si » qui lui sont liés."""
    from empire_harnais.crise import previens

    raisons = _actes.identifiant("auteur", auteur)
    if not any(e["identifiant"] == identifiant for e in en_attente(reglages, exercice)):
        raisons.append(f"identifiant : {identifiant!r} inconnu ou déjà décidé")
    _actes.refuser(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "acte": "decidee",
        "ts": ts,
        "identifiant": identifiant,
        "auteur": auteur,
        "exercice": exercice,
    }
    ecritures = [(fichier(reglages, exercice), entree)]
    evenements = [
        _actes.evenement(
            ts, "crise.attente", statut="decidee", profil=auteur, exercice=exercice
        )
    ]
    for ouvert in previens.ouverts(reglages, exercice):
        if ouvert["decision"] != identifiant:
            continue
        clos = {
            "acte": "clos",
            "ts": ts,
            "identifiant": ouvert["identifiant"],
            "auteur": auteur,
            "raison": "decision_prise",
            "exercice": exercice,
        }
        ecritures.append((previens.fichier(reglages, exercice), clos))
        evenements.append(
            _actes.evenement(
                ts, "crise.previens", statut="clos", profil=auteur, exercice=exercice
            )
        )
    _journal.ecrire_actes(ecritures, evenements, reglages)
    return entree


def classer(
    reglages: dict[str, Any] | None, maintenant: datetime, exercice: bool = False
) -> list[dict[str, Any]]:
    """Chaque décision en attente avec son échéance ; l'échéance la plus proche d'abord, puis
    la plus grave, puis l'identifiant."""
    if maintenant.tzinfo is None:
        raise ActeRefuse(["maintenant : une heure à fuseau est exigée"])
    echelle_ = echelle(reglages)
    lignes: list[tuple[Any, dict[str, Any]]] = []
    for e in en_attente(reglages, exercice):
        pose = _temps.lire_iso(e["ts"])
        limite = _temps.lire_iso(e["heure_limite"])
        if pose is None or limite is None:
            raise ActeRefuse([f"{e['identifiant']} : heure illisible au fichier"])
        dommage = pose + _temps.duree(e["delai_dommage"])
        echeance = min(dommage, limite)
        gravite = (
            echelle_.index(e["reversibilite"]) if e["reversibilite"] in echelle_ else -1
        )
        ligne = {
            "identifiant": e["identifiant"],
            "reversibilite": e["reversibilite"],
            "dommage": _temps.iso(dommage),
            "heure_limite": _temps.iso(limite),
            "echeance": _temps.iso(echeance),
            "demi_vie_atteinte": maintenant >= pose + _temps.duree(e["demi_vie"]),
            "echue": maintenant >= echeance,
        }
        lignes.append(((echeance, -gravite, e["identifiant"]), ligne))
    lignes.sort(key=lambda x: x[0])
    return [ligne for _, ligne in lignes]

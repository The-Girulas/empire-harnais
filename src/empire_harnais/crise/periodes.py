"""La période en huit temps, la cellule de réflexion, le journal des décisions (K-6, K-7)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from empire_harnais import config
from empire_harnais.crise import _journal, _temps, registre
from empire_harnais.crise.modes import ActeRefuse

TEMPS_PAR_DEFAUT: tuple[str, ...] = (
    "point_situation",
    "previens_moi_si",
    "objectifs",
    "options",
    "decision",
    "taches",
    "execution",
    "revue",
)
TEMPOS = ("debut", "stable", "juridique_personnel")
SEUIL_CYCLE = 3
SEUIL_REFLEXION = 3
PERIODE_PAR_DEFAUT: dict[str, Any] = {
    "debut": {"min": "1h", "max": "4h"},
    "stable": {"min": "12h", "max": "24h"},
    "max": "24h",
    "juridique_personnel_par_jour": {"min": 1, "max": 2},
}
CHAMPS_DECISION = (
    "decision",
    "raison",
    "action",
    "heure",
    "options_ecartees",
    "reversibilite",
    "rouvrirait",
    "revue",
)


def fichier(reglages: dict[str, Any] | None, exercice: bool = False) -> Path:
    nom = "periodes-exercice.jsonl" if exercice else "periodes.jsonl"
    return _journal.dossier(reglages) / nom


def lire(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    return _journal.lire(fichier(reglages, exercice))


def _cle(reglages: dict[str, Any] | None, cle: str, defaut: Any) -> Any:
    valeur = config.valeur(reglages or {}, cle, None)
    return defaut if valeur is None else valeur


def _plein(valeur: Any) -> bool:
    if isinstance(valeur, str):
        return bool(valeur.strip())
    return bool(valeur)


def _bornes(tempo: str, reglages: dict[str, Any] | None) -> tuple[timedelta, timedelta]:
    periode = _cle(reglages, "crise.periode", PERIODE_PAR_DEFAUT)
    if tempo == "juridique_personnel":
        par_jour = periode.get("juridique_personnel_par_jour") or {}
        jour = timedelta(hours=24)
        return jour / int(par_jour["max"]), jour / int(par_jour["min"])
    bornes = periode[tempo]
    return _temps.duree(bornes["min"]), _temps.duree(bornes["max"])


def ouvrir(
    *,
    tempo: str,
    duree: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    exercice: bool = False,
) -> dict[str, Any]:
    """Ouvre une période ; refuse sous le rang du cycle, hors tempo ou hors bornes de durée."""
    courant = registre.etat(reglages, exercice)
    raisons: list[str] = []
    mini = registre.seuil(reglages, "cycle_huit_temps", SEUIL_CYCLE)
    if courant["rang"] < mini:
        raisons.append(
            f"cycle en huit temps : mode de rang {courant['rang']}, au moins {mini} exigé"
        )
    longueur = None
    try:
        longueur = _temps.duree(duree)
    except ValueError:
        raisons.append(f"duree : {duree!r} illisible")
    if _journal.personnelle(reglages) and tempo != "juridique_personnel":
        raisons.append(
            f"tempo {tempo!r} : une crise personnelle suit le tempo juridique_personnel"
        )
    if tempo not in TEMPOS:
        raisons.append(f"tempo inconnu : {tempo!r} (tempos : {', '.join(TEMPOS)})")
    elif longueur is not None:
        bas, haut = _bornes(tempo, reglages)
        if not bas <= longueur <= haut:
            raisons.append(f"duree {duree} hors des bornes du tempo {tempo}")
        maxi = _temps.duree(
            _cle(reglages, "crise.periode.max", PERIODE_PAR_DEFAUT["max"])
        )
        if longueur > maxi:
            raisons.append(f"duree {duree} au-delà du maximum d'une période")
    if raisons:
        raise ActeRefuse(raisons)
    ts = _temps.maintenant(horloge)
    ouvertes = [e for e in lire(reglages, exercice) if e.get("acte") == "ouverture"]
    numero = len(ouvertes) + 1
    entree = {
        "numero": numero,
        "acte": "ouverture",
        "ts": _temps.iso(ts),
        "tempo": tempo,
        "duree": duree,
        "fin_prevue": _temps.iso(ts + longueur),
        "exercice": exercice,
    }
    evenement = {
        "ts": entree["ts"], "type": "crise.periode", "statut": "ouverte",
        "etape": numero, "source": _journal.source(exercice),
    }  # fmt: skip
    _journal.ecrire_acte(fichier(reglages, exercice), entree, [evenement], reglages)
    return entree


def verifier_decision(
    decision: dict[str, Any], reglages: dict[str, Any] | None
) -> list[str]:
    """Les manques d'une décision du journal (EX-218) ; vide si elle tient."""
    if not isinstance(decision, dict):
        return ["décision : un dictionnaire est attendu"]
    manques = [
        f"{c} : absent ou vide" for c in CHAMPS_DECISION if not _plein(decision.get(c))
    ]
    if decision.get("enjeu") == "fort":
        ecartees = decision.get("options_ecartees")
        options = 1 + (len(ecartees) if isinstance(ecartees, (list, tuple)) else 0)
        mini = int(_cle(reglages, "crise.options_min", 2))
        if options < mini:
            manques.append(f"options : {options} pour un enjeu fort, au moins {mini}")
        controles = decision.get("controles")
        pleins = (
            [c for c in controles if _plein(c)]
            if isinstance(controles, (list, tuple))
            else []
        )
        attendus = int(_cle(reglages, "crise.jesip.controles", 5))
        if len(pleins) < attendus:
            manques.append(
                f"controles : {len(pleins)} pour un enjeu fort, au moins {attendus}"
            )
    return manques


def _raisons_temps(temps: Any, reglages: dict[str, Any] | None) -> list[str]:
    cycle = [str(t) for t in _cle(reglages, "crise.cycle", TEMPS_PAR_DEFAUT)]
    if not isinstance(temps, dict):
        return ["temps : un dictionnaire des temps est attendu"]
    raisons: list[str] = []
    if list(temps) != cycle:
        raisons.append(f"temps : {list(temps)} au lieu de {cycle}, dans l'ordre")
    attendu = int(_cle(reglages, "crise.cycle_temps", 8))
    if len(temps) != attendu:
        raisons.append(f"temps : {len(temps)} temps au lieu de {attendu}")
    raisons += [f"temps {t} : vide" for t, v in temps.items() if not _plein(v)]
    return raisons


def _raisons_reflexion(reflexion: Any, reglages: dict[str, Any] | None) -> list[str]:
    if not isinstance(reflexion, dict):
        return ["reflexion : la note de la cellule de réflexion est exigée"]
    raisons: list[str] = []
    attendu = int(_cle(reglages, "crise.reflexion.questions", 4))
    questions = reflexion.get("questions")
    if not isinstance(questions, (list, tuple)) or len(questions) != attendu:
        raisons.append(f"reflexion.questions : exactement {attendu} réponses")
    elif not all(_plein(q) for q in questions):
        raisons.append("reflexion.questions : une réponse est vide")
    mini = int(_cle(reglages, "crise.reflexion.explications_alternatives_min", 1))
    alternatives = reflexion.get("alternatives")
    pleines = (
        [a for a in alternatives if _plein(a)] if isinstance(alternatives, list) else []
    )
    if len(pleines) < mini:
        raisons.append(f"reflexion.alternatives : au moins {mini} explication(s)")
    if not _plein(reflexion.get("echec_entier")):
        raisons.append(
            "reflexion.echec_entier : « qu'est-ce qui ferait échouer entièrement ? »"
        )
    return raisons


def clore(
    numero: int,
    *,
    temps: dict[str, str],
    decisions: list[dict[str, Any]],
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    reflexion: dict[str, Any] | None = None,
    exercice: bool = False,
) -> dict[str, Any]:
    """Clôt une période : les huit temps tenus, la note de réflexion, le journal des décisions."""
    existantes = lire(reglages, exercice)
    raisons: list[str] = []
    if not any(
        e.get("acte") == "ouverture" and e.get("numero") == numero for e in existantes
    ):
        raisons.append(f"période {numero} inconnue")
    elif any(
        e.get("acte") == "cloture" and e.get("numero") == numero for e in existantes
    ):
        raisons.append(f"période {numero} déjà close")
    raisons += _raisons_temps(temps, reglages)
    courant = registre.etat(reglages, exercice)
    mini = registre.seuil(reglages, "cellule_reflexion", SEUIL_REFLEXION)
    if reflexion is not None or courant["rang"] >= mini:
        raisons += _raisons_reflexion(reflexion, reglages)
    decisions = list(decisions or [])
    for i, d in enumerate(decisions, 1):
        raisons += [f"décision {i} : {m}" for m in verifier_decision(d, reglages)]
    if raisons:
        raise ActeRefuse(raisons)
    ts = _temps.iso(_temps.maintenant(horloge))
    entree = {
        "numero": numero,
        "acte": "cloture",
        "ts": ts,
        "temps": dict(temps),
        "decisions": decisions,
        "reflexion": reflexion,
        "exercice": exercice,
    }
    src = _journal.source(exercice)
    evenements = [
        {"ts": ts, "type": "crise.decision", "etape": numero, "source": src}
        for _ in decisions
    ]
    if reflexion is not None:
        evenements.append(
            {"ts": ts, "type": "crise.reflexion", "etape": numero, "source": src}
        )
    evenements.append(
        {
            "ts": ts,
            "type": "crise.periode",
            "statut": "close",
            "etape": numero,
            "source": src,
        }
    )
    _journal.ecrire_acte(fichier(reglages, exercice), entree, evenements, reglages)
    return entree

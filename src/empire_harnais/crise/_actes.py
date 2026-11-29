"""Ce que les actes de V2-5 partagent : refus de forme, fichiers, événements du flux.

Chaque acte valide tout, rend toutes ses raisons d'un coup, puis écrit : un acte refusé
n'écrit ni fichier ni flux.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.crise import _journal, _temps, registre
from empire_harnais.crise.modes import ActeRefuse
from empire_harnais.flux.ecrire import IDENTIFIANT


def fichier(reglages: dict[str, Any] | None, base: str, exercice: bool = False) -> Path:
    """`<dossier>/<base>.jsonl`, ou `<base>-exercice.jsonl` pour un exercice."""
    nom = f"{base}-exercice.jsonl" if exercice else f"{base}.jsonl"
    return _journal.dossier(reglages) / nom


def lire(
    reglages: dict[str, Any] | None, base: str, exercice: bool = False
) -> list[dict[str, Any]]:
    return _journal.lire(fichier(reglages, base, exercice))


def cle(reglages: dict[str, Any] | None, nom: str, defaut: Any) -> Any:
    """Une clé de réglage ; absente ou nulle, son défaut."""
    valeur = config.valeur(reglages or {}, nom, None)
    return defaut if valeur is None else valeur


def identifiant(champ: str, valeur: Any) -> list[str]:
    if not isinstance(valeur, str) or not valeur:
        return [f"{champ} : vide"]
    if not IDENTIFIANT.fullmatch(valeur):
        return [f"{champ} : {valeur!r} n'est pas un identifiant court sans espace"]
    return []


def texte_plein(champ: str, valeur: Any) -> list[str]:
    if not isinstance(valeur, str) or not valeur.strip():
        return [f"{champ} : vide"]
    return []


def duree_lisible(champ: str, valeur: Any) -> list[str]:
    try:
        _temps.duree(valeur)
    except ValueError:
        return [f"{champ} : {valeur!r} n'a pas la forme d'une durée"]
    return []


def heure_a_fuseau(champ: str, valeur: Any) -> list[str]:
    if isinstance(valeur, str):
        if _temps.lire_iso(valeur) is None:
            return [f"{champ} : {valeur!r} n'est pas une heure ISO 8601 à fuseau"]
        return []
    if not isinstance(valeur, datetime) or valeur.tzinfo is None:
        return [f"{champ} : une heure à fuseau est exigée"]
    return []


def en_heure(valeur: Any) -> datetime:
    """Une heure déjà validée, en UTC."""
    if isinstance(valeur, str):
        moment = _temps.lire_iso(valeur)
        assert moment is not None
        return moment
    return valeur.astimezone(_temps.UTC)


def hors_crise(reglages: dict[str, Any] | None, exercice: bool) -> list[str]:
    """Une raison quand le mode est de rang 0 : l'acte ne vaut qu'en crise."""
    courant = registre.etat(reglages, exercice)
    if courant["rang"] == 0:
        return [f"hors crise : mode {courant['mode']} (rang 0)"]
    return []


def evenement(
    ts: str,
    type_: str,
    *,
    statut: str,
    profil: str,
    exercice: bool,
    etape: int | None = None,
) -> dict[str, Any]:
    ev: dict[str, Any] = {
        "ts": ts,
        "type": type_,
        "statut": statut,
        "profil": profil,
        "source": _journal.source(exercice),
    }
    if etape is not None:
        ev["etape"] = etape
    return ev


def refuser(raisons: list[str]) -> None:
    if raisons:
        raise ActeRefuse(raisons)


def periode_ouverte(
    reglages: dict[str, Any] | None, numero: Any, exercice: bool
) -> bool:
    from empire_harnais.crise import periodes

    return any(
        e.get("acte") == "ouverture" and e.get("numero") == numero
        for e in periodes.lire(reglages, exercice)
    )

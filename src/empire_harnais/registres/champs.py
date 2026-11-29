"""Les champs d'une fiche de problème : clés permises et petits contrôles de forme."""

from __future__ import annotations

import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

NIVEAU_REGLE = "regle"
CLES_FICHE = {
    "fiche", "redacteur", "id", "titre", "statut", "ouverte_le", "ouverte_par", "incident",
    "ecart", "pourquoi_raisonnable", "attenuation", "causes", "cas_semblables",
    "corrections", "efficacite", "close_le", "close_par", "liens", "notes",
}  # fmt: skip
CLES_ATTENUATION = {"action", "date", "preuve"}
CLES_CAUSE = {"id", "enonce", "preuve"}
CLES_CAS = {"ou", "cherche_le", "trouves"}
CLES_TROUVE = {"cas", "sort"}
CLES_CORRECTION = {"id", "traite", "niveau", "objet", "description", "preuve", "date"}
CLES_EFFICACITE = {"constatee", "constatee_le", "observation", "preuve"}
INDICES = {"correction": "corrections", "cause": "causes", "efficacité": "efficacite"}


def vide(x: Any) -> bool:
    """Absent, texte blanc, liste ou table vide."""
    if x is None:
        return True
    if isinstance(x, str):
        return not x.strip()
    if isinstance(x, (list, dict)):
        return not x
    return False


def quand(x: Any) -> datetime | None:
    """Une date ou une date-heure comparable (heure locale, sans fuseau), sinon None."""
    if isinstance(x, str):
        try:
            x = datetime.fromisoformat(x.strip())
        except ValueError:
            return None
    if isinstance(x, datetime):
        return x.astimezone().replace(tzinfo=None) if x.tzinfo else x
    if isinstance(x, date):
        return datetime(x.year, x.month, x.day)
    return None


def sans_heure(x: Any) -> bool:
    """Vrai pour une date seule (AAAA-MM-JJ), sans heure."""
    if isinstance(x, str):
        return quand(x) is not None and "T" not in x and " " not in x.strip()
    return isinstance(x, date) and not isinstance(x, datetime)


def avant(a: Any, b: Any, delai_h: float = 0) -> bool:
    """`a` tombe-t-il avant `b` plus `delai_h` heures ? Sans délai, à la journée près dès
    que l'une des deux dates n'a pas d'heure. Deux dates lisibles sont attendues."""
    da, db = quand(a), quand(b)
    if not delai_h and (sans_heure(a) or sans_heure(b)):
        return da.date() < db.date()
    return da < db + timedelta(hours=delai_h)


def normal(texte: Any) -> str:
    """Minuscules, sans accents, espaces réduits : pour comparer des textes."""
    brut = unicodedata.normalize("NFKD", str(texte or "")).lower()
    sans = "".join(c for c in brut if not unicodedata.combining(c))
    return " ".join(sans.replace("’", "'").split())


def cles_inconnues(d: dict, permises: set[str], chemin: str) -> list[str]:
    manques = []
    for cle in d:
        if cle not in permises:
            indice = f" (attendu : {INDICES[cle]})" if cle in INDICES else ""
            manques.append(f"{chemin}{cle} : clé inconnue{indice}")
    return manques


def requis(d: dict, cle: str, chemin: str, raison: str) -> list[str]:
    return [f"{chemin}{cle} : {raison}"] if vide(d.get(cle)) else []


def liste_de_tables(fiche: dict, cle: str) -> tuple[list[dict], list[str]]:
    """Les éléments d'une liste de tables ; un refus si ce n'est pas une liste de tables."""
    valeur = fiche.get(cle)
    if valeur is None:
        return [], []
    if not isinstance(valeur, list) or not all(isinstance(x, dict) for x in valeur):
        return [], [f"{cle} : une liste de tables attendue"]
    return valeur, []

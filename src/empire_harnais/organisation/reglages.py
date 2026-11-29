"""Les réglages de l'organisation : les défauts, le refus, la lecture d'une clé par son nom pointé.

Une clé absente prend sa valeur de `DEFAUTS` ; une clé posée et mal formée lève `Refus`, dont le
message nomme la clé pointée entière (V2-7, spec V27, « L'interface »).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from empire_harnais import config
from empire_harnais.decision.durees import duree

DEFAUTS: dict[str, Any] = {
    "envergure_max": 7,
    "marechale_seuil": 2,
    "taille": {"fichier_lignes": 400, "fonction_lignes": 50},
    "ledger_fenetre": "1sem",
}
CLE_ENVERGURE = "organisation.envergure_max"
CLE_SEUIL = "organisation.marechale_seuil"
CLE_FICHIER = "organisation.taille.fichier_lignes"
CLE_FONCTION = "organisation.taille.fonction_lignes"
CLE_FENETRE = "organisation.ledger_fenetre"
CLE_ORCHESTRATEUR = "profils.orchestrateur"
CLE_CONTROLEUR = "profils.controleur"

_ABSENTE = object()


class Refus(ValueError):
    """Un réglage mal formé, un fichier qu'on ne lit pas en place ou introuvable."""


def _defaut(cle: str) -> Any:
    noeud: Any = DEFAUTS
    for partie in cle.split(".")[1:]:
        noeud = noeud[partie]
    return noeud


def entier(reglages: dict[str, Any], cle: str) -> int:
    """Un entier d'au moins 1 ; le défaut si la clé est absente, `Refus` si elle est mal posée."""
    brut = config.valeur(reglages, cle, _ABSENTE)
    if brut is _ABSENTE:
        return int(_defaut(cle))
    if isinstance(brut, bool) or not isinstance(brut, int) or brut < 1:
        raise Refus(f"{cle} : un entier d'au moins 1 attendu ({brut!r})")
    return brut


def fenetre(reglages: dict[str, Any]) -> timedelta:
    """`organisation.ledger_fenetre` en durée ; le défaut si la clé est absente."""
    brut = config.valeur(reglages, CLE_FENETRE, _ABSENTE)
    if brut is _ABSENTE:
        brut = _defaut(CLE_FENETRE)
    try:
        return duree(brut)
    except ValueError as e:
        raise Refus(f"{CLE_FENETRE} : une durée attendue, comme 1sem ({brut!r})") from e


def nom(valeur: Any) -> str | None:
    """Un nom de profil : un texte rogné non vide, sinon `None`."""
    if isinstance(valeur, str) and valeur.strip():
        return valeur.strip()
    return None


def orchestrateur(reglages: dict[str, Any]) -> str:
    """`profils.orchestrateur`, sinon la valeur du socle."""
    posé = nom(config.valeur(reglages, CLE_ORCHESTRATEUR, None))
    return posé or str(config.du_socle(CLE_ORCHESTRATEUR))


def table(valeur: Any) -> dict[str, Any]:
    return valeur if isinstance(valeur, dict) else {}

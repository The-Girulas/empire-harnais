"""Les clés de réglage du long cours et du suivi (V2-6), lues chacune par son nom pointé entier.

Les défauts vivent ici, dans le code, tant que le schéma et `defauts.yaml` ne les portent pas :
l'intégration les y met. Une valeur hors de sa forme lève `config.ReglagesInvalides`, dont le
motif nomme la clé. Chaque clé se lit et se contrôle à chaque appel, même sans carte à juger.
"""

from __future__ import annotations

from typing import Any

from empire_harnais import config

from .reglages import refuser

CLE_COMPACTIONS = "long_cours.contexte.compactions_avant_releve"
CLE_TOKENS = "long_cours.contexte.alerte_tokens"
CLE_COMPRESSION = "hermes.compression.enabled"
CLE_TAIL = "hermes.compression.tail_mode"
CLE_SEUIL = "hermes.compression.threshold"
CLE_BOUCLE = "hermes.constats.boucle_blocage"
CLE_CARTES_DATEES = "suivi.cartes_datees"
CLE_COORDINATION = "suivi.coordination_min"

COMPACTIONS_DEFAUT = 2
TOKENS_DEFAUT = 200000
BOUCLE_DEFAUT = 2
COORDINATION_DEFAUT = 5
TAILS = ("lean", "legacy")


def _entier(cle: str, valeur: Any) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        refuser(cle, valeur, "un entier, au moins 1")
    return valeur


def compactions_avant_releve(reglages: dict[str, Any]) -> int:
    brut = config.valeur(reglages, CLE_COMPACTIONS, COMPACTIONS_DEFAUT)
    return _entier(CLE_COMPACTIONS, brut)


def alerte_tokens(reglages: dict[str, Any]) -> int | None:
    brut = config.valeur(reglages, CLE_TOKENS, TOKENS_DEFAUT)
    return None if brut is None else _entier(CLE_TOKENS, brut)


def boucle_blocage(reglages: dict[str, Any]) -> int:
    return _entier(CLE_BOUCLE, config.valeur(reglages, CLE_BOUCLE, BOUCLE_DEFAUT))


def coordination_min(reglages: dict[str, Any]) -> int:
    brut = config.valeur(reglages, CLE_COORDINATION, COORDINATION_DEFAUT)
    return _entier(CLE_COORDINATION, brut)


def compression(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les feuilles de compaction de Hermes que la relève pose : enabled, tail_mode, et
    threshold quand il n'est pas nul."""
    actif = config.valeur(reglages, CLE_COMPRESSION, True)
    if not isinstance(actif, bool):
        refuser(CLE_COMPRESSION, actif, "true ou false")
    tail = config.valeur(reglages, CLE_TAIL, "lean")
    if not isinstance(tail, str) or tail not in TAILS:
        refuser(CLE_TAIL, tail, "lean ou legacy")
    seuil = config.valeur(reglages, CLE_SEUIL, None)
    rendu: dict[str, Any] = {
        "compression.enabled": actif,
        "compression.tail_mode": tail,
    }
    if seuil is not None:
        if isinstance(seuil, bool) or not isinstance(seuil, (int, float)):
            refuser(CLE_SEUIL, seuil, "null ou un nombre de ]0, 1]")
        if not 0 < seuil <= 1:
            refuser(CLE_SEUIL, seuil, "null ou un nombre de ]0, 1]")
        rendu["compression.threshold"] = seuil
    return rendu

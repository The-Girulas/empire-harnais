"""Le canal silencieux de la crise, vu des briefings et de la Vigie (V25-8 ; arbitrage 12).

- `briefing_cede(reglages)` : vrai dès le rang `crise.seuils_outils.cycle_huit_temps` ; le
  briefing cède alors au point de situation (`crise.silence.briefing_cede`) ;
- `route(alerte, reglages)` : la route de `crise.silence.router` pour une alerte de la boîte,
  `ordinaire` hors du silence. Une alerte de la crise est celle dont la `sorte` ou la `source`
  commence par `crise` ; la boîte ne porte pas d'identifiant de préviens, donc seul le niveau
  (`crise.silence.passe`) fait passer une alerte qui n'est pas de la crise.

Le registre des modes illisible ne retient rien : le briefing part, l'alerte suit sa route
ordinaire, et le journal de ce module le dit (une alerte perdue en crise coûte plus qu'un
briefing de trop).
"""

from __future__ import annotations

import logging
from typing import Any

from empire_harnais.crise import silence as crise_silence

logger = logging.getLogger(__name__)

ORDINAIRE = "ordinaire"
IMMEDIAT = "immediat"
PREFIXE_CRISE = "crise"


def briefing_cede(reglages: dict[str, Any]) -> bool:
    try:
        return crise_silence.briefing_cede(reglages)
    except Exception as e:  # noqa: BLE001 : un registre illisible ne retient pas le briefing
        logger.warning("silence : registre de crise illisible, briefing livré (%s)", e)
        return False


def actif(reglages: dict[str, Any]) -> bool:
    try:
        return crise_silence.actif(reglages)
    except Exception as e:  # noqa: BLE001 : un registre illisible ne retient pas d'alerte
        logger.warning("silence : registre de crise illisible, alertes livrées (%s)", e)
        return False


def de_la_crise(alerte: dict[str, Any]) -> bool:
    return any(
        str(alerte.get(champ) or "").startswith(PREFIXE_CRISE)
        for champ in ("sorte", "source")
    )


def route(alerte: dict[str, Any], reglages: dict[str, Any]) -> str:
    """`ordinaire`, `immediat`, `point_situation` ou `coupe` (`crise.silence.router`)."""
    try:
        return crise_silence.router(
            {
                "niveau": alerte.get("niveau"),
                "crise": de_la_crise(alerte),
                "previens": None,
            },
            reglages,
        )
    except Exception as e:  # noqa: BLE001 : une route illisible livre l'alerte
        logger.warning("silence : route illisible, alerte livrée (%s)", e)
        return ORDINAIRE

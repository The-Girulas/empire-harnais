"""Le protocole de décision : classer, la porte P3, la fiche avant le résultat, les signaux, la
décision de continuer, la revue (A5 ; docs/decision.md).

Les réglages arrivent en dictionnaire, à la forme fusionnée d'empire.yaml ; l'heure vient d'une
horloge injectée. Le module n'appelle ni Hermes ni modèle, et n'écrit rien : une carte se pose
par la fonction que reçoit `suivre_signaux`.
"""

from __future__ import annotations

from .p3 import (
    CHAMPS_FICHE,
    CONTROLES_P3,
    arret_generation,
    classer,
    empreinte,
    juger_objectifs,
    juger_p3,
    juger_palier,
)
from .suivi import (
    juger_continuation,
    juger_revue,
    noter_previsions,
    suivre_signaux,
    tirer_revues,
)

__all__ = [
    "CHAMPS_FICHE",
    "CONTROLES_P3",
    "arret_generation",
    "classer",
    "empreinte",
    "juger_continuation",
    "juger_objectifs",
    "juger_p3",
    "juger_palier",
    "juger_revue",
    "noter_previsions",
    "suivre_signaux",
    "tirer_revues",
]

"""M3-5 · Le corps du plaidoyer de R70 (`plaidoyer-corps`).

La demande vient de `personnel.jugements.demande_plaidoyer` : la situation, les options, le
penchant du Monarque et ses raisons, rien d'autre. Le corps porte exactement `consigne`, un texte
fixe du module, et `champs`, les quatre champs de la demande. Aucun champ d'Amadeus (`avis`,
`analyse`) n'y entre. Sans penchant écrit, ou sous un signe de l'écran : aucune demande.
"""

from __future__ import annotations

from typing import Any

from empire_harnais.controle._commun import motifs, premier_secret
from empire_harnais.decision.p3 import table, texte
from empire_harnais.personnel.jugements import demande_plaidoyer
from empire_harnais.personnel.pieces import signes_releves

from .commun import Refus

CONSIGNE = (
    "Plaide contre le penchant du Monarque. À partir de la situation, des options et des "
    "raisons de son penchant, et de rien d'autre, construis le meilleur argument pour une "
    "autre option que celle de son penchant. N'invente aucun fait ; dis ce qui manque pour "
    "trancher. Rends le plaidoyer par kanban_complete."
)


def former_corps(fiche: dict[str, Any], reglages: dict[str, Any]) -> tuple[dict, str]:
    """Le corps du plaidoyer, et l'assigné de la carte (`profils.controleur`)."""
    demande = demande_plaidoyer(fiche, reglages)
    if demande is None:
        raisons = []
        if not texte(table(fiche.get("penchant")).get("option")):
            raisons.append("penchant non écrit")
        if signes_releves(fiche):
            raisons.append("un signe de l'écran est relevé, la sécurité d'abord")
        raise Refus(
            f"aucune demande de plaidoyer : {', '.join(raisons)} ; rien d'écrit"
        )
    champ = premier_secret(demande["champs"], motifs(reglages))
    if champ:
        raise Refus(
            f"{champ} : une valeur à forme de secret (secrets.motifs) ; rien d'écrit"
        )
    return {"consigne": CONSIGNE, "champs": demande["champs"]}, demande["assignee"]

"""Le module personnel : l'écran de sécurité, la règle de chaleur, la validation d'une décision
personnelle, le plaidoyer contraire et le registre restreint (A5 ; docs/personnel.md).

Les réglages arrivent en dictionnaire, à la forme fusionnée d'empire.yaml ; l'heure vient d'une
horloge injectée. Le module n'appelle ni Hermes ni modèle. Il n'écrit que sous le dossier de
`chemins.personnel`, une ligne par verdict, sans texte libre de la fiche.
"""

from __future__ import annotations

from .jugements import (
    INACTIF,
    ORIENTATION,
    clore,
    controler_anti_complaisance,
    demande_plaidoyer,
    juger_chaleur,
    juger_fiche,
    juger_rumination,
)
from .pieces import PIECES, SIGNES

__all__ = [
    "INACTIF",
    "ORIENTATION",
    "PIECES",
    "SIGNES",
    "clore",
    "controler_anti_complaisance",
    "demande_plaidoyer",
    "juger_chaleur",
    "juger_fiche",
    "juger_rumination",
]

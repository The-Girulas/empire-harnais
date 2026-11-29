"""Les routines d'Amadeus sur default (J2, A2) : le suivi, la Vigie, les briefings, les relais.

Quatre routines neuves sans agent (`amadeus-suivi`, `amadeus-vigie`, `amadeus-briefing-<moment>`)
et deux relais pour les routines qui livraient en `all`. Les scripts sont sous
`profils/default/scripts/amadeus/`, les décisions de relève sous
`profils/default/routines/amadeus/`. Voir `docs/routines.md`.

Les fonctions publiques :
- `rendre(reglages)` : {fichier YAML : octets}, une décision de relève par fichier ;
- `doublons(decisions, existantes)` : ce qui ferait tourner une routine deux fois ;
- `dossier_etat(reglages, foyer)` : le dossier d'état d'un profil, hors du vault et des dépôts ;
- `deposer(etat, alerte)` et `boite(etat)` : la boîte de la Vigie ;
- `suivre(reglages, etat, maintenant=None)` : un passage du suivi ;
- `vigie(reglages, etat)` : un passage de la Vigie, le texte à livrer ;
- `briefing(reglages, etat, moment)` : le texte d'un briefing ;
- `relayer(reglages, etat, origine, *, delai)` : un passage d'un relais, son code ;
- fin, paquet P2 : `compter_recette(chemin, prefixes)`, `noter(reglages, sorte, statut, ...)` et
  `prevoir(reglages, etat, maintenant=None)`, de `routines/effet.py`.
"""

from __future__ import annotations

from .briefings import briefing
from .effet import compter_recette, noter, prevoir
from .etat import boite, deposer, dossier_etat
from .pieces import doublons, rendre
from .relais import relayer
from .suivi import suivre
from .veille import vigie

__all__ = [
    "boite",
    "briefing",
    "compter_recette",
    "deposer",
    "dossier_etat",
    "doublons",
    "noter",
    "prevoir",
    "relayer",
    "rendre",
    "suivre",
    "vigie",
]

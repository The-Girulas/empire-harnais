"""La voie légère des citations (J3, C5 ; R48 ; docs/citations.md).

Un registre Markdown du vault où chaque fait porte la citation exacte de sa source. L'outil
relit chaque citation mot pour mot dans sa source, selon la règle de la skill native
`grounded-citations` de Hermes, et refuse un fait sans source. Lecture seule : rien n'est
écrit, rien n'est lancé, aucune connexion n'est ouverte.

API (C5-6) : `cle`, `citation_dans`, `MOTS_MIN`, `RAISONS`, `verifier`. En plus :
`zones_interdites(reglages)`, les trois zones des réglages à passer en `interdits`. Sans
`interdits`, `verifier` prend les zones des réglages de `config.charger`.
"""

from .regle import MOTS_MIN, citation_dans, cle
from .sources import CLES_ZONES, zones_interdites
from .verification import RAISONS, ErreurUsage, verifier

__all__ = [
    "CLES_ZONES",
    "MOTS_MIN",
    "RAISONS",
    "ErreurUsage",
    "citation_dans",
    "cle",
    "verifier",
    "zones_interdites",
]

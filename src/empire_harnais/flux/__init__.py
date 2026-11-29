"""Le flux d'événements de l'Empire (paquet A3).

`empire_harnais.flux.ecrire(evenement)` est la seule porte d'écriture (docs/INTERFACES.md, § 6).
"""

from empire_harnais.flux.ecrire import CHAMPS, EvenementRefuse, ecrire, valider

__all__ = ["CHAMPS", "EvenementRefuse", "ecrire", "valider"]

"""Le carnet de marche (L1 : R05, R33 ; EX-231, EX-234, EX-235, EX-250).

Un carnet par carte : un fichier JSON autonome qui porte l'objectif, les critères de fin, le
statut réécrit, la prise de poste, les journaux en ajout seul et les faits. Un exécutant neuf
reprend la carte depuis ce seul fichier : la tête de la fiche (`tete`, `rendre`) dit tout ce
qu'il faut avant d'agir. Un fait vérifié s'écrit tel quel ; un fait rapporté reste marqué
comme hypothèse jusqu'à sa preuve.
"""

from .ancre import CarnetRefuse, VersionPerimee, chemin_carnet, ecrire, lire
from .forme import VERSION, controler
from .gabarit import gabarit
from .rendu import rendre, tete

__all__ = [
    "VERSION",
    "CarnetRefuse",
    "VersionPerimee",
    "chemin_carnet",
    "controler",
    "ecrire",
    "gabarit",
    "lire",
    "rendre",
    "tete",
]

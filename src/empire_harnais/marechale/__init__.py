"""La Maréchale (A1) : la SOUL de default rendue d'un gabarit, sa vérification, l'index de ses
skills, et le taux d'approbation des retours par type (docs/marechale.md)."""

from empire_harnais.marechale.approbation import taux_approbation
from empire_harnais.marechale.commande import main
from empire_harnais.marechale.soul import MOTS_PAR_PAGE

__all__ = ["MOTS_PAR_PAGE", "main", "taux_approbation"]

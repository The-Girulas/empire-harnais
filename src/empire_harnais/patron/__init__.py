"""Le patron : contrats d'étape, portes, contrôles de forme et skill généré.

`verifier_sortie(etape, sortie)` rend la liste des manques d'une sortie d'étape (vide si
acceptée) ; le plugin `empire` de la vague 2 l'appellera depuis un `pre_tool_call`.
"""

from .controle_etape import verifier_sortie

__all__ = ["verifier_sortie"]

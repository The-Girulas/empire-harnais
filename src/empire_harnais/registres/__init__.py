"""Les registres : l'écriture ancrée, le rédacteur unique, le contrôle des fiches de problème.

API (docs/INTERFACES.md, § 5) : `lire(chemin) -> (contenu, empreinte)` et
`ecrire(chemin, contenu, empreinte_lue, auteur)`, qui refuse une version périmée ou un auteur
autre que le rédacteur déclaré.
"""

from .ancre import (
    AuteurRefuse,
    EcritureRefusee,
    Ecrit,
    EnteteInvalide,
    FicheRefusee,
    VerrouOccupe,
    VersionPerimee,
    ecrire,
    empreinte,
    lire,
)

__all__ = [
    "AuteurRefuse",
    "EcritureRefusee",
    "Ecrit",
    "EnteteInvalide",
    "FicheRefusee",
    "VerrouOccupe",
    "VersionPerimee",
    "ecrire",
    "empreinte",
    "lire",
]

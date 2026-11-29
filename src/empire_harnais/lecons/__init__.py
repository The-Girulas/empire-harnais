"""Le registre des leçons (A8) : son format, le refus d'une leçon sans verdict ou sans preuve,
le plafond par mission. docs/lecons.md dit le format, les deux clés et les trois voies.

API : `verifier_texte(texte, reglages)` rend la liste des manques (vide : accepté) ;
`controle_ecriture(ancien, nouveau, entete, reglages)` sert l'écriture ancrée des registres.
"""

from .regles import (
    CLE_LISTES,
    CLE_MAX_PAR_MISSION,
    CLE_MOTIFS_DOSSIER,
    CLE_REMPLACEMENT_SEUL,
    CLE_VERDICTS,
    PAS_DE_LECON,
    REGISTRES,
    ReglageRefuse,
    Reglages,
    controle_ecriture,
    deux_listes,
    est_registre_des_lecons,
    lire_reglages,
    verifier_texte,
)

__all__ = [
    "CLE_LISTES",
    "CLE_MAX_PAR_MISSION",
    "CLE_MOTIFS_DOSSIER",
    "CLE_REMPLACEMENT_SEUL",
    "CLE_VERDICTS",
    "PAS_DE_LECON",
    "REGISTRES",
    "ReglageRefuse",
    "Reglages",
    "controle_ecriture",
    "deux_listes",
    "est_registre_des_lecons",
    "lire_reglages",
    "verifier_texte",
]

"""La Poste rebranchée (C13, R19, PI-5) : sa relève et son compte rendu, routines de Hermes.

Deux scripts minces sous `profils/poste/scripts/poste/`, posés par le manifeste de la Poste
(`fichiers: [scripts/poste/]`), lancés par Hermes sous `<foyer>/scripts/poste/` :
- `releve.py`, script de pré-vérification de la routine `poste-releve` : il lit chaque boîte de
  `generaux.poste.boites`, en lecture seule ; il route seul en carte les mails des expéditeurs
  surveillés, pièces jointes ; il ne réveille la Poste que s'il reste du neuf pour elle ;
- `compte-rendu.py`, routine sans agent `poste-compte-rendu-<HHMM>` : il route ce que la relève
  n'a pas vu, puis rend ce qui s'est passé, livré en `local`, lu par les briefings.
Aucun n'écrit à un bot : leur seul appel à `hermes` est une commande de carte (R19). Chacun lit
ses seules clés dans le `.env` du profil (P6). L'état vit sous `$HERMES_HOME/courrier/`.

Ce module est le seul lecteur des clés `generaux.poste.*` et le seul code qui parle IMAP. Voir
docs/poste.md.

Les fonctions publiques :
- `rendre(reglages, profil="poste")` : {fichier YAML : octets}, une décision de relève par
  routine, pour `profils/poste/routines/poste/` ;
- `principal(fichier, routine)` : l'entrée des deux scripts, leur code de sortie.
"""

from __future__ import annotations

from .rendu import rendre

__all__ = ["principal", "rendre"]


def principal(fichier: str, routine: str) -> int:
    """L'entrée des scripts (`lancement.principal`), importée à l'appel."""
    from .lancement import principal as entree

    return entree(fichier, routine)

"""Les portes de l'Empire, tenues par le crochet `pre_tool_call` du plugin `empire` (B1).

`Portes(adaptateur, source_reglages).pre_tool_call(**charge)` rend `None` (l'appel passe) ou
`{"action": "block", "message": ...}`. Quatre portes :
- la clôture (R02) : `kanban_complete`, `kanban_request_review` d'une carte du patron exigent
  l'artefact de l'étape (API du patron) et un tour réel juste (EX-058) ;
- le garde (Q48) : toute assignation passe par `verifier_carte(board, assigne)` (A4) ;
- le Tableau : dans une séance de worker, aucune commande n'écrit le Tableau ;
- le rédacteur : `write_file` et `patch` d'un registre par son seul rédacteur (A10).
Chaque refus va au flux (A3) et s'inscrit sur la carte par un commentaire natif.
"""

from .crochet import Portes, SourceReglages

__all__ = ["Portes", "SourceReglages"]

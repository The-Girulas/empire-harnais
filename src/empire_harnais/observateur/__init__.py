"""L'observateur de fin de carte (paquet B4, R60).

- `crochets.kanban_task_completed(**charge)` : le crochet que le plugin `empire` enregistre
  (docs/INTERFACES.md, § 8) ; revérifie la carte close par l'API du patron.
- `lecteur.relire(reglages)` : le rattrapage par task_events (`empire observateur relire`),
  pour les clôtures faites hors du plugin et pour le disjoncteur de « stale ».
- `traitement.traiter_cloture`, `traitement.traiter_stale` : ce qui est fait, une seule fois.
"""

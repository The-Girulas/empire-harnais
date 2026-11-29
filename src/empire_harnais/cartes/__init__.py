"""`empire cartes` (J2, B1, M3 et M9) : le lecteur des cartes closes et le formeur des corps.

Sept actions, sans rien lancer : `verdicts-banc`, `aveugle-corps`, `aveugle-departage`,
`plaidoyer-corps`, `continuation`, `historique-revues`, et `p3`, la porte P3 d'une fiche de
décision (docs/cartes.md). Une base kanban se
lit sur une copie, hors de `chemins.hermes`, ouverte en lecture seule ; un fichier `show` est
la sortie de `hermes kanban show <id> --json`, tirée par le bloc. Ni sous-processus, ni réseau,
ni import de `hermes_cli`, ni appel de modèle.
"""

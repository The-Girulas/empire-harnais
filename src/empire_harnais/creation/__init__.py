"""La création d'un profil neuf sans jeton (paquet C8, EX-179).

`empire creation creer <fiche>` lit une fiche YAML de forme fermée (une recrue ou un clone
d'essai), rend les gestes de la création à blanc, et ne les joue qu'avec `--executer`. Le clone
natif de Hermes est écarté : il copie le `.env` de sa source (hermes_cli/profiles.py:38). Le
module crée un profil vide, puis copie lui-même une liste fermée. Codes : 0 accepté, 1 refusé,
2 fiche hors de sa forme, 3 échec pendant l'exécution.

- `fiche.py` : la lecture et la forme (code 2), les valeurs à forme de secret ;
- `plan.py` : les refus (code 1), les gestes, le jugement du garde ;
- `execution.py` : les gestes joués et les vérifications d'après (code 3) ;
- `cli.py` : la commande.
"""

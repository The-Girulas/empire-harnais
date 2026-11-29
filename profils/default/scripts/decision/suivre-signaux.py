"""La routine du signal des fiches de décision (R69, M2-2), sur default.

Lancé sans argument par Hermes (`[interpréteur, script]`) : sous `<dossier d'état>/decision/`,
il lit les fiches (`fiches/*.yaml`), les observations (`observations.jsonl`) et les clés déjà
posées (`posees.json`), puis crée une carte par signal franchi, une seule fois par clé.
`--dossier` écrit le chemin de `<dossier d'état>/decision` et ne crée rien. La logique est dans
`empire_harnais.lanceurs.signaux` ; la doc dans `docs/lanceurs.md` du harnais.

Le nom n'est jamais `signal.py` : le dossier du script vient en tête des chemins d'import, et
un `signal.py` y masquerait le module `signal` que `subprocess` importe.
"""

import sys

INTERPRETEUR = (
    "suivre-signaux : empire_harnais ne s'importe pas ({}). Hermes lance ce script par le "
    "champ interpreter de la routine, sinon par son propre Python : il doit nommer le Python "
    "d'un harnais installé (hermes cron edit <id> --interpreter <python>, ou "
    "empire releve preparer --interpreteur-routines <python>)."
)

if __name__ == "__main__":
    try:
        from empire_harnais.lanceurs import signaux
    except ImportError as erreur:
        print(INTERPRETEUR.format(erreur), file=sys.stderr)
        sys.exit(2)
    sys.exit(signaux.principal(__file__))

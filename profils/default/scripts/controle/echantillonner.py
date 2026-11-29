"""La routine d'échantillonnage du Contrôleur (A3-4, M2-1), sur default.

Sans argument, comme Hermes lance un script de routine (`[interpréteur, script]`), il joue la
routine : le foyer tiré de son chemin, les réglages de `config.charger()`, le board
`boards.campagne`, le curseur, l'historique et les consignes sous le dossier d'état du foyer ;
il agit, comme avec `--executer`. La logique est dans `empire_harnais.lanceurs.echantillonnage` ;
la doc dans `docs/lanceurs.md` du harnais.

Avec des arguments, l'interface d'A3 : tire l'échantillon des cartes finies d'un board et crée
leurs cartes de revue, assignées au Contrôleur. À blanc par défaut ; `--executer` pour agir. La
logique est dans `empire_harnais.controle.routine` ; la doc dans `docs/controle.md` du harnais.

    python echantillonner.py --config <empire.yaml> --db <kanban.db> --board <slug>
        --curseur <fichier> --historique <fichier> --consignes <dossier>
        [--graine <n>] [--executer] [--verdict <fichier>]
"""

import sys

INTERPRETEUR = (
    "echantillonner : empire_harnais ne s'importe pas ({}). Hermes lance ce script par le "
    "champ interpreter de la routine, sinon par son propre Python : il doit nommer le Python "
    "d'un harnais installé (hermes cron edit <id> --interpreter <python>, ou "
    "empire releve preparer --interpreteur-routines <python>)."
)

if __name__ == "__main__":
    try:
        from empire_harnais.controle import routine
        from empire_harnais.lanceurs import echantillonnage
    except ImportError as erreur:
        print(INTERPRETEUR.format(erreur), file=sys.stderr)
        sys.exit(2)
    if sys.argv[1:]:
        sys.exit(routine.principal())
    sys.exit(echantillonnage.principal(__file__))

"""La routine du coût du Contrôleur par jour (AP35), sans agent, livrée en `local`.

Lancé sans argument par Hermes (`[interpréteur, script]`, docs/lanceurs.md du harnais) : il joue
`empire pulse couts --depuis D --jusqu-a F --flux --cartes --envoyer`, F l'heure du passage et D
un jour avant, chacune avec son fuseau. Aucun plafond n'est posé ici : la décision « Plafond »
n'en veut aucun pendant l'observation (`pulse.cout.plafonds` de `empire.yaml` reste vide). La
commande est appelée par `empire_harnais.cli.main` dans ce processus : le `PATH` d'une routine ne
garantit pas la commande `empire`.
"""

import sys
from datetime import datetime, timedelta

INTERPRETEUR = (
    "pulse-couts : empire_harnais ne s'importe pas ({}). Hermes lance ce script par le champ "
    "interpreter de la routine, sinon par son propre Python : il doit nommer le Python d'un "
    "harnais installé (hermes cron edit <id> --interpreter <python>, ou "
    "empire releve preparer --interpreteur-routines <python>)."
)
JOURS = 1


def principal() -> int:
    try:
        from empire_harnais import cli
    except ImportError as erreur:
        print(INTERPRETEUR.format(erreur), file=sys.stderr)
        return 2
    fin = datetime.now().astimezone()
    debut = fin - timedelta(days=JOURS)
    argv = [
        "pulse",
        "couts",
        "--depuis",
        debut.isoformat(),
        "--jusqu-a",
        fin.isoformat(),
        "--flux",
        "--cartes",
        "--envoyer",
    ]
    return int(cli.main(argv) or 0)


if __name__ == "__main__":
    sys.exit(principal())

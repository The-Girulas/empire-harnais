"""La routine de l'usage hebdomadaire de l'évaluateur (AP35), sans agent, livrée en `local`.

Lancé sans argument par Hermes (`[interpréteur, script]`, docs/lanceurs.md du harnais) : il joue
`empire evaluateur usage --debut D --fin F --ecrire`, F l'heure du passage et D sept jours avant,
chacune avec son fuseau. La commande est appelée par `empire_harnais.cli.main` dans ce processus :
le `PATH` d'une routine ne garantit pas la commande `empire`. Les réglages viennent de
`empire.yaml`, jamais de ce fichier.
"""

import sys
from datetime import datetime, timedelta

INTERPRETEUR = (
    "evaluateur-usage : empire_harnais ne s'importe pas ({}). Hermes lance ce script par le "
    "champ interpreter de la routine, sinon par son propre Python : il doit nommer le Python "
    "d'un harnais installé (hermes cron edit <id> --interpreter <python>, ou "
    "empire releve preparer --interpreteur-routines <python>)."
)
JOURS = 7


def principal() -> int:
    try:
        from empire_harnais import cli
    except ImportError as erreur:
        print(INTERPRETEUR.format(erreur), file=sys.stderr)
        return 2
    fin = datetime.now().astimezone()
    debut = fin - timedelta(days=JOURS)
    argv = [
        "evaluateur",
        "usage",
        "--debut",
        debut.isoformat(),
        "--fin",
        fin.isoformat(),
        "--ecrire",
    ]
    return int(cli.main(argv) or 0)


if __name__ == "__main__":
    sys.exit(principal())

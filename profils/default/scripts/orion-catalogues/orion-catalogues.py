"""La routine des catalogues d'orion (AP35), sans agent, livrée en `local`.

Lancé sans argument par Hermes (`[interpréteur, script]`, docs/lanceurs.md du harnais) : il
recense Pulse puis l'Armurerie, chaque catalogue dans le dossier que lit orion
(`orion.catalogues.<nom>`, sinon `<chemins.empire>/orion/<nom>/`). Le travail est celui des
commandes `empire pulse recenser --sortie` et `empire armurerie recenser --sortie`, appelées par
`empire_harnais.cli.main` dans ce processus : le `PATH` d'une routine ne garantit pas la commande
`empire`. Aucune valeur de l'instance ici : tout vient de `empire.yaml`.
"""

import os
import sys

INTERPRETEUR = (
    "orion-catalogues : empire_harnais ne s'importe pas ({}). Hermes lance ce script par le "
    "champ interpreter de la routine, sinon par son propre Python : il doit nommer le Python "
    "d'un harnais installé (hermes cron edit <id> --interpreter <python>, ou "
    "empire releve preparer --interpreteur-routines <python>)."
)
NOMS = ("pulse", "armurerie")


def principal() -> int:
    try:
        from empire_harnais import cli, config
        from empire_harnais.orion.commun import chemin_catalogue
    except ImportError as erreur:
        print(INTERPRETEUR.format(erreur), file=sys.stderr)
        return 2
    reglages = config.charger()
    code = 0
    for nom in NOMS:
        dossier = chemin_catalogue(reglages, nom).parent
        appel = cli.main([nom, "recenser", "--sortie", os.fspath(dossier)])
        code = code or int(appel or 0)
    return code


if __name__ == "__main__":
    sys.exit(principal())

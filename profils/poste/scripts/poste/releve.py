"""poste-releve : le script de pré-vérification de la routine « relève » de la Poste.

Lancé par Hermes avant chaque réveil, par son propre interpréteur, depuis
`<foyer>/scripts/poste/` (cron.md:932). Il lit les boîtes de la Poste en lecture seule, route
seul en carte les mails des expéditeurs surveillés, et ne réveille la Poste que s'il reste du
neuf pour elle : sinon sa dernière ligne est `{"wakeAgent": false}` (cron.md:1250-1272). Le
harnais fait le travail : `empire_harnais.poste.lancement` (docs/poste.md du harnais).
"""

import os
import sys


def _harnais() -> None:
    """Rend le harnais importable comme le plugin `empire` (plugins/empire/__init__.py) :
    installé, sinon `EMPIRE_HARNAIS_SRC`, sinon le dépôt."""
    try:
        import empire_harnais  # noqa: F401
    except ImportError:
        src = os.environ.get("EMPIRE_HARNAIS_SRC") or "~/src/empire-harnais/src"
        chemin = os.path.expanduser(src)
        if chemin not in sys.path:
            sys.path.append(chemin)


_harnais()
from empire_harnais.poste.lancement import principal  # noqa: E402

sys.exit(principal(__file__, "releve"))

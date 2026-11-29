"""Le relais de f723721da313 : lance cost-watchdog.py, inchangé ; sa parole devient une alerte N2.

Lancé par Hermes sans agent (`no_agent: true`), par son propre interpréteur, depuis
`<foyer>/scripts/amadeus/` (cron.md:932). Le harnais fait le travail :
`empire_harnais.routines.lancement` (docs/routines.md du harnais).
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
from empire_harnais.routines.lancement import principal  # noqa: E402

sys.exit(principal(__file__, "relais", "cost-watchdog.py"))

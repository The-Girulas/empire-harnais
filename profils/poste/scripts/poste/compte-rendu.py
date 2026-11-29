"""poste-compte-rendu : le compte rendu de la Poste, routine sans agent livrée en `local`.

Lancé par Hermes sans agent (`no_agent: true`), par son propre interpréteur, depuis
`<foyer>/scripts/poste/` (cron.md:912-932). Il route les mails surveillés que la relève n'a pas
vus, puis écrit ce qui s'est passé depuis le compte rendu précédent ; rien de neuf, une sortie
vide, un passage muet. Les briefings de la Maréchale le lisent. Le harnais fait le travail :
`empire_harnais.poste.lancement` (docs/poste.md du harnais).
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

sys.exit(principal(__file__, "compte_rendu"))

"""Plugin d'essai (B5) : le crochet de l'irréversible, enregistré par `register(ctx)`
(website/docs/user-guide/features/plugins.md:19-91), réglé par `ctx.get_config`
(hermes_cli/plugins.py:265-275) : `harnais_src` (dossier src du harnais), `empire_config`.
Sans réglage (le docteur de Hermes passe un contexte vide, hermes_cli/plugin_validate.py:251-254),
le harnais se cherche comme dans empire-observateur : EMPIRE_HARNAIS_SRC, puis le dépôt."""

from __future__ import annotations

import os
import sys

SRC_DEFAUT = "~/src/empire-harnais/src"


def register(ctx) -> None:
    src = ctx.get_config("harnais_src", None) or os.environ.get("EMPIRE_HARNAIS_SRC") or SRC_DEFAUT
    src = os.path.expanduser(str(src))
    if src not in sys.path:
        sys.path.append(src)
    from empire_harnais.irreversible import crochets

    crochets.configurer(ctx.get_config("empire_config", None))
    ctx.register_hook("pre_tool_call", crochets.pre_tool_call)

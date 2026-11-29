"""Plugin d'essai : branche la fonction de B4 comme le fera le plugin `empire` (I2).

Format des plugins généraux de Hermes v0.22.5 : `plugin.yaml` et `register(ctx)`
(website/docs/user-guide/features/plugins.md:19-91). Le harnais vient de `EMPIRE_HARNAIS_SRC`.
Comme le plugin `empire`, il règle l'observateur pour son foyer avant d'enregistrer le crochet
(V1 : dans Hermes, un foyer jamais réglé est en panne, il ne lit pas la résolution du harnais) ;
le fichier est celui de `EMPIRE_CONFIG`.
"""

from __future__ import annotations

import os
import sys


def register(ctx) -> None:
    src = os.environ["EMPIRE_HARNAIS_SRC"]
    if src not in sys.path:
        sys.path.insert(0, src)
    from empire_harnais.observateur import crochets

    crochets.configurer(os.environ.get("EMPIRE_CONFIG"))
    ctx.register_hook("kanban_task_completed", crochets.kanban_task_completed)

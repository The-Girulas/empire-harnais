"""Le crochet de la porte du go (intégration de la fin) : `pre_tool_call` de `kanban_block`.

Enregistré par le plugin `empire` (`plugins/empire/__init__.py`, docs/INTERFACES.md, § 8), après
le crochet de l'irréversible. Pour le seul outil `kanban_block`, il résout la base du worker et
sa carte comme l'irréversible (`irreversible.carte.base_du_worker` ; la carte :
`arguments["task_id"]`, sinon `HERMES_KANBAN_TASK`), appelle `juger_blocage` et rend
`{"action": "block", "message": ...}` sur un refus. Tout autre outil passe sans rien lire.

Les réglages se relisent quand `empire.yaml` change (`portes.crochet.SourceReglages`). Le crochet
ne lève jamais : `juger_blocage` rend un refus sur toute panne de jugement, et une panne des
réglages refuse le seul blocage `needs_input`, qui porte une décision.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from empire_harnais.irreversible.carte import base_du_worker
from empire_harnais.portes.crochet import SourceReglages

from .porte import juger_blocage

OUTIL = "kanban_block"
GENRE_DECISION = "needs_input"


def message_de_panne(cause: str) -> str:
    return (
        f"Porte de la revue adverse fermée : réglages illisibles ({cause}) ; le go attend, "
        "prévenir le pilote."
    )


class Crochet:
    """La porte du go, réglée par `chemin` (un empire.yaml absolu, ou None : les lieux par
    défaut du chargeur)."""

    def __init__(
        self, chemin: str | None = None, environ: Mapping[str, str] | None = None
    ):
        self.source = SourceReglages(chemin)
        self._environ = environ

    @property
    def environ(self) -> Mapping[str, str]:
        return os.environ if self._environ is None else self._environ

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge: Any):
        if tool_name != OUTIL:
            return None
        arguments = args if isinstance(args, dict) else {}
        try:
            reglages = self.source()
        except Exception as e:  # noqa: BLE001 (un crochet ne lève jamais)
            if arguments.get("kind") != GENRE_DECISION:
                return None
            cause = f"{type(e).__name__} : {str(e)[:200]}"
            return {"action": "block", "message": message_de_panne(cause)}
        carte = str(
            arguments.get("task_id") or self.environ.get("HERMES_KANBAN_TASK") or ""
        ).strip()
        try:
            base = base_du_worker(reglages, self.environ)
        except Exception as e:  # noqa: BLE001
            base = None
            if arguments.get("kind") == GENRE_DECISION:
                cause = f"{type(e).__name__} : {str(e)[:200]}"
                return {"action": "block", "message": message_de_panne(cause)}
        refus = juger_blocage(reglages, base, carte, arguments)
        return None if refus is None else {"action": "block", "message": refus}

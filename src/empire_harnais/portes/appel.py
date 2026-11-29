"""Un appel d'outil vu des portes : l'outil, ses arguments, la séance et les appels natifs.

Ce que Hermes v0.22.5 donne à un crochet `pre_tool_call` : `tool_name`, `args`, et des
identifiants d'observation (`task_id` de la séance, pas de la carte ; `session_id`...),
hermes_cli/plugins.py:1941-1961. La carte et le board se lisent ailleurs :
- un worker du Tableau joue sa carte dans un processus où `bind_worker_context` a posé
  `HERMES_KANBAN_TASK`, `HERMES_KANBAN_BOARD`, `HERMES_KANBAN_DB`, `HERMES_KANBAN_RUN_ID`,
  `HERMES_PROFILE` (gateway/session_kanban.py:155-202, `os.environ.update(env)`) ; c'est le
  signe d'une séance de worker, celui que lit Hermes (agent/delegation_context.py:83-104) ;
- la carte visée : `args["task_id"]`, sinon `HERMES_KANBAN_TASK` (tools/kanban_tools.py:189-207) ;
- le board : celui du worker est épinglé, un `board=` explicite n'y change rien
  (hermes_cli/kanban_db.py:525-559) ; hors worker, `args["board"]`, sinon le board courant.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


class Adaptateur(Protocol):
    """Les quatre appels natifs de Hermes dont les portes ont besoin (voir `portes.hermes`)."""

    def chemin_db(self, board: str | None) -> Path: ...

    def board_courant(self) -> str: ...

    def inscrire(
        self, board: str | None, carte: str, auteur: str, texte: str
    ) -> None: ...

    def profil(self) -> str: ...

    def dossier(self) -> str: ...


def _texte(valeur: Any) -> str | None:
    if valeur is None:
        return None
    texte = str(valeur).strip()
    return texte or None


@dataclass(frozen=True)
class Appel:
    outil: str
    args: dict[str, Any]
    environ: Mapping[str, str]
    hermes: Adaptateur
    reglages: dict[str, Any]

    @property
    def carte_worker(self) -> str | None:
        """La carte que joue cette séance de worker, ou None hors worker."""
        return _texte(self.environ.get("HERMES_KANBAN_TASK"))

    @property
    def en_worker(self) -> bool:
        return self.carte_worker is not None

    @property
    def carte_visee(self) -> str | None:
        """La carte sur laquelle agit un outil `kanban_*` (task_id, sinon celle du worker)."""
        return _texte(self.args.get("task_id")) or self.carte_worker

    @property
    def board_arg(self) -> str | None:
        """Le `board=` de l'appel, tel quel : Hermes le résout lui-même (et l'ignore en worker)."""
        return _texte(self.args.get("board"))

    def board_effectif(self) -> str | None:
        """Le board où l'outil agit, ou None s'il n'est pas nommé (cible implicite)."""
        epingle = _texte(self.environ.get("HERMES_KANBAN_BOARD"))
        if self.en_worker and epingle:
            return epingle.lower()
        return self.board_arg.lower() if self.board_arg else None

    def board_lu(self) -> str | None:
        """Le board pour le flux : effectif, sinon le board courant de Hermes."""
        return self.board_effectif() or _texte(self.hermes.board_courant())

    def dossier(self) -> Path:
        """Le dossier de la séance (chemins relatifs), sinon celui du processus."""
        return Path(self.hermes.dossier() or os.getcwd())

    def chemin(self, brut: str) -> Path:
        """Un chemin d'argument rendu absolu depuis le dossier de la séance (~ développé)."""
        p = Path(os.path.expanduser(brut))
        return p if p.is_absolute() else self.dossier() / p

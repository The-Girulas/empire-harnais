"""L'adaptateur natif : les quatre appels à Hermes v0.22.5 que font les portes.

Chargé seulement dans un processus de Hermes (le plugin `empire`) ; chaque import est différé.
- `chemin_db(board)` : `hermes_cli.kanban_db.kanban_db_path(board=...)`, la résolution même de
  l'outil (`HERMES_KANBAN_DB` épinglé, puis `board`, puis le board courant ;
  hermes_cli/kanban_db.py:538-565) ; un chemin, rien n'est ouvert ni écrit ;
- `board_courant()` : `kanban_db.get_current_board()` (kanban_db.py:422-425) ;
- `inscrire(...)` : `kanban_db.add_comment` sur une connexion `kanban_db_connect.connect_closing`
  (kanban_db.py:1670-1685 ; kanban_db_connect.py:788-800), la voie de `kanban_comment`
  (tools/kanban_tools.py:950-973) ; l'auteur est celui de la porte ;
- `profil()` : `hermes_cli.profiles.current_profile_name`, le profil pour lequel tourne l'appel
  (profiles.py:2053-2071), celui que Hermes inscrit comme auteur d'un commentaire. Sur sa voie
  d'échec, Hermes rend l'argument de défaut (profiles.py:2068-2071) : l'adaptateur passe None et
  lève `ProfilIllisible`, jamais `default`, qui est un profil en service (J2, M1-4) ;
- `dossier()` : `ctx.session_cwd()`, le dossier de la séance (plugins.py:605-608 ;
  website/docs/user-guide/features/plugins.md:1109) ; à défaut `TERMINAL_CWD` (le dossier de
  travail, hermes_cli/kanban_db_dispatch.py:2817-2825), puis le dossier du processus, où
  `bind_worker_context` a fait `os.chdir` vers le dossier de la carte (gateway/session_kanban.py:202).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


class ProfilIllisible(RuntimeError):
    """Hermes ne nomme aucun profil pour l'appel en cours."""


class AdaptateurHermes:
    def __init__(self, ctx: Any):
        self.ctx = ctx

    def chemin_db(self, board: str | None) -> Path:
        from hermes_cli import kanban_db

        return Path(kanban_db.kanban_db_path(board=board))

    def board_courant(self) -> str:
        from hermes_cli import kanban_db

        return kanban_db.get_current_board()

    def inscrire(self, board: str | None, carte: str, auteur: str, texte: str) -> None:
        from hermes_cli import kanban_db, kanban_db_connect

        with kanban_db_connect.connect_closing(board=board) as conn:
            kanban_db.add_comment(conn, carte, author=auteur, body=texte)

    def profil(self) -> str:
        from hermes_cli.profiles import current_profile_name

        nom = current_profile_name(None)
        if not isinstance(nom, str) or not nom.strip():
            raise ProfilIllisible(
                "profil appelant illisible : Hermes ne nomme aucun profil"
            )
        return nom

    def dossier(self) -> str:
        try:
            cwd = self.ctx.session_cwd()
        except Exception:
            cwd = ""
        return cwd or os.environ.get("TERMINAL_CWD", "")

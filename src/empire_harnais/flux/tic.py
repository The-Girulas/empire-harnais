"""Le lecteur du Tableau et l'observateur tournent seuls, au tic du dispatcher de Hermes (W2).

La voie native retenue : le crochet de plugin `on_kanban_dispatch_tick` (Hermes v0.22.5).
- Il part une fois par board et par tic de `dispatch_once`, après que le verrou du dispatcher
  est rendu (hermes_cli/kanban_db_dispatch.py:2020-2037 ; hermes_cli/kanban_db.py:242-273).
  Charge : `board`, `profile_name`, `dry_run`, `outcome`, `result` (hermes_cli/plugins.py:
  162-187). Seuls `board` et `dry_run` sont lus ; `result` porte des chemins d'espaces de
  travail, jamais lu.
- La passerelle tique chaque board vivant toutes les `kanban.dispatch_interval_seconds`
  (gateway/kanban_watchers.py:257-330 ; gateway/kanban_watchers_dispatcher.py:216-218), dans
  son processus et sous le foyer de lancement (le fil part d'un contexte vide,
  gateway/kanban_watchers_common.py:20-33 ; gestionnaire de plugins par foyer,
  hermes_cli/plugins.py:1568-1575, 1663-1680) : le plugin doit être activé sur ce profil.
- Le crochet n'est pas borné en durée (absent de `_HOOK_TIMEOUT_BOUNDED_HOOKS`,
  hermes_cli/plugins_dispatch.py:42-52) : avec `flux.tic.fond`, le passage tourne dans un fil à
  part, et un tic qui arrive pendant le passage du même board est sauté (le suivant rattrape
  tout, par le curseur).
Pourquoi pas une routine sans modèle (`hermes cron create --no-agent --script`) : son script doit
vivre sous `<HERMES_HOME>/scripts/` (cron/scheduler_script.py:323-350), tourne sous
l'interpréteur de la passerelle sauf `--interpreter` (cron/scheduler_script.py:155), et sa sortie
ou son échec part en message (cron/scheduler.py:1522-1574) : trois pièces de plus en production,
et une cadence décalée de celle du Tableau. Le tic suit le Tableau lui-même.

Un passage, sur le board tiqué : le lecteur de task_events (`kanban.synchroniser`), la fin des
boards archivés depuis le dernier passage (`kanban.finir_les_archives`), puis la relecture de
l'observateur (`observateur.lecteur.relire` : clôtures sans artefact, disjoncteur de « stale »).
Aucun appel de modèle : lecture seule de la base, écriture du flux, et au plus les gestes de
l'observateur (`hermes kanban create|block`). Une panne ne remonte jamais dans Hermes.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from empire_harnais import config
from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.kanban import finir_les_archives, synchroniser

logger = logging.getLogger(__name__)
# Hermes remplace un board None par le board courant du processus avant d'émettre ; si cette
# lecture échoue, le board reste None (hermes_cli/kanban_db.py:259-263) : alors le board par défaut.
BOARD_PAR_DEFAUT = "default"


class Tic:
    """Le rappel du crochet `on_kanban_dispatch_tick`, lié à des réglages."""

    def __init__(self, reglages: dict[str, Any] | None):
        self.reglages = reglages
        self._verrous: dict[str, threading.Lock] = {}
        self._fils: list[threading.Thread] = []
        self._garde = threading.Lock()
        self._dits: set[str] = set()

    def _reglage(self, cle: str) -> Any:
        return config.valeur(self.reglages, f"flux.tic.{cle}", True)

    def verrou_du_board(self, board: str) -> threading.Lock:
        """Un passage à la fois par board, dans ce processus."""
        with self._garde:
            return self._verrous.setdefault(board, threading.Lock())

    def _board(self, charge: dict[str, Any]) -> str | None:
        """Le board du tic, ou None si ce tic ne doit rien lancer."""
        if self.reglages is None or not self._reglage("actif"):
            return None
        if (
            charge.get("dry_run") is True
        ):  # `hermes kanban dispatch --dry-run` n'écrit rien
            return None
        board = charge.get("board") or BOARD_PAR_DEFAUT
        if not isinstance(board, str) or not IDENTIFIANT.fullmatch(board):
            return None
        voulus = config.valeur(self.reglages, "flux.kanban.boards", None)
        return None if voulus and board not in voulus else board

    def __call__(self, **charge: Any) -> None:
        try:
            board = self._board(charge)
            if board is None:
                return
            if self._reglage("fond"):
                fil = threading.Thread(
                    target=self._passage,
                    args=(board,),
                    name=f"empire-tic-{board}",
                    daemon=True,
                )
                with self._garde:
                    self._fils = [f for f in self._fils if f.is_alive()] + [fil]
                fil.start()
            else:
                self._passage(board)
        except Exception as exc:  # noqa: BLE001 : un crochet ne casse jamais le dispatcher
            self._dire("tic du Tableau", exc)

    def attendre(self, delai: float | None = None) -> bool:
        """Attend la fin des passages en fond ; vrai s'ils sont tous finis (essais, scripts)."""
        with self._garde:
            fils = list(self._fils)
        for fil in fils:
            fil.join(delai)
        return not any(f.is_alive() for f in fils)

    def _passage(self, board: str) -> None:
        verrou = self.verrou_du_board(board)
        if not verrou.acquire(blocking=False):
            return  # un passage de ce board est en cours : le prochain tic rattrape
        try:
            self._lire(board)
            if self._reglage("observateur"):
                self._observer(board)
        except Exception as exc:  # noqa: BLE001 : dit une fois, jamais remonté
            self._dire("tic du Tableau", exc)
        finally:
            verrou.release()

    def _lire(self, board: str) -> None:
        for rapport in synchroniser(self.reglages, board=board) + finir_les_archives(
            self.reglages
        ):
            if rapport.anomalie:
                self._dire(f"tic du Tableau, board {rapport.board}", rapport.anomalie)

    def _observer(self, board: str) -> None:
        try:
            from empire_harnais.observateur.lecteur import curseur_present, relire
        except ImportError as exc:
            self._dire("tic du Tableau, observateur introuvable", exc)
            return
        initialiser = bool(
            self._reglage("observateur_initialise")
        ) and not curseur_present(self.reglages, board)
        for rapport in relire(self.reglages, board=board, initialiser=initialiser):
            for ligne in (
                [rapport.anomalie] if rapport.anomalie else []
            ) + rapport.erreurs:
                self._dire(f"tic du Tableau, observateur, board {rapport.board}", ligne)

    def _dire(self, quoi: str, cause: Any) -> None:
        """Une panne donnée ne se journalise qu'une fois par processus."""
        cle = f"{quoi}:{cause}"
        with self._garde:
            if cle in self._dits:
                return
            self._dits.add(cle)
        logger.warning("empire-observateur, %s : %s", quoi, cause)

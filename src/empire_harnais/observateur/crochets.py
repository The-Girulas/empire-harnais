"""Le crochet `kanban_task_completed` de l'observateur, que le plugin `empire` (B1) enregistre.

Charge utile de Hermes v0.22.5 (hermes_cli/kanban_db.py:153-170, 2741-2742 ; doc
website/docs/user-guide/features/hooks.md:490) : `task_id`, `profile_name`, `board`,
`assignee`, `run_id`, `summary`, et `telemetry_schema_version` ajouté par le répartiteur des
plugins (hermes_cli/plugins_dispatch.py:272-273). Le crochet part après l'écriture en base, dans
le processus qui a clos (worker, tableau de bord, terminal) où le plugin est activé, par
`hermes_cli.lifecycle.invoke_hook` (kanban_db.py:153-162) ; sauf si ce processus est un worker
géré en mode sûr (`safe_worker_enabled()`, agent/safe_worker_policy.py:72-74, posé par
agent/managed_worker.py:129-143) : alors aucun crochet ne part (lifecycle.py:30-35 ;
plugins_dispatch.py:265-268), et le lecteur de task_events rattrape la clôture. Sa valeur de
retour est ignorée, et ce crochet n'est pas borné en durée (plugins_dispatch.py:36-52).
`summary` est du contenu : il n'est jamais lu. `board` est le board courant du processus
(kanban_db.py:165-170), juste
dans un worker, au terminal (`--board`) et au tableau de bord, faux pour un appel direct de
`complete_task` sur un autre board (vu le 28/10) : la carte est alors cherchée ailleurs.

Une panne ne remonte jamais dans Hermes : elle est journalisée et écrite au flux (`erreur`) ;
le lecteur de task_events reprendra la clôture, rien n'étant noté comme fait. Une carte
introuvable n'est pas une panne : elle est laissée au lecteur, avec un avertissement.

Le fichier de réglages est rangé par foyer Hermes (V1) : une passerelle multiplexée sert
plusieurs profils dans un processus où ce module est commun (hermes_cli/plugins_loader.py:
700-709). `configurer()` le range sous le foyer courant, le crochet le reprend sous le foyer de
l'appel (`irreversible.reglages.foyer`, la même clé que les gestionnaires de plugins de Hermes).
Un foyer de Hermes jamais réglé ne lit pas `./empire.yaml` : rien n'est écrit, le journal le dit.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

from empire_harnais import config
from empire_harnais.flux import ecrire as ecrire_flux
from empire_harnais.irreversible.reglages import HORS_HERMES, foyer
from empire_harnais.observateur.kanban import board_de_la_carte
from empire_harnais.observateur.traitement import SOURCE, traiter_cloture

logger = logging.getLogger(__name__)
_CHEMINS: dict[str, str | None] = {}
_verrou = threading.Lock()


class FoyerNonRegle(LookupError):
    """L'observateur n'a pas été réglé pour le foyer Hermes de l'appel."""


def configurer(empire_config: str | None) -> None:
    """Nomme le fichier de réglages du foyer courant (None : $EMPIRE_CONFIG, ./empire.yaml,
    ~/.config/empire, la résolution du harnais, pour la ligne de commande et les essais)."""
    cle = foyer()
    with _verrou:
        _CHEMINS[cle] = empire_config


def chemin_configure() -> str | None:
    """Le fichier réglé pour le foyer de l'appel ; hors de Hermes, None s'il n'est pas réglé.
    Dans Hermes, un foyer jamais réglé lève `FoyerNonRegle` (aucune résolution par défaut)."""
    cle = foyer()
    with _verrou:
        if cle in _CHEMINS:
            return _CHEMINS[cle]
    if cle == HORS_HERMES:
        return None
    raise FoyerNonRegle(f"observateur non réglé pour le foyer {cle}")


def _run(valeur: Any) -> int | None:
    try:
        return int(valeur) if valeur is not None else None
    except (TypeError, ValueError):
        return None


def _signaler(reglages: dict | None, board: Any, carte: Any) -> None:
    if reglages is None:
        return
    evenement = {"type": "observateur", "statut": "erreur", "source": SOURCE}
    for cle, valeur in (("board", board), ("carte", carte)):
        if isinstance(valeur, str) and valeur:
            evenement[cle] = valeur
    try:
        ecrire_flux(evenement, reglages)
    except Exception:  # noqa: BLE001 : le flux lui-même en panne, déjà journalisé
        logger.exception("observateur : la ligne d'erreur n'a pas pu aller au flux")


def kanban_task_completed(**charge: Any) -> None:
    """Revérifie la carte close ; voir `traitement.traiter_cloture`."""
    carte, board = charge.get("task_id"), charge.get("board") or "default"
    reglages = None
    try:
        reglages = config.charger(chemin_configure())
        if not isinstance(carte, str) or not carte:
            logger.warning("observateur : kanban_task_completed sans task_id, ignoré")
            return None
        trouve = board_de_la_carte(reglages, carte, str(board))
        if trouve is None:
            logger.warning(
                "observateur : carte %s absente du board %s et des autres ; "
                "le lecteur de task_events la reprendra",
                carte,
                board,
            )
            return None
        res = traiter_cloture(
            reglages, trouve, carte, _run(charge.get("run_id")), os.environ
        )
        logger.info("observateur : %s %s/%s", res.action, trouve, carte)
    except FoyerNonRegle as exc:  # aucun réglage à soi : rien n'est écrit nulle part
        logger.warning(
            "observateur : %s ; clôture de %s/%s laissée au lecteur de task_events",
            exc,
            board,
            carte,
        )
    except Exception:  # noqa: BLE001 : un observateur ne casse jamais une clôture
        logger.exception("observateur : panne sur la clôture de %s/%s", board, carte)
        _signaler(reglages, board, carte)
    return None

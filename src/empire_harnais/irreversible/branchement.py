"""Le branchement de la carte née du classement (R64b) : à la fin d'une carte d'étape 1 du
patron, chaque acte du champ `irreversibles` de sa fiche de classement a sa carte pour le
Monarque, par `classement.poser`.

Le plugin `empire` appelle `kanban_task_completed` de ce module à chaque fin de carte, après
l'observateur, dans le rappel qu'il enregistre sous `kanban_task_completed` (plugins/empire,
`FinDeCarte`). La charge est celle de Hermes v0.22.5 (observateur/crochets.py, en tête) :
seuls `task_id`, `board` et `run_id` servent. `summary` est du contenu : il n'est jamais lu.

Ce qui est lu, comme l'observateur le lit, en lecture seule (observateur/kanban.py) :
- la carte close, dans la base du board qui la porte (`board_de_la_carte`) ; son étape est
  l'en-tête `patron: {etape: N}` de son corps (`patron.passation.entete_de_carte`). Sans
  en-tête, ou d'une autre étape que la première : rien n'est posé, rien n'est dit ;
- le run de clôture (`task_runs`, ligne `run_id`) ; la fiche de classement est le fichier que
  nomment ses métadonnées : `metadata.patron.sortie`, sinon le premier `.md` de
  `metadata.artifacts` (`observateur.cloture.arguments_de_cloture`, puis
  `patron.passation.chemin_sortie`) ;
- les actes : `classement.cartes_du_fichier`. L'origine de leur clé est la carte close
  (`kanban:<board>/<carte>`) : un second passage sur la même carte ne crée rien, même après
  le oui ou le non du Monarque (`classement.poser` relit toutes les cartes du board).
Les réglages et la table sont ceux du crochet de l'irréversible, rangés par foyer
(`reglages.lire`) : le plugin les règle par `crochets.configurer(empire_config)`.

Ce qui est écrit : les cartes, par `classement.poser`, et rien d'autre. Le module du Kanban
(`hermes_cli.kanban_db`) et la connexion (`hermes_cli.kanban_db_connect.connect_closing`, avec
le board de la carte, que Hermes résout lui-même) ne sont importés qu'à l'appel, et seulement
s'il y a une carte à poser : ce module se charge sans Hermes. Hermes émet le crochet après son
écriture, hors de son verrou (`_fire_kanban_lifecycle_hook`, hermes_cli/kanban_db.py:153-162).

Rien ne remonte dans Hermes. Une fiche non nommée, introuvable ou illisible, un en-tête de
carte invalide, une carte introuvable, des réglages en panne : aucune carte, et un
avertissement au journal de ce module, qui nomme la carte. Toute autre panne : de même, avec
sa trace.

Limites. Le plugin `empire` n'est en service sur aucun profil avant les relèves : d'ici là, ce
branchement ne tourne que dans les essais. Aucun rattrapage : une clôture dont le crochet ne
part pas (worker géré en mode sûr, processus sans le plugin ; observateur/crochets.py, en
tête) ne pose aucune carte, et `empire observateur relire` ne la reprend pas pour le
classement. Une carte de reprise ouverte par l'observateur est une autre origine : ses actes
ont leurs propres cartes.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from empire_harnais.irreversible import classement, reglages
from empire_harnais.irreversible.table import Table
from empire_harnais.observateur import kanban
from empire_harnais.observateur.cloture import arguments_de_cloture
from empire_harnais.patron.documents import ErreurDocument
from empire_harnais.patron.passation import chemin_sortie, entete_de_carte

logger = logging.getLogger(__name__)
ETAPE = 1  # le classement, première étape du patron (patron/contrats.yaml:187-211)


class NonPose(LookupError):
    """Ce qui manque pour poser les cartes d'une clôture ; le message le nomme."""


# Les défauts attendus : dits au journal en une ligne, sans trace.
ATTENDUES = (
    NonPose,
    ErreurDocument,
    classement.ErreurClassement,
    OSError,
    sqlite3.Error,
)


def _run(valeur: Any) -> int | None:
    try:
        return int(valeur) if valeur is not None else None
    except (TypeError, ValueError):
        return None


def nees_de_la_cloture(
    regl: dict, table: Table, carte: str, annonce: str, run_id: int | None
) -> tuple[str, list[classement.CarteNee]]:
    """Le board qui porte la carte close, et les cartes à poser pour elle : aucune hors de
    l'étape 1. Rien n'est écrit. Lève si la carte, son en-tête ou sa fiche ne se lit pas."""
    board = kanban.board_de_la_carte(regl, carte, annonce)
    if board is None:
        raise NonPose(f"carte absente du board {annonce} et des autres")
    con = kanban.ouvrir(kanban.chemin_db(regl, board), regl)
    try:
        lue, run = kanban.lire_carte(con, carte), kanban.lire_run(con, run_id)
    finally:
        con.close()
    if lue is None:
        raise NonPose(f"carte absente du board {board}")
    entete = entete_de_carte(lue.corps)
    if entete is None or entete.etape != ETAPE:
        return board, []
    fiche = chemin_sortie(arguments_de_cloture(run.metadata if run else None))
    if fiche is None:
        raise NonPose("aucune fiche de classement nommée à la clôture")
    origine = f"kanban:{board}/{carte}"
    return board, classement.cartes_du_fichier(fiche, origine, regl, table)


def _poser(board: str, nees: list[classement.CarteNee]) -> list[classement.Posee]:
    """Les cartes par la voie native de Hermes, sur le board de la carte close."""
    from hermes_cli import kanban_db, kanban_db_connect

    with kanban_db_connect.connect_closing(board=board) as conn:
        return classement.poser(kanban_db, conn, nees)


def kanban_task_completed(
    task_id: Any = None, board: Any = None, run_id: Any = None, **_charge: Any
) -> None:
    """Pose les cartes du classement de la carte close ; ne lève jamais, rend None."""
    annonce = str(board or "default")
    try:
        if not isinstance(task_id, str) or not task_id:
            logger.warning("classement : kanban_task_completed sans task_id, ignoré")
            return None
        regl, table, panne = reglages.lire()
        if panne is not None:
            raise NonPose(panne)
        trouve, nees = nees_de_la_cloture(regl, table, task_id, annonce, _run(run_id))
        if nees:
            posees = _poser(trouve, nees)
            logger.info(
                "classement : %d carte(s) posée(s) pour %s/%s, %d acte(s)",
                len(posees),
                trouve,
                task_id,
                len(nees),
            )
            sans_type = [p.carte for p in posees if not p.classee]
            if sans_type:  # nées bloquées, mais block_task n'a pas pris
                logger.warning(
                    "classement : cartes de %s/%s nées sans le type %s : %s",
                    trouve,
                    task_id,
                    classement.GENRE,
                    ", ".join(sans_type),
                )
    except ATTENDUES as exc:
        logger.warning(
            "classement : irréversibles de %s/%s non posés (%s)", annonce, task_id, exc
        )
    except Exception:  # noqa: BLE001 : ce rappel ne casse jamais une clôture
        logger.exception(
            "classement : panne sur les irréversibles de %s/%s", annonce, task_id
        )
    return None


__all__ = ["NonPose", "kanban_task_completed", "nees_de_la_cloture"]

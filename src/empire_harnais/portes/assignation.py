"""La porte du garde : toute assignation d'une carte passe par `verifier_carte(board, assigne)`
(A4, `garde.adaptateurs.verifier_carte`, qui juge et journalise ; Q48).

Les trois outils qui assignent dans Hermes v0.22.5 :
- `kanban_create` : `assignee` (tools/kanban_tools_schemas.py:395-530) ;
- `kanban_request_review` : `reviewer` ; sans lui, Hermes reprend le relecteur du dernier
  `changes_requested` et réassigne quand même (`_prior_reviewer`, hermes_cli/kanban_db.py:
  3316-3325, 3384-3398) ; sans relecteur ni précédent, rien n'est réassigné ;
- `kanban_request_changes` : la carte retourne à l'exécutant du dernier `review_requested`
  (3436-3440, 3448-3456).
Le board jugé est celui où la carte vit : épinglé pour un worker, sinon `board=` ; absent, le
garde le refuse comme cible implicite (EX-269). La porte s'inscrit sur la carte visée, ou, pour
une carte créée, sur la carte du worker qui la crée.

La garde des cartes d'essai (J2, M1, B1-4) : le garde reçoit aussi le profil appelant
(`hermes.profil()`), et refuse sur tout board une carte d'un appelant hors de
`garde.profils_en_service` vers un profil qui y est. Une lecture qui lève, ou qui ne rend pas
un nom, se passe comme illisible : la règle prend l'exception elle-même, hors de la voie de
panne, pour que le refus nomme le profil visé.
"""

from __future__ import annotations

import logging

from empire_harnais.garde.adaptateurs import verifier_carte
from empire_harnais.garde.regles import APPELANT_ILLISIBLE

from .appel import Appel
from .carte import lire_carte
from .refus import Refus
from .reglages import delai_ms

logger = logging.getLogger(__name__)


def _nom(valeur: object) -> str | None:
    return valeur.strip() if isinstance(valeur, str) and valeur.strip() else None


def _assigne(appel: Appel) -> str | None:
    if appel.outil == "kanban_create":
        return _nom(appel.args.get("assignee"))
    if appel.outil == "kanban_request_review" and _nom(appel.args.get("reviewer")):
        return _nom(appel.args.get("reviewer"))
    tid = appel.carte_visee
    if tid is None:
        return None
    carte = lire_carte(
        appel.hermes.chemin_db(appel.board_arg), tid, delai_ms(appel.reglages)
    )
    if carte is None:
        return None
    if appel.outil == "kanban_request_review":
        return carte.relecteur_precedent
    return carte.executant_en_revue


def _appelant(appel: Appel) -> str:
    """Le profil appelant tel que lu, sinon `APPELANT_ILLISIBLE` (M1-4)."""
    try:
        lu = appel.hermes.profil()
    # Illisible : compté hors de la liste, jamais une panne qui ouvrirait la porte.
    except Exception as e:
        logger.warning("portes : profil appelant illisible (%s)", type(e).__name__)
        return APPELANT_ILLISIBLE
    if isinstance(lu, str) and lu.strip():
        return lu.strip()
    return APPELANT_ILLISIBLE


def juger(appel: Appel) -> list[Refus]:
    assigne = _assigne(appel)
    if assigne is None:
        return []
    board = appel.board_effectif()
    verdict = verifier_carte(board, assigne, appel.reglages, appelant=_appelant(appel))
    if verdict.accepte:
        return []
    carte = appel.carte_worker if appel.outil == "kanban_create" else appel.carte_visee
    board_arg = None if appel.outil == "kanban_create" else appel.board_arg
    return [
        Refus(
            "garde",
            tuple(verdict.lignes()),
            carte=carte,
            board=board or appel.board_lu(),
            board_arg=board_arg,
        )
    ]

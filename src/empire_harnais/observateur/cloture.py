"""Qui a clos la carte, et sa sortie passe-t-elle le patron ?

Qui a clos (relevé dans Hermes v0.22.5) :
- le crochet `kanban_task_completed` part dans le processus qui a clos, quel qu'il soit :
  worker, tableau de bord du Desktop, terminal (hermes_cli/plugins.py:157-160 ;
  kanban_db.py:2741-2742 ; découverte paresseuse des plugins, plugins.py:1817-1845). Essayé le
  28/10 : un plugin activé le reçoit pour les trois voies ([source privée]). La voie ne dit donc pas
  qui a clos ;
- la seule marque est celle de l'outil `kanban_complete` d'un worker : il ajoute
  `worker_session_id` aux métadonnées de clôture, tiré de l'environnement du worker et non du
  modèle (tools/kanban_tools.py:231-247, 742 ; HERMES_SESSION_ID posé par l'agent,
  gateway/session_context.py:81-92). Ces métadonnées vont sur le run clos (kanban_db.py:2714-2726) ;
- le Desktop (plugins/kanban/dashboard/plugin_api.py:595-596, `force=True`) et `hermes kanban
  complete` (hermes_cli/kanban.py:922-924) ne marquent rien : sur une carte jamais prise, Hermes
  fabrique un run de durée nulle sans verrou (kanban_db.py:1938-1972).
Dans le crochet, un worker de la carte se reconnaît aussi à HERMES_KANBAN_TASK
(kanban_db_dispatch.py:2812).

La clôture hors de l'outil (W2, R60). Une carte prise par un worker a un run ouvert par la prise,
qui porte `claim_lock` (kanban_db.py:2148-2160) puis `worker_pid` (kanban_db_dispatch.py:1512,
1535) ; la clôture garde l'un et l'autre sur le run clos (`_end_run`, kanban_db.py:1855-1886).
Une carte jamais prise reçoit un run fabriqué sans verrou ni processus (kanban_db.py:1938-1972).
Donc trois voies : « outil » (la marque de l'outil, ou un worker de la carte) ; « hors_outil »
(run clos ouvert par une prise, sans la marque : un script, une requête HTTP au tableau de bord
qui clôt avec `force=True`, plugins/kanban/dashboard/plugin_api.py:594-596, ou le Desktop sur une
carte en cours) ; « humaine » (aucun worker en cours). Seule la dernière est journalisée sans
reprise ; les deux autres sont jugées et reprises. Le plugin `empire` ne bloque pas la voie HTTP
en amont (verdict de la recette, affirmation réfutée) : ce rattrapage la couvre.

La sortie : `verifier_passation` du patron (A2), sur le corps de la carte et les métadonnées du
run clos. Hermes copie les pièces jointes déclarées d'un espace de travail jetable et réécrit
`metadata["artifacts"]` (kanban_db.py:2991-2995), puis efface l'espace avant le crochet
(2739-2742) ; `metadata.patron.sortie` n'est pas réécrit. Une sortie disparue est donc lue dans sa
copie jointe : la seule entrée de `metadata["artifacts"]` qui porte son nom, ou le nom que Hermes
lui donne quand il est déjà pris parmi les pièces de la carte, `<nom>_<n><suffixe>`
(`_unique_attachment_path`, kanban_db.py:3035-3044 ; une revue antérieure a pu copier la même
sortie, 3363-3369). Deux candidates, ou aucune : la sortie reste introuvable. Un fichier disparu
n'est jamais accepté au motif que Hermes l'aurait effacé : seule la copie jointe vaut preuve (HQ-2,
HQ-4). Le branchement et le tableau des routines lisent la sortie par la même voie.

Les fichiers cités par la sortie (HQ-12) se lisent de la même façon, par la même résolution
(`patron.jointes`) : le jugement tourne dans `jointes.lues_dans`, la sortie gardée à son chemin
d'origine, d'où partent ses chemins relatifs ; chaque fichier qui manque à son chemin se lit dans
sa copie jointe, et une empreinte s'y vérifie.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.observateur.kanban import Carte, Run
from empire_harnais.patron import jointes
from empire_harnais.patron.passation import (
    EnteteInvalide,
    entete_de_carte,
    verifier_passation,
)

MARQUE_AGENT = "worker_session_id"
VOIE_OUTIL, VOIE_HORS_OUTIL, VOIE_HUMAINE = "outil", "hors_outil", "humaine"


def voie(run: Run | None, carte: str, environ: Mapping[str, str]) -> str:
    """La voie de la clôture : l'outil d'un worker (ou un worker de cette carte), hors de
    l'outil pendant le run d'un worker, ou humaine (aucun worker en cours)."""
    marque = (run.metadata if run else {}).get(MARQUE_AGENT)
    if isinstance(marque, str) and marque.strip():
        return VOIE_OUTIL
    if (environ.get("HERMES_KANBAN_TASK") or "").strip() == carte:
        return VOIE_OUTIL
    return VOIE_HORS_OUTIL if run is not None and run.pris else VOIE_HUMAINE


def par_agent(run: Run | None, carte: str, environ: Mapping[str, str]) -> bool:
    """Vrai si la clôture doit être jugée et reprise : toute voie sauf la voie humaine."""
    return voie(run, carte, environ) != VOIE_HUMAINE


def arguments_de_cloture(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Les arguments à passer au patron ; la sortie disparue est lue dans sa copie."""
    meta = copy.deepcopy(metadata) if isinstance(metadata, dict) else {}
    patron = meta.get("patron")
    sortie = patron.get("sortie") if isinstance(patron, dict) else None
    if isinstance(sortie, str) and sortie.strip() and not Path(sortie).exists():
        copie_ = jointes.copie_de(sortie, meta.get("artifacts"))
        if copie_:
            patron["sortie"] = copie_
    return {"metadata": meta}


@dataclass(frozen=True)
class Jugement:
    """Ce que l'observateur sait d'une clôture."""

    carte: Carte
    run: Run | None
    agent: bool
    patron: bool
    etape: int | None
    manques: tuple[str, ...]
    voie: str = VOIE_OUTIL


def _entete(carte: Carte) -> tuple[bool, int | None]:
    try:
        entete = entete_de_carte(carte.corps)
    except EnteteInvalide:
        return True, None
    return (entete is not None, entete.etape if entete else None)


def juger(
    carte: Carte, run: Run | None, environ: Mapping[str, str], reglages: dict
) -> Jugement:
    patron, etape = _entete(carte)
    manques: tuple[str, ...] = ()
    if patron:
        meta = run.metadata if run and isinstance(run.metadata, dict) else {}
        meta = copy.deepcopy(meta)
        with jointes.lues_dans(meta.get("artifacts")):
            manques = tuple(
                verifier_passation(carte.corps, {"metadata": meta}, reglages)
            )
    v = voie(run, carte.id, environ)
    return Jugement(
        carte=carte,
        run=run,
        agent=v != VOIE_HUMAINE,
        patron=patron,
        etape=etape,
        manques=manques,
        voie=v,
    )

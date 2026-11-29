"""Les rappels du patron de V2-1, branchés par le plugin `empire` (intégration de la vague 2).

Fonctions de `patron.fin`, `patron.passation` et `patron.brief`, appelées aux bons moments :
- `pre_tool_call` de `kanban_create` : une carte au patron (en-tête `patron:`) porte son contrat de
  fin, entier, dans les 2000 premiers caractères (`fin.contrat_de_carte`, V21-1). Une carte qui
  nomme dans `parents` une carte d'étape 1 au patron n'est permise qu'après une fiche de
  classement complète (`passation.fille_permise`, V21-8, EX-105) : la fiche est la sortie que
  nomment les métadonnées du dernier run clos du parent (`passation.chemin_sortie`), lue à son
  chemin ou dans sa copie jointe (`jointes.lues_dans`). Un parent d'une autre étape n'est pas
  jugé : sa chaîne est née d'une carte d'étape 1 déjà jugée ;
- `pre_tool_call` de `kanban_complete` : sur une carte au patron, la fin déclarée « terminé » est
  jugée hors de l'exécutant (`fin.juger_cloture`, V21-4) : sans action exécutée dans la session,
  refusée ; à la première déclaration, la preuve est demandée, puis la reconfirmation passe.
  Le compte des actions est celui des gardes de V2-2 (`Gardes.actions`). Les métadonnées de la
  clôture portent `metadata.patron` égal à `fin.metadonnees(...)["patron"]` : un crochet ne pose
  rien dans les arguments, il refuse, et le message donne la valeur attendue (arbitrage 9) ;
- `pre_tool_call` de `delegate_task` : sur une carte au patron seulement (`HERMES_KANBAN_TASK`),
  chaque tâche a son but et son `output_schema`, et dès deux tâches, des brouillons isolés et des
  angles distincts (`brief.verifier_taches`, V21-12 ; arbitrage 10). Hors carte, ou sur une carte
  hors patron, une délégation n'est pas jugée ;
- `post_tool_call` de `delegate_task` : chaque entrée du résultat passe à `brief.resultat_valide`,
  et un schéma non vérifié ou invalide se dit au journal.

L'interdiction de rouvrir une carte finie (EX-070) est la garde `carte_finie` de V2-2, dont le
refus renvoie à la carte fille ; `fin.carte_fille` en rend les arguments.

Un rappel de Hermes qui lève bloque l'outil : ces rappels ne lèvent jamais. Une carte illisible
ou une sortie illisible ne bloquent rien ici : la porte de clôture (B1) les juge déjà.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import brief, fin, jointes, passation
from .documents import ErreurDocument, lire_document

logger = logging.getLogger(__name__)

TACHE = "HERMES_KANBAN_TASK"
TETE = "Patron de l'Empire (V2-1)"
ETAPE_CLASSEMENT = 1


def _texte(valeur: Any) -> str | None:
    return valeur.strip() if isinstance(valeur, str) and valeur.strip() else None


def _bloquer(texte: str) -> dict[str, str]:
    return {"action": "block", "message": f"{TETE} : {texte}"}


def _corps(tache: Any) -> str:
    corps = (
        tache.get("body") if isinstance(tache, dict) else getattr(tache, "body", None)
    )
    return corps if isinstance(corps, str) else ""


def _au_patron(corps: str) -> bool:
    try:
        return passation.entete_de_carte(corps) is not None
    except passation.EnteteInvalide:
        return True


def taches_de(args: dict[str, Any]) -> Any:
    """Les tâches d'un `delegate_task` : `tasks`, ou la forme ancienne d'un seul but (`goal`,
    `context`, `output_schema` en tête, que Hermes enveloppe en un lot d'une tâche)."""
    if "tasks" in args:
        return args.get("tasks")
    if "goal" in args:
        return [{k: args[k] for k in ("goal", "context", "output_schema") if k in args}]
    return None


def _json(valeur: Any) -> str:
    return json.dumps(valeur, ensure_ascii=False, sort_keys=True, default=str)


class Crochet:
    """Les rappels du patron. `lire_carte(id)` rend la carte de Hermes (ou None) ; `actions(id)`
    rend les actions exécutées comptées pour la carte ; `lire_runs(id)` rend les métadonnées des
    runs clos de la carte, du plus ancien au plus récent ; `reglages()` rend empire.yaml chargé
    (None : `config.charger()` du patron)."""

    def __init__(
        self,
        *,
        lire_carte: Callable[[str], Any] | None = None,
        actions: Callable[[str], int] | None = None,
        environ: Any = None,
        lire_runs: Callable[[str], list[Any]] | None = None,
        reglages: Callable[[], Any] | None = None,
    ) -> None:
        self._lire_carte = lire_carte
        self._actions = actions
        self._environ = os.environ if environ is None else environ
        self._lire_runs = lire_runs
        self._reglages = reglages
        self._montrees: set[str] = set()
        self._verrou = threading.Lock()

    def _regl(self) -> Any:
        return self._reglages() if self._reglages is not None else None

    def _tache(self, ident: str) -> Any:
        return self._lire_carte(ident) if self._lire_carte is not None else None

    # -- pre_tool_call

    def pre_tool_call(self, **charge: Any) -> dict[str, str] | None:
        try:
            outil = charge.get("tool_name")
            args = charge.get("args") if isinstance(charge.get("args"), dict) else {}
            if outil == "kanban_create":
                return self._creation(args)
            if outil == "kanban_complete":
                return self._cloture(args)
            if outil == "delegate_task":
                return self._delegation(args)
        except Exception as e:  # noqa: BLE001 : un rappel ne lève jamais
            logger.error("patron : rappel en panne (%s)", type(e).__name__)
        return None

    def _creation(self, args: dict[str, Any]) -> dict[str, str] | None:
        corps = args.get("body") if isinstance(args.get("body"), str) else ""
        manques = fin.contrat_de_carte(corps) if _au_patron(corps) else []
        manques += self._fille(args.get("parents"))
        if not manques:
            return None
        return _bloquer("carte refusée, " + " ; ".join(manques))

    def _fille(self, parents: Any) -> list[str]:
        """Les manques de chaque parent d'étape 1 au patron dont la fiche n'est pas complète."""
        manques: list[str] = []
        for brut in parents if isinstance(parents, list) else []:
            ident = _texte(brut)
            tache = self._tache(ident) if ident else None
            if tache is None:
                continue
            try:
                entete = passation.entete_de_carte(_corps(tache))
            except passation.EnteteInvalide:
                continue  # la porte de clôture juge l'en-tête du parent
            if entete is None or entete.etape != ETAPE_CLASSEMENT:
                continue
            manques += [f"parent {ident} : {m}" for m in self._fiche_du_parent(ident)]
        return manques

    def _fiche_du_parent(self, ident: str) -> list[str]:
        runs = self._lire_runs(ident) if self._lire_runs is not None else []
        for meta in reversed(runs if isinstance(runs, list) else []):
            if not isinstance(meta, dict):
                continue
            chemin = passation.chemin_sortie({"metadata": meta})
            if chemin is None:
                continue
            p = Path(chemin).expanduser()
            with jointes.lues_dans(meta.get("artifacts")):
                try:
                    fiche = lire_document(jointes.a_lire(p))
                except ErreurDocument as e:
                    return [f"fiche de classement illisible ({e})"]
                return passation.fille_permise(fiche, self._regl(), base=p.parent)
        return passation.fille_permise(None)

    def _carte(self, args: dict[str, Any]) -> str | None:
        return _texte(args.get("task_id")) or _texte(self._environ.get(TACHE))

    def _cloture(self, args: dict[str, Any]) -> dict[str, str] | None:
        carte = self._carte(args)
        tache = self._tache(carte) if carte else None
        if tache is None:
            return None
        try:
            entete = passation.entete_de_carte(_corps(tache))
        except passation.EnteteInvalide:
            return None  # la porte de clôture refuse l'en-tête
        chemin = passation.chemin_sortie(args) if entete else None
        if chemin is None:
            return None
        try:
            sortie = lire_document(chemin)
        except ErreurDocument:
            return None
        if not isinstance(sortie, dict):
            return None
        with self._verrou:
            montree = carte in self._montrees
        actions = self._actions(carte) if self._actions is not None else 0
        jugement = fin.juger_cloture(
            sortie, actions_executees=actions, preuve_montree=montree
        )
        if jugement.issue == "refus":
            return _bloquer(jugement.message)
        ecart = self._metadonnees(args, sortie, entete.etape, chemin)
        if ecart is not None:
            return ecart
        if jugement.issue == "reconfirmer":
            with self._verrou:
                self._montrees.add(carte)
            return _bloquer(jugement.message)
        return None

    @staticmethod
    def _metadonnees(
        args: dict[str, Any], sortie: dict, etape: int, chemin: str
    ) -> dict[str, str] | None:
        """Le refus d'une clôture dont `metadata.patron` n'est pas celui de `fin.metadonnees`."""
        attendu = fin.metadonnees(sortie, etape=etape, chemin=chemin)["patron"]
        meta = args.get("metadata") if isinstance(args.get("metadata"), dict) else {}
        if meta.get("patron") == attendu:
            return None
        return _bloquer(
            "clôture refusée, metadata.patron diffère de fin.metadonnees : poser "
            f"metadata.patron = {_json(attendu)}"
        )

    def _delegation(self, args: dict[str, Any]) -> dict[str, str] | None:
        carte = _texte(self._environ.get(TACHE))
        tache = self._tache(carte) if carte else None
        if tache is None or not _au_patron(_corps(tache)):
            return None
        manques = brief.verifier_taches(taches_de(args))
        if not manques:
            return None
        return _bloquer("délégation refusée, " + " ; ".join(manques))

    # -- post_tool_call

    def post_tool_call(self, **charge: Any) -> None:
        try:
            if charge.get("tool_name") != "delegate_task":
                return None
            resultat = charge.get("result")
            donnees = json.loads(resultat) if isinstance(resultat, str) else resultat
            entrees = donnees.get("results") if isinstance(donnees, dict) else None
            for rang, entree in enumerate(entrees if isinstance(entrees, list) else []):
                manques = brief.resultat_valide(entree)
                if manques:
                    logger.warning(
                        "patron : résultat %s de delegate_task : %s",
                        rang,
                        " ; ".join(manques),
                    )
        except Exception:  # noqa: BLE001 : un rappel ne lève jamais
            return None
        return None

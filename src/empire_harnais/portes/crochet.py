"""Le crochet des portes : `Portes.pre_tool_call(**charge)`, aux arguments exacts de Hermes.

Hermes v0.22.5 appelle chaque rappel `pre_tool_call` avec `tool_name`, `args`, `task_id`,
`session_id`, `tool_call_id`, `turn_id`, `api_request_id`, `middleware_trace` et
`telemetry_schema_version` (hermes_cli/plugins.py:1941-1961 ; plugins_dispatch.py:271-272) ;
`{"action": "block", "message"}` bloque, le message devient le résultat de l'outil
(plugins.py:1962-1987) ; `None` laisse passer.

Pourquoi `pre_tool_call` et non un intergiciel : c'est la voie de veto native (« veto via
pre_tool_call », plugins.py:143). Un rappel qui lève ou dépasse son délai y est bloqué
(plugins_dispatch.py:276-293), et un veto l'emporte sur toute autre directive (plugins.py:
1946-1951). Un intergiciel `tool_request` ou `tool_execution` (hermes_cli/middleware.py:18-26)
qui lève est sauté et l'appel continue (middleware.py:200-210 ; model_tools.py:753-762) : une
porte y serait ouverte par sa propre panne. Un plugin peut enregistrer plusieurs rappels du
même crochet (plugins.py:943-965) : I2 y ajoutera celui de l'irréversible (B5), à part.

Une panne ferme la porte : réglages illisibles, base illisible, erreur du harnais, l'appel
d'un outil gardé est refusé et la panne dite. Une carte hors patron ne bloque jamais : réglages
illisibles, `kanban_complete` et `kanban_request_review` lisent d'abord la carte visée sans
réglages (`lire_carte`, puis `entete_de_carte`) ; lue et hors patron, elle passe (sans le
contrôle du garde sur le relecteur, qui demande les réglages). Une carte illisible, inconnue ou
d'en-tête malformé reste refusée, comme tout autre outil gardé (`kanban_create`, `write_file`...).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import ecrire
from empire_harnais.patron.passation import entete_de_carte

from . import assignation, cloture, fichiers, tableau
from .appel import Adaptateur, Appel
from .carte import lire_carte
from .refus import Refus, commentaire, evenement, message
from .reglages import defauts, delai_ms, lire, outils

logger = logging.getLogger(__name__)

JUGES: tuple[tuple[str, Callable[[Appel], list[Refus]]], ...] = (
    ("cloture", cloture.juger),
    ("assignation", assignation.juger),
    ("commandes", tableau.juger),
    ("navigateur", tableau.juger_navigateur),
    ("lectures", tableau.juger_lecture),
    ("fichiers", fichiers.juger),
)
# Les portes qui ne jugent qu'en séance de worker.
EN_WORKER = ("commandes", "navigateur", "lectures")
FERMEE = "Porte de l'Empire fermée"


def _cause(e: BaseException) -> str:
    return f"{type(e).__name__} : {str(e)[:200]}"


class SourceReglages:
    """empire.yaml chargé et validé par le chargeur (A1), relu quand le fichier change."""

    def __init__(self, chemin: str | os.PathLike | None = None):
        self.chemin = chemin
        self._signature: tuple | None = None
        self._reglages: dict[str, Any] | None = None

    def __call__(self) -> dict[str, Any]:
        fichier = (
            Path(self.chemin).expanduser()
            if self.chemin
            else config.chemin_par_defaut()
        )
        try:
            signature = (str(fichier), fichier.stat().st_mtime_ns)
        except OSError:
            signature = (str(fichier), None)
        if signature != self._signature or self._reglages is None:
            self._reglages = config.charger(self.chemin)
            self._signature = signature
        return self._reglages


class Portes:
    def __init__(
        self,
        hermes: Adaptateur,
        source: Callable[[], dict[str, Any]],
        environ: Mapping[str, str] | None = None,
    ):
        self.hermes = hermes
        self.source = source
        self._environ = environ

    @classmethod
    def depuis_hermes(cls, ctx: Any, chemin_config: str | None = None) -> Portes:
        """Les portes branchées sur le Hermes qui charge le plugin (`portes.hermes`)."""
        from .hermes import AdaptateurHermes

        return cls(AdaptateurHermes(ctx), SourceReglages(chemin_config))

    @property
    def environ(self) -> Mapping[str, str]:
        return self._environ if self._environ is not None else os.environ

    def pre_tool_call(
        self, tool_name: str = "", args: Any = None, **_charge: Any
    ) -> dict | None:
        outil = str(tool_name or "")
        environ = self.environ
        try:
            reglages = self.source()
        except Exception as e:  # réglages illisibles : les portes se ferment
            return self._panne_reglages(outil, args, environ, e)
        juges = [juge for porte, juge in JUGES if outil in outils(reglages, porte)]
        if not juges:
            return None
        appel = Appel(
            outil,
            dict(args) if isinstance(args, dict) else {},
            environ,
            self.hermes,
            reglages,
        )
        try:
            refus = [r for juge in juges for r in juge(appel)]
        except Exception as e:  # le harnais n'a pas pu juger : la porte se ferme
            logger.exception("portes : %s non jugé", outil)
            refus = [self._refus_panne(appel, e)]
        if not refus:
            return None
        notes = self._consigner(appel, refus)
        return {"action": "block", "message": message(refus, outil, notes)}

    def _panne_reglages(
        self, outil: str, args: Any, environ: Mapping[str, str], e: Exception
    ) -> dict | None:
        """Sans réglages, les portes jugent sur leurs défauts : elles se ferment, sauf à la
        clôture d'une carte lue hors patron."""
        if outil in outils(defauts(), "cloture") and self._hors_patron(
            outil, args, environ
        ):
            return None
        gardes = set().union(
            *(outils(defauts(), p) for p in ("cloture", "assignation", "fichiers"))
        )
        en_worker = bool((environ.get("HERMES_KANBAN_TASK") or "").strip())
        du_worker = set().union(*(outils(defauts(), p) for p in EN_WORKER))
        if outil not in gardes and not (en_worker and outil in du_worker):
            return None
        logger.error("portes : réglages illisibles (%s)", _cause(e))
        texte = f"{FERMEE} : réglages illisibles ({_cause(e)}). {outil} refusé ; prévenir le pilote."
        return {"action": "block", "message": texte}

    def _hors_patron(self, outil: str, args: Any, environ: Mapping[str, str]) -> bool:
        """La carte visée, lue sans réglages, est-elle hors patron ? Faux si elle est
        illisible, inconnue ou d'en-tête malformé."""
        appel = Appel(
            outil,
            dict(args) if isinstance(args, dict) else {},
            environ,
            self.hermes,
            {},
        )
        tid = appel.carte_visee
        if tid is None:
            return False
        try:
            carte = lire_carte(
                self.hermes.chemin_db(appel.board_arg), tid, delai_ms(None)
            )
            return carte is not None and entete_de_carte(carte.corps) is None
        except Exception as e:  # illisible ou malformée : la porte reste fermée
            logger.error("portes : carte %s non lue en panne (%s)", tid, _cause(e))
            return False

    def _refus_panne(self, appel: Appel, e: Exception) -> Refus:
        carte = (
            appel.carte_visee
            if appel.outil.startswith("kanban_")
            else appel.carte_worker
        )
        texte = (
            f"{FERMEE} : le harnais n'a pas pu juger l'appel ({_cause(e)}) ; "
            "il est refusé faute de jugement, prévenir le pilote"
        )
        try:
            board = appel.board_effectif()
        except Exception:
            board = None
        return Refus(
            "panne", (texte,), carte=carte, board=board, board_arg=appel.board_arg
        )

    def _consigner(self, appel: Appel, refus: list[Refus]) -> str:
        """Chaque refus au flux et sur sa carte ; un échec est dit, jamais il ne rouvre la porte."""
        notes = []
        try:
            profil = self.hermes.profil()
        except Exception:
            profil = None
        inscrire = lire(appel.reglages, "portes.carte.inscrire") is True
        auteur = str(lire(appel.reglages, "portes.carte.auteur"))
        lignes_max = int(lire(appel.reglages, "portes.carte.lignes_max"))
        for r in refus:
            try:
                ecrire(
                    evenement(r, appel.outil, profil, appel.reglages), appel.reglages
                )
            except Exception as e:
                logger.error("portes : flux non écrit (%s)", _cause(e))
                notes.append(f"(flux non écrit : {type(e).__name__})")
            if inscrire and r.carte:
                try:
                    self.hermes.inscrire(
                        r.board_arg,
                        r.carte,
                        auteur,
                        commentaire(r, appel.outil, lignes_max),
                    )
                except Exception as e:
                    logger.error(
                        "portes : carte %s non inscrite (%s)", r.carte, _cause(e)
                    )
                    notes.append(
                        f"(porte non inscrite sur la carte : {type(e).__name__})"
                    )
        return " ".join(dict.fromkeys(notes))

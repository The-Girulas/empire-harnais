"""Les gardes du plugin `empire` : les rappels `pre_tool_call` et `post_tool_call` (V2-2).

Un rappel `pre_tool_call` de Hermes qui lève ou dépasse son délai bloque l'outil
(hermes_cli/plugins_dispatch.py:59, :164, :290-293) : ces rappels ne lèvent jamais et rendent
vite. Le doute vaut refus, sauf là où la spécification dit « non jugé ».
"""

from __future__ import annotations

import fnmatch
import threading
from collections.abc import Callable, Mapping
from typing import Any

from . import regles
from .appel import Appel, Panne, borner, texte_plein

SOURCE = "gardes"
IDS = (
    "fin_sans_action",
    "carte_finie",
    "revue_sans_controleur",
    "blocage_sans_nature",
    "ecriture_avant_p5",
    "skill_manage",
    "statut_hors_enumeration",
    "carte_sans_intention",
)
NON_COMPTEES = ("blocked", "cancelled")


class Gardes:
    """Les huit gardes, branchées par le plugin sur `pre_tool_call` et `post_tool_call`."""

    def __init__(
        self,
        reglages: Mapping[str, Any] | Callable[[], Mapping[str, Any]],
        *,
        lire_carte: Callable[[str], Any] | None = None,
        profil: Callable[[], str | None] | None = None,
        environ: Mapping[str, str] | None = None,
        ecrire_flux: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self._reglages = reglages
        self._lire_carte = lire_carte
        self._profil = profil
        self._environ: Any = _environ_du_processus() if environ is None else environ
        self._ecrire_flux = ecrire_flux
        self._actions: dict[str, int] = {}
        self._verrou = threading.Lock()
        self._gardes = {
            "fin_sans_action": lambda a: regles.fin_sans_action(a, self.actions),
            "carte_finie": regles.carte_finie,
            "revue_sans_controleur": regles.revue_sans_controleur,
            "blocage_sans_nature": regles.blocage_sans_nature,
            "ecriture_avant_p5": regles.ecriture_avant_p5,
            "skill_manage": regles.skill_manage,
            "statut_hors_enumeration": regles.statut_hors_enumeration,
            "carte_sans_intention": regles.carte_sans_intention,
        }

    def _appel(self, charge: Mapping[str, Any]) -> Appel:
        return Appel(
            charge, self._reglages, self._environ, self._lire_carte, self._profil
        )

    # -- le compte des actions

    def actions(self, carte: Any) -> int:
        """Les actions comptées pour la carte (0 pour une carte inconnue ou qui n'est pas un
        texte) : l'`actions_executees` de `fin.juger_cloture` (V2-1)."""
        if not isinstance(carte, str):
            return 0
        with self._verrou:
            return self._actions.get(carte, 0)

    def post_tool_call(self, **charge: Any) -> None:
        """Compte l'action de la carte du worker ; ne lève jamais."""
        try:
            a = self._appel(charge)
            worker = a.worker()
            if a.outil is None or not worker:
                return
            if charge.get("status") in NON_COMPTEES:
                return
            hors = a.cfg["fin_sans_action"]["hors_actions"]
            if any(fnmatch.fnmatchcase(a.outil, m) for m in hors):
                return
            with self._verrou:
                self._actions[worker] = self._actions.get(worker, 0) + 1
        except Exception:  # noqa: BLE001 : un rappel ne lève jamais
            return

    # -- le refus

    def pre_tool_call(self, **charge: Any) -> dict[str, str] | None:
        """Le refus `{"action": "block", "message": ...}` de la première garde qui refuse, sinon
        None ; ne lève jamais."""
        try:
            a = self._appel(charge)
            if a.outil is None:
                return None
            for ident in IDS:
                refus = self._juger(ident, a)
                if refus is not None:
                    return self._refuser(ident, refus, a)
        except Exception:  # noqa: BLE001 : un rappel ne lève jamais
            return None
        return None

    def _juger(self, ident: str, a: Appel) -> regles.Refus | None:
        try:
            return self._gardes[ident](a)
        except Panne as p:
            return regles.Refus(str(p), panne=True)
        except Exception as e:  # noqa: BLE001 : le doute vaut refus
            return regles.Refus(f"erreur interne ({type(e).__name__})", panne=True)

    def _refuser(self, ident: str, refus: regles.Refus, a: Appel) -> dict[str, str]:
        tete = f"Garde de l'Empire ({ident})" + (" en panne" if refus.panne else "")
        self._noter(ident, refus, a)
        return {"action": "block", "message": f"{tete} : {refus.texte}"}

    def _noter(self, ident: str, refus: regles.Refus, a: Appel) -> None:
        """Un événement par refus, sans valeur d'argument ; un échec ne change pas le verdict."""
        ecrire = self._ecrire_flux
        if ecrire is None or not a.cfg["flux"]:
            return
        evenement: dict[str, Any] = {
            "source": SOURCE,
            "type": ident,
            "statut": "panne" if refus.panne else "bloque",
            "outil": a.outil,
        }
        profil = a.nom_du_profil()
        carte = texte_plein(refus.carte) or a.worker()
        if profil:
            evenement["profil"] = profil
        if carte:
            evenement["carte"] = carte
        try:
            borner(lambda: ecrire(evenement), a.echeance, a.delai, toujours=True)
        except Exception:  # noqa: BLE001
            return


def _environ_du_processus() -> Mapping[str, str]:
    import os

    return os.environ

"""Ce que les gardes savent d'un appel d'outil : l'outil, ses arguments, les réglages du moment,
l'environnement du worker, les cartes lues (une fois par appel), la ligne du terminal.

Rien ne lève vers l'appelant : une lecture qui échoue, est trop lente ou manque lève `Panne`, que
la garde concernée rend en refus de panne (V22-11). Les attentes d'un appel partagent une seule
échéance, `gardes.delai_s` après son début : l'appel rend en moins de `delai_s` plus une seconde,
quel que soit le nombre de lectures lentes (V22-10).
"""

from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from . import commande, reglages

TACHE = "HERMES_KANBAN_TASK"
ESPACE = "HERMES_KANBAN_WORKSPACE"
CWD = "TERMINAL_CWD"
PROGRAMME_DE_SECOURS = "hermes"
CARTES_MAX = 64


class Panne(Exception):
    """Une lecture dont dépend la garde est impossible : le refus de panne porte la cause."""


def borner(
    fonction: Callable[[], Any],
    echeance: float,
    delai: float,
    *,
    toujours: bool = False,
) -> Any:
    """Rend ce que rend `fonction`, ou lève : son exception, ou `TimeoutError` passé `echeance`
    (une heure de `time.monotonic`, celle de l'appel entier). `delai` nomme la borne du message.
    Échéance passée : `fonction` n'est pas lancée, sauf `toujours`, qui la lance sans l'attendre."""
    if time.monotonic() >= echeance and not toujours:
        raise TimeoutError(f"pas de réponse en {delai} s")
    sortie: dict[str, Any] = {}

    def cible() -> None:
        try:
            sortie["valeur"] = fonction()
        except BaseException as e:  # noqa: BLE001 : le fil ne doit rien laisser filer
            sortie["erreur"] = e

    fil = threading.Thread(target=cible, daemon=True)
    fil.start()
    fil.join(max(0.0, echeance - time.monotonic()))
    if fil.is_alive():
        raise TimeoutError(f"pas de réponse en {delai} s")
    if "erreur" in sortie:
        raise sortie["erreur"]
    return sortie.get("valeur")


def champ(objet: Any, nom: str) -> Any:
    """Le champ d'une carte, mapping ou objet."""
    if isinstance(objet, Mapping):
        return objet.get(nom)
    return getattr(objet, nom, None)


def texte_plein(valeur: Any) -> str | None:
    return valeur if isinstance(valeur, str) and valeur.strip() else None


class Appel:
    """Un appel d'outil, vu des gardes."""

    def __init__(
        self,
        charge: Mapping[str, Any],
        source_reglages: Any,
        environ: Any,
        lire_carte: Callable[[str], Any] | None,
        profil: Callable[[], Any] | None = None,
    ) -> None:
        debut = time.monotonic()
        outil = charge.get("tool_name")
        self.outil: str | None = outil if isinstance(outil, str) else None
        args = charge.get("args")
        self.args: dict[str, Any] = args if isinstance(args, dict) else {}
        self.charge = charge
        self._environ = environ
        self._lire_carte = lire_carte
        self.profil = profil
        self._cartes: dict[str, Any] = {}
        self._commandes: list[commande.CommandeKanban] | None = None
        self._illisible = False
        self.brut, self.cfg, self.cause = self._lire_reglages(source_reglages)
        # l'échéance unique de l'appel : chaque attente la consomme (V22-10)
        self.echeance = debut + self.delai

    # -- réglages

    @staticmethod
    def _lire_reglages(source: Any) -> tuple[Any, dict[str, Any], str | None]:
        """(réglages bruts, table `gardes`, cause de panne) ; en panne, les défauts."""
        try:
            brut = source() if callable(source) else source
            return brut, reglages.lire(brut), None
        except Exception as e:  # noqa: BLE001 : toute panne de réglage devient un refus de panne
            return {}, copy.deepcopy(reglages.DEFAUTS), str(e) or type(e).__name__

    def profil_de(self, nom: str) -> str:
        """`profils.<nom>` des réglages, ou `Panne`."""
        profils = self.brut.get("profils") if isinstance(self.brut, Mapping) else None
        valeur = profils.get(nom) if isinstance(profils, Mapping) else None
        if not texte_plein(valeur):
            raise Panne(f"profils.{nom} absent des réglages")
        return valeur

    @property
    def programme(self) -> str:
        """`commandes.hermes[0]`, sinon `hermes` (réglages illisibles compris)."""
        if self.cause or not isinstance(self.brut, Mapping):
            return PROGRAMME_DE_SECOURS
        commandes = self.brut.get("commandes")
        liste = commandes.get("hermes") if isinstance(commandes, Mapping) else None
        if isinstance(liste, list) and liste and texte_plein(liste[0]):
            return liste[0]
        return PROGRAMME_DE_SECOURS

    @property
    def delai(self) -> float:
        return float(self.cfg["delai_s"])

    # -- environnement

    def env(self, nom: str) -> str | None:
        try:
            return texte_plein(self._environ.get(nom))
        except Exception:  # noqa: BLE001 : un environnement illisible vaut un nom absent
            return None

    def worker(self) -> str | None:
        return self.env(TACHE)

    def carte_visee(self) -> str | None:
        """`args.task_id`, sinon la carte du worker ; pour `kanban_link`, `args.child_id`."""
        if self.outil == "kanban_link":
            return texte_plein(self.args.get("child_id"))
        return texte_plein(self.args.get("task_id")) or self.worker()

    # -- cartes

    def carte(self, ident: str) -> Any:
        """La carte `ident` (None : inconnue) ; `Panne` si elle ne se lit pas à temps."""
        if ident in self._cartes:
            return self._cartes[ident]
        if self._lire_carte is None:
            raise Panne("aucun lecteur de cartes")
        lire = self._lire_carte
        try:
            carte = borner(lambda: lire(ident), self.echeance, self.delai)
        except Exception as e:  # noqa: BLE001
            raise Panne(f"carte illisible ({type(e).__name__}: {e})") from e
        self._cartes[ident] = carte
        return carte

    def nom_du_profil(self) -> str | None:
        """Le profil de l'appel, ou None (absent, illisible, qui lève)."""
        if self.profil is None:
            return None
        try:
            return texte_plein(self.profil())
        except Exception:  # noqa: BLE001 : un profil illisible vaut un profil inconnu
            return None

    # -- terminal

    def commandes_kanban(self) -> list[commande.CommandeKanban] | None:
        """Les commandes Kanban de la ligne du terminal ; None si elle ne se découpe pas
        (`illisible` le dit) ou n'est pas un texte."""
        if self._commandes is not None or self._illisible:
            return self._commandes
        ligne = self.args.get("command")
        if self.outil != "terminal" or not isinstance(ligne, str):
            self._commandes = []
            return self._commandes
        try:
            self._commandes = commande.commandes_kanban(ligne, self.programme)
        except commande.CommandeIllisible:
            self._illisible = True
        return self._commandes

    def illisible_et_kanban(self) -> bool:
        """La ligne ne se découpe pas et porte le nom du programme et `kanban`."""
        self.commandes_kanban()
        ligne = self.args.get("command")
        return (
            self._illisible
            and isinstance(ligne, str)
            and commande.nomme_kanban(ligne, self.programme)
        )

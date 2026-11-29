"""Le rappel `pre_tool_call` de la Forge : jamais d'écriture dans la config de Hermes (V2-10).

Un rappel de Hermes qui lève ou dépasse son délai bloque l'outil : ce rappel ne lève jamais et
rend vite. Le doute vaut refus pour un outil de la liste et un profil jugé. Réglages illisibles :
tout profil est jugé, avec les outils et les exceptions des défauts, et une racine de Hermes
illisible refuse toute écriture.
"""

from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from . import chemins
from .reglages import DEFAUTS, lire, profils_de

SOURCE = "gardes_forge"
IDENT = "config_hermes"
TETE = f"Garde de l'Empire ({IDENT})"
RELEVE = "la config de Hermes et ses profils ne s'écrivent que par une relève"


class _Refus(Exception):
    def __init__(self, texte: str, *, panne: bool = False) -> None:
        super().__init__(texte)
        self.texte = texte
        self.panne = panne


def _borner(fonction: Callable[[], Any], echeance: float) -> None:
    """Lance `fonction` dans un fil et l'attend jusqu'à `echeance` ; au-delà, elle est
    abandonnée (`TimeoutError`). Son exception est relevée."""
    sortie: dict[str, BaseException] = {}

    def cible() -> None:
        try:
            fonction()
        except BaseException as e:  # noqa: BLE001 : le fil ne doit rien laisser filer
            sortie["erreur"] = e

    fil = threading.Thread(target=cible, daemon=True)
    fil.start()
    fil.join(max(0.0, echeance - time.monotonic()))
    if fil.is_alive():
        raise TimeoutError("flux sans réponse")
    if "erreur" in sortie:
        raise sortie["erreur"]


def _texte_plein(v: Any) -> str | None:
    return v if isinstance(v, str) and v.strip() else None


class GardeConfig:
    """La garde, branchée par le plugin sur `pre_tool_call`."""

    def __init__(
        self,
        reglages: Mapping[str, Any] | Callable[[], Mapping[str, Any]],
        *,
        profil: Callable[[], str | None] | None = None,
        environ: Mapping[str, str] | None = None,
        ecrire_flux: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self._reglages = reglages
        self._profil = profil
        self._environ: Any = _environ_du_processus() if environ is None else environ
        self._ecrire_flux = ecrire_flux

    def pre_tool_call(self, **charge: Any) -> dict[str, str] | None:
        """Le refus `{"action": "block", "message": ...}`, sinon None ; ne lève jamais."""
        outil = charge.get("tool_name")
        if not isinstance(outil, str):
            return None
        try:
            return self._juger(outil, charge)
        except Exception as e:  # noqa: BLE001 : un rappel ne lève jamais
            if outil in DEFAUTS["outils"]:
                return _bloc(f"erreur interne ({type(e).__name__})", panne=True)
            return None

    # -- le jugement

    def _lire_reglages(
        self,
    ) -> tuple[Any, dict[str, Any], list[str] | None, str | None]:
        """(réglages bruts, table lue, profils gardés, cause de panne) ; en panne, les défauts."""
        brut: Any = None
        try:
            brut = self._reglages() if callable(self._reglages) else self._reglages
            cfg = lire(brut)
            return brut, cfg, profils_de(brut, cfg), None
        except Exception as e:  # noqa: BLE001 : toute panne de réglage devient un refus de panne
            cause = str(e) or type(e).__name__
            return brut, copy.deepcopy(DEFAUTS), None, cause

    def _nom_du_profil(self) -> str | None:
        if self._profil is None:
            return None
        try:
            return _texte_plein(self._profil())
        except Exception:  # noqa: BLE001 : un profil illisible vaut un profil inconnu
            return None

    def _juger(self, outil: str, charge: Mapping[str, Any]) -> dict[str, str] | None:
        debut = time.monotonic()
        brut, cfg, profils, cause = self._lire_reglages()
        outils = DEFAUTS["outils"] if cause else cfg["outils"]
        if outil not in outils:
            return None
        nom = self._nom_du_profil()
        if cause is None and nom is not None and nom not in (profils or []):
            return None
        exceptions = DEFAUTS["exceptions"] if cause else cfg["exceptions"]
        try:
            self._verifier(outil, charge, brut, exceptions, cause)
        except _Refus as r:
            echeance = debut + float(cfg["delai_s"])
            self._noter(r, outil, nom, cfg["flux"], echeance)
            return _bloc(r.texte, panne=r.panne)
        return None

    def _verifier(
        self,
        outil: str,
        charge: Mapping[str, Any],
        brut: Any,
        exceptions: list[str],
        cause: str | None,
    ) -> None:
        """Lève `_Refus` si l'appel écrit sous la racine de Hermes, ou dans le doute."""
        valeur = None
        if isinstance(brut, Mapping) and isinstance(brut.get("chemins"), Mapping):
            valeur = brut["chemins"].get("hermes")
        racine = chemins.racine_reelle(valeur)
        if racine is None:
            raise _Refus(
                "la racine de Hermes ne se lit pas dans les réglages"
                + (f" ({cause})" if cause else ""),
                panne=True,
            )
        args = charge.get("args")
        trouves = chemins.chemins_ecrits(args if isinstance(args, Mapping) else {})
        if not trouves:
            raise _Refus(f"aucun chemin écrit lisible, refusé dans le doute ; {RELEVE}")
        for chemin in trouves:
            try:
                reel = chemins.resoudre(chemin, self._environ)
            except chemins.Doute as d:
                raise _Refus(f"{d}, refusé dans le doute ; {RELEVE}") from d
            if chemins.sous_la_racine(reel, racine, exceptions):
                if cause:
                    raise _Refus(cause, panne=True)
                raise _Refus(f"{outil} écrit sous la racine de Hermes ; {RELEVE}")

    # -- le flux

    def _noter(
        self,
        refus: _Refus,
        outil: str,
        profil: str | None,
        actif: bool,
        echeance: float,
    ) -> None:
        """Un événement par refus, sans valeur d'argument ; un échec ne change pas le verdict."""
        ecrire = self._ecrire_flux
        if ecrire is None or not actif:
            return
        evenement: dict[str, Any] = {
            "source": SOURCE,
            "type": IDENT,
            "statut": "panne" if refus.panne else "bloque",
            "outil": outil,
        }
        if profil:
            evenement["profil"] = profil
        try:
            _borner(lambda: ecrire(evenement), echeance)
        except Exception:  # noqa: BLE001
            return


def _bloc(texte: str, *, panne: bool) -> dict[str, str]:
    tete = TETE + (" en panne" if panne else "")
    return {"action": "block", "message": f"{tete} : {texte}"}


def _environ_du_processus() -> Mapping[str, str]:
    import os

    return os.environ

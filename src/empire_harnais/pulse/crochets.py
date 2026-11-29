"""Les crochets `post_auxiliary_call` et `post_gateway_admission` de Pulse (V2-3 ; EX-538, EX-539).

`post_auxiliary_call` : émis une fois par tentative d'un appel auxiliaire de modèle
(agent/auxiliary_hooks.py:22, :141-176 ; déclaré à hermes_cli/plugins.py:119-123). Sa charge ne
porte aucun coût : il se calcule par la table des prix de l'évaluateur. Sans `session_id`, l'appel
n'est pas dans `session_model_usage` : il vient du seul crochet (`hors_session`).

`post_gateway_admission` : émis une fois par message admis par la passerelle
(gateway/run_inbound_consumer.py:34-56 ; déclaré à hermes_cli/plugins.py:138). Un retour
`{"action": "handled"}` consommerait le message : ces crochets rendent toujours `None`.

Rien d'autre ne sort d'une charge que des champs du flux, sous une forme bornée : ni réponse, ni
texte d'erreur, ni adresse, ni identifiant de session, de tour ou de tâche, ni texte de message.
Le crochet est fail-open : une erreur ne remonte jamais.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from empire_harnais.evaluateur.cout import Table, charger_table, cout_appel
from empire_harnais.flux import contexte
from empire_harnais.flux import reglages as flux_rg
from empire_harnais.flux.ecrire import IDENTIFIANT, MODELE, ecrire
from empire_harnais.pulse.couts import reglage

SOURCE_AUXILIAIRE = "post_auxiliary_call"
SOURCE_ADMISSION = "post_gateway_admission"


def _identifiant(valeur: Any) -> str | None:
    if isinstance(valeur, str) and IDENTIFIANT.fullmatch(valeur):
        return valeur
    return None


def _modele(charge: Mapping[str, Any]) -> str | None:
    for cle in ("model", "response_model"):
        valeur = charge.get(cle)
        if isinstance(valeur, str) and MODELE.fullmatch(valeur):
            return valeur
    return None


def _jetons(usage: Any, cle: str) -> int | None:
    if not isinstance(usage, Mapping):
        return None
    valeur = usage.get(cle)
    if isinstance(valeur, int) and not isinstance(valeur, bool) and valeur >= 0:
        return valeur
    return None


def _duree_ms(valeur: Any) -> int | None:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    if valeur < 0 or valeur != valeur or valeur == float("inf"):
        return None
    return round(valeur * 1000)


def depuis_post_auxiliary_call(
    charge: Mapping[str, Any],
    reglages: dict[str, Any] | None,
    table: Table | None = None,
) -> dict[str, Any]:
    """L'événement du flux d'un appel auxiliaire (V23-5). `table=None` : celle du module."""
    if charge.get("error"):
        statut = "erreur"
    elif charge.get("session_id"):
        statut = "session"
    else:
        statut = "hors_session"
    modele = _modele(charge)
    usage = charge.get("usage")
    champs = {
        "outil": _identifiant(charge.get("aux_task")),
        "modele": modele,
        "fournisseur": _identifiant(charge.get("provider")),
        "tokens_entree": _jetons(usage, "prompt_tokens"),
        "tokens_sortie": _jetons(usage, "output_tokens"),
        "duree_ms": _duree_ms(charge.get("api_duration")),
        "cout_usd": cout_appel(usage=usage, modele=modele, table=table),
    }
    return {
        "type": "appel_auxiliaire",
        "source": SOURCE_AUXILIAIRE,
        "statut": statut,
        **{k: v for k, v in champs.items() if v is not None},
    }


def depuis_post_gateway_admission(
    charge: Mapping[str, Any], reglages: dict[str, Any] | None
) -> dict[str, Any]:
    """L'événement du flux d'une admission (V23-6) : jamais le texte ni les identifiants."""
    evenement = {"type": "admission", "statut": "admis", "source": SOURCE_ADMISSION}
    plateforme = _identifiant(charge.get("platform"))
    if plateforme is not None:
        evenement["outil"] = plateforme
    return evenement


class Crochets:
    """Les deux crochets branchés au plugin : même `profil_defaut` et même table des prix que
    l'observateur du flux. `reglages=None` n'écrit rien."""

    def __init__(
        self,
        reglages: dict[str, Any] | None,
        *,
        profil_defaut: str | None = None,
        prix: Table | str | os.PathLike | None = None,
    ) -> None:
        self.reglages = reglages
        self.profil_defaut = profil_defaut
        self._prix = prix
        self._table: Table | None = None

    def _table_des_prix(self) -> Table:
        if self._table is None:
            if isinstance(self._prix, Table):
                self._table = self._prix
            else:
                try:
                    self._table = charger_table(self._prix)
                except ValueError:
                    # une table illisible : tout coût reste inconnu, jamais zéro
                    self._table = Table("", MappingProxyType({}))
        return self._table

    def _actif(self, source: str) -> bool:
        if self.reglages is None:
            return False
        return source in reglage(self.reglages, "pulse.cout.sources")

    def _ecrire(self, evenement: dict[str, Any]) -> None:
        reglages = self.reglages or {}
        profil = contexte.profil(
            flux_rg.dossier_hermes(reglages), os.environ, self.profil_defaut
        )
        complet = dict(evenement)
        if profil:
            complet["profil"] = profil
        complet.update(contexte.carte_et_board())
        ecrire(complet, reglages)

    def post_auxiliary_call(self, **charge: Any) -> None:
        try:
            if not self._actif("auxiliaires"):
                return None
            evenement = depuis_post_auxiliary_call(
                charge, self.reglages, self._table_des_prix()
            )
            self._ecrire(evenement)
        except Exception:
            pass
        return None

    def post_gateway_admission(self, **charge: Any) -> None:
        try:
            if not self._actif("admissions"):
                return None
            self._ecrire(depuis_post_gateway_admission(charge, self.reglages))
        except Exception:
            pass
        return None


__all__ = [
    "Crochets",
    "depuis_post_auxiliary_call",
    "depuis_post_gateway_admission",
]

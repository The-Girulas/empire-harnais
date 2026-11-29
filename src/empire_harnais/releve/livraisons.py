"""Une plateforme coupée par le manifeste, et les routines qui livreraient encore sur elle (Q32,
[source privée] ; paquet C1 de J3, critère C1-3).

Le manifeste coupe une plateforme par `platforms.<p>.enabled: false`. Hermes n'active pas une
plateforme coupée ainsi, même avec un jeton dans l'environnement (gateway/config_env.py:84-109),
et `config.yaml` est sous le point de retour (defauts.yaml, `suivis`) : le retrait est réversible.
Aucun `.env` n'est lu ni écrit.

Une routine gardée ou modifiée (après ses `changements`), ou ajoutée, qui livre encore sur une
plateforme coupée, par `deliver` ou `failure_deliver`, est refusée à la préparation : sa
livraison partirait vers une plateforme éteinte. Une valeur de livraison est une liste de jetons
séparés par des virgules, chacun `plateforme` ou `plateforme:cible`
(website/docs/user-guide/features/cron.md:583-604) ; `local` et `all` ne nomment aucune
plateforme. `origin` nomme la plateforme d'origine de la routine, quand son `origin` en porte
une : Hermes y envoie la livraison (cron/scheduler_delivery.py:610-617, `_resolve_origin` :70-87).
Sans origine, Hermes se replie sur un canal d'accueil (:618-627) : ce repli n'est pas jugé ici.
Une routine mise en pause ou supprimée passe.
"""

from __future__ import annotations

from typing import Any

from empire_harnais.releve.cles_hermes import a_plat
from empire_harnais.releve.manifeste import Manifeste

CHAMPS = ("deliver", "failure_deliver")
RESTENT = ("garder", "modifier")
ORIGINE = "origin"


def _faux(valeur: Any) -> bool:
    """Faux comme Hermes le lit : le booléen, ou le texte « false » (hermes_cli/config.py:3207-3241)."""
    return valeur is False or (
        isinstance(valeur, str) and valeur.strip().lower() == "false"
    )


def coupees(reglages: dict[str, Any]) -> set[str]:
    """Les plateformes que les réglages du manifeste coupent (`platforms.<p>.enabled: false`)."""
    sortie = set()
    for cle, valeur in a_plat(reglages).items():
        parties = cle.split(".")
        if len(parties) == 3 and parties[0] == "platforms" and parties[2] == "enabled":
            if _faux(valeur):
                sortie.add(parties[1].lower())
    return sortie


def plateformes(livraison: Any) -> set[str]:
    """Les plateformes qu'une valeur de livraison nomme (une par jeton, sans sa cible)."""
    if not livraison:
        return set()
    jetons = livraison if isinstance(livraison, list) else str(livraison).split(",")
    return {
        str(j).strip().split(":", 1)[0].strip().lower()
        for j in jetons
        if str(j).strip()
    }


def plateforme_d_origine(champs: dict[str, Any]) -> str | None:
    """La plateforme que nomme `origin` d'une routine, en minuscules ; None sans elle. Hermes ne
    retient qu'une table qui porte `platform` (cron/scheduler_delivery.py:79-80) ; la relève la
    juge dès que `platform` y est, par prudence."""
    origine = champs.get(ORIGINE)
    if not isinstance(origine, dict):
        return None
    nom = str(origine.get("platform") or "").strip().lower()
    return nom or None


def plateformes_livrees(champs: dict[str, Any], champ: str) -> set[str]:
    """Les plateformes sur lesquelles la routine livre par ce champ : les jetons nommés, et la
    plateforme d'origine pour le jeton `origin`."""
    noms = plateformes(champs.get(champ))
    if ORIGINE in noms:
        noms.discard(ORIGINE)
        origine = plateforme_d_origine(champs)
        if origine:
            noms.add(origine)
    return noms


def _routines(
    m: Manifeste, jobs: list[dict[str, Any]]
) -> list[tuple[str, dict[str, Any]]]:
    """(nom, champs après la relève) de chaque routine qui reste ou s'ajoute."""
    par_id = {j.get("id"): j for j in jobs}
    sortie = []
    for d in m.routines:
        if d.decision in RESTENT and d.id in par_id:
            sortie.append((f"la routine {d.id}", {**par_id[d.id], **d.changements}))
        elif d.decision == "ajouter":
            sortie.append((f"l'ajout {d.ajout.get('nom')}", d.ajout))
    return sortie


def refus(m: Manifeste, jobs: list[dict[str, Any]]) -> list[str]:
    """Une ligne par routine et par plateforme coupée sur laquelle elle livre encore."""
    coupe = coupees(m.reglages)
    if not coupe:
        return []
    lignes = []
    for nom, champs in _routines(m, jobs):
        for champ in CHAMPS:
            directes = plateformes(champs.get(champ))
            for p in sorted(plateformes_livrees(champs, champ) & coupe):
                par = champ if p in directes else f"{champ} : origin, née sur {p}"
                lignes.append(
                    f"routines : {nom} livre encore sur {p} ({par}), plateforme que le "
                    f"manifeste coupe (platforms.{p}.enabled: false) ; la modifier vers une "
                    "autre livraison, ou la mettre en pause"
                )
    return lignes

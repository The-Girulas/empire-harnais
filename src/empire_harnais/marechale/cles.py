"""Les clés d'empire.yaml que lit la Maréchale, par leur nom pointé entier.

Le rendu de la SOUL les exige toutes : aucune n'a de valeur par défaut dans ce module. Une clé
absente des réglages chargés, ou nulle, est nommée comme manque ; seule `boards.campagne` admet
`null` (aucune campagne en cours).
"""

from __future__ import annotations

from typing import Any

from empire_harnais import config

CAMPAGNE = "boards.campagne"
PAGES = "organisation.contexte_soul_pages"
NOYAU = "organisation.outils_noyau"
PLAFOND = "organisation.outils_permanents_max"
SALONS = "organisation.salons"
RESUME = "organisation.resume_soldat_tokens"
SYNTHESE = "organisation.sorties_synthese"
SEUIL = "organisation.marechale_seuil"
ALERTES_DISCORD = "alertes.discord"
ALERTES_BRIEFING = "alertes.briefing"
ALERTES_REGISTRE = "alertes.registre"

# Les onze clés que le rendu exige, dans l'ordre de docs/marechale.md ;
# `modeles.carte_sensible` n'en est plus (D-7 : la revue adverse avant le go).
CLES_DU_RENDU = (
    PAGES,
    NOYAU,
    PLAFOND,
    CAMPAGNE,
    SALONS,
    RESUME,
    SYNTHESE,
    SEUIL,
    ALERTES_DISCORD,
    ALERTES_BRIEFING,
    ALERTES_REGISTRE,
)
# Les quatre clés que `verifier` lit pour juger une SOUL.
CLES_DE_LA_VERIFICATION = (PAGES, NOYAU, PLAFOND, SEUIL)
# Les feuilles des clés en table, que le rendu écrit.
FEUILLES = {
    SALONS: ("bots.min", "bots.max", "tours_max"),
    RESUME: ("min", "max"),
    SYNTHESE: ("lignes", "pointeur"),
}

_ABSENTE = object()


def lire(
    reglages: dict[str, Any], cles: tuple[str, ...]
) -> tuple[dict[str, Any], list[str]]:
    """Les valeurs de ces clés, et la liste des manques, un message par clé pointée."""
    valeurs: dict[str, Any] = {}
    manques: list[str] = []
    for cle in cles:
        valeur = config.valeur(reglages, cle, _ABSENTE)
        if valeur is _ABSENTE:
            manques.append(f"clé absente des réglages : {cle}")
        elif valeur is None and cle != CAMPAGNE:
            manques.append(f"clé sans valeur (null), le rendu en exige une : {cle}")
        else:
            valeurs[cle] = valeur
            manques += _feuilles_manquantes(cle, valeur)
    return valeurs, manques


def _feuilles_manquantes(cle: str, valeur: Any) -> list[str]:
    manques = []
    for feuille in FEUILLES.get(cle, ()):
        if config.valeur(valeur, feuille, None) is None:
            manques.append(f"clé absente ou nulle des réglages : {cle}.{feuille}")
    return manques

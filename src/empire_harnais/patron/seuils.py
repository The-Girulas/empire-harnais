"""Les seuils d'obligation de la boîte à outils (EX-057, EX-326).

Un seuil se lit contre le contexte d'une sortie : niveau, palier, régimes,
déclencheurs, mode de crise, intensité de contrôle.
"""

from __future__ import annotations

from typing import Any

NIVEAUX = ("eclair", "quete", "operation", "campagne")
PALIERS = ("D0", "D1", "D2", "D3")

# Seuil « sur déclencheur » : le déclencheur qui le rend obligatoire.
DECLENCHEURS = {
    "toute_reprise": "reprise",
    "declencheur": "ecart",
    "chaque_jalon": "jalon",
    "tout_changement_doctrine": "changement_doctrine",
    "par_panne_connue": "panne_connue",
    "livrables_versionnes": "livrable_versionne",
}

# Seuil de régime : le régime qui le rend obligatoire.
REGIMES = {
    "recherche": "recherche",
    "variante_recherche": "recherche",
    "long_cours": "long_cours",
    "decision_personnelle": "vie",
}

# Toujours obligatoire là où l'outil sert (toute revue = toute étape 10).
TOUJOURS = {"toujours", "toute_revue"}

# Seuils qui demandent un jugement : jamais exigés par un script. On les rend
# obligatoires en écrivant un seuil franc dans empire.yaml.
NON_EXIGES = {"au_besoin", "par_domaine", "operation_si_tranche"}

AUTRES = {
    "au_dela_eclair",
    "toute_decision",
    "tout_incident",
    "toute_crise",
    "decision_personnelle_D2",
    "selon_intensite",
}


def contexte(sortie: dict[str, Any]) -> dict[str, Any]:
    """Le contexte qui règle les seuils, tiré d'une sortie (absent veut dire inactif)."""

    def ensemble(cle: str) -> set[str]:
        v = sortie.get(cle) or []
        return {str(x) for x in v} if isinstance(v, list) else set()

    def entier(cle: str) -> int | None:
        v = sortie.get(cle)
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    palier = sortie.get("palier")
    return {
        "niveau": sortie.get("niveau") if sortie.get("niveau") in NIVEAUX else None,
        "palier": palier if palier in PALIERS else None,
        "regimes": ensemble("regimes"),
        "declencheurs": ensemble("declencheurs"),
        "mode_crise": entier("mode_crise"),
        "intensite_controle": entier("intensite_controle"),
    }


def connu(seuil: Any) -> bool:
    """Le seuil est-il compris par ce module ?"""
    if isinstance(seuil, list):
        return bool(seuil) and all(connu(s) for s in seuil)
    if not isinstance(seuil, str):
        return False
    return (
        seuil in NIVEAUX
        or seuil in PALIERS
        or seuil in DECLENCHEURS
        or seuil in REGIMES
        or seuil in TOUJOURS
        or seuil in NON_EXIGES
        or seuil in AUTRES
        or (seuil.startswith("mode_") and seuil[5:].isdigit())
    )


def _rang(valeur: str | None, ordre: tuple[str, ...]) -> int:
    return ordre.index(valeur) if valeur in ordre else -1


def atteint(seuil: Any, ctx: dict[str, Any]) -> bool:
    """Le seuil est-il atteint dans ce contexte ? Un seuil inconnu lève ValueError."""
    if not connu(seuil):
        raise ValueError(f"seuil inconnu : {seuil}")
    if isinstance(seuil, list):
        return any(atteint(s, ctx) for s in seuil)
    mode = ctx["mode_crise"] if ctx["mode_crise"] is not None else 0
    if seuil in NIVEAUX:
        return _rang(ctx["niveau"], NIVEAUX) >= NIVEAUX.index(seuil)
    if seuil in PALIERS:
        return _rang(ctx["palier"], PALIERS) >= PALIERS.index(seuil)
    if seuil in TOUJOURS:
        return True
    if seuil in NON_EXIGES:
        return False
    if seuil in DECLENCHEURS:
        return DECLENCHEURS[seuil] in ctx["declencheurs"]
    if seuil in REGIMES:
        return REGIMES[seuil] in ctx["regimes"]
    if seuil.startswith("mode_"):
        return mode >= int(seuil[5:])
    return _autre(seuil, ctx, mode)


def _autre(seuil: str, ctx: dict[str, Any], mode: int) -> bool:
    if seuil == "au_dela_eclair":
        return _rang(ctx["niveau"], NIVEAUX) > 0
    if seuil == "toute_decision":
        return ctx["palier"] is not None
    if seuil in ("tout_incident", "toute_crise"):
        return mode >= 1
    if seuil == "decision_personnelle_D2":
        return "vie" in ctx["regimes"] and _rang(ctx["palier"], PALIERS) >= 2
    return (ctx["intensite_controle"] or 0) >= 1  # selon_intensite


def regime_actif(regime: str | None, ctx: dict[str, Any]) -> bool:
    """Un outil propre à un régime ne compte que dans ce régime (la crise : mode 1 ou plus)."""
    if not regime:
        return True
    if regime == "crise" and (ctx["mode_crise"] or 0) >= 1:
        return True
    return regime in ctx["regimes"]


def ecrire(seuil: Any) -> str:
    """Un seuil lisible : `operation ou D2`."""
    return " ou ".join(str(s) for s in seuil) if isinstance(seuil, list) else str(seuil)

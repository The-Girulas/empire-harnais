"""A3-5 et A3-10 · Le plan de revue complète et adverse ; la famille du Contrôleur.

La famille d'un modèle est le préfixe de son identifiant avant la première barre oblique.
`modeles.controleur` d'une autre famille que `modeles.executants` ([source privée]) ; nul, il est
« non choisi », car le choix du modèle est reporté. Le module ne choisit aucun modèle.

Le plan d'une carte d'intensité 2 ou 3 : des entrées (relecteur, couches, axe ou rôle), ou le
statut `humain_requis` et sa raison. Les couches 4 et 5 sont hors périmètre ([source privée]).

- intensité 3, couche 3 active : `controle.adverse.relecteurs_min` entrées adverses, d'une autre
  famille que les exécutants si `controle.adverse.autres_familles` ;
- sinon, genre `code` : une entrée par axe ; genre `livrable_client` : une entrée par rôle ;
  sans genre : une entrée, `profils.controleur`.

Aucune entrée ne nomme l'auteur de la carte.
"""

from __future__ import annotations

from typing import Any

from ._commun import RefusControle, reglage
from .verdict import ECARTS, HUMAIN_REQUIS, PASSE, lot_du_verdict

NON_CHOISI = "non choisi"
COUCHES_PERIMETRE = (1, 2, 3)
COUCHE_ADVERSE = 3
CODE, LIVRABLE_CLIENT = "code", "livrable_client"
ADVERSE = "adverse"


# ---------------------------------------------------------------- A3-10, la famille


def famille(modele: str) -> str:
    """Le préfixe de l'identifiant avant la première barre oblique."""
    if not isinstance(modele, str) or "/" not in modele or not modele.split("/", 1)[0]:
        raise RefusControle(f"modèle « {modele} » : un identifiant famille/nom attendu")
    return modele.split("/", 1)[0]


def _familles_executants(reglages: dict[str, Any]) -> set[str]:
    executants = reglage(reglages, "modeles.executants")
    if executants is None:
        return set()
    liste = executants if isinstance(executants, list) else [executants]
    try:
        return {famille(x) for x in liste}
    except RefusControle as refus:
        raise RefusControle(f"modeles.executants : {refus}") from None


def _famille_admise(nom: str, modele: Any, interdites: set[str]) -> str:
    if modele is None:
        return NON_CHOISI
    try:
        sienne = famille(modele)
    except RefusControle as refus:
        raise RefusControle(f"{nom} : {refus}") from None
    if sienne in interdites:
        raise RefusControle(
            f"{nom} = {modele} : famille {sienne}, celle des exécutants (modeles.executants) ; "
            "une autre famille attendue ([source privée])"
        )
    return sienne


def verifier_familles(reglages: dict[str, Any]) -> dict[str, str]:
    """La famille du Contrôleur et du juge du goal mode, ou « non choisi » ; un refus nommé."""
    interdites = _familles_executants(reglages)
    controleur = _famille_admise(
        "modeles.controleur", reglage(reglages, "modeles.controleur"), interdites
    )
    juge = reglage(reglages, "modeles.juge_goal")
    if juge == "controleur":
        return {"controleur": controleur, "juge_goal": controleur}
    return {
        "controleur": controleur,
        "juge_goal": _famille_admise("modeles.juge_goal", juge, interdites),
    }


# ---------------------------------------------------------------- A3-5, le plan


def couches_actives(reglages: dict[str, Any]) -> list[int]:
    """`controle.couches_actives`, dont les couches 4 et 5 sont refusées, nommées."""
    couches = reglage(reglages, "controle.couches_actives")
    hors = [c for c in couches if c not in COUCHES_PERIMETRE]
    if hors:
        raise RefusControle(
            f"couche {', '.join(map(str, hors))} de controle.couches_actives refusée : "
            "les couches 4 et 5 sont hors périmètre ([source privée])"
        )
    return sorted(set(couches))


def _humain(intensite: int, raison: str) -> dict[str, Any]:
    return {
        "intensite": intensite,
        "statut": HUMAIN_REQUIS,
        "raison": raison,
        "entrees": [],
    }


def plan_revue(
    intensite: int,
    reglages: dict[str, Any],
    relecteurs: list[dict[str, Any]],
    *,
    auteur: str,
    genre: str | None = None,
) -> dict[str, Any]:
    """Le plan de revue d'une carte d'intensité 2 ou 3 ; `relecteurs` : {profil, modele}."""
    couches = couches_actives(reglages)
    if intensite not in (2, 3):
        raise RefusControle(
            f"intensité {intensite} : le plan de revue vaut pour 2 ou 3, "
            "0 et 1 passent par l'échantillon"
        )
    controleur = reglage(reglages, "profils.controleur")
    dispo = [r for r in relecteurs if r.get("profil") and r["profil"] != auteur]
    dispo.sort(key=lambda r: r["profil"] != controleur)
    if intensite == 3 and COUCHE_ADVERSE in couches:
        return _plan_adverse(couches, reglages, dispo)
    base = [c for c in couches if c != COUCHE_ADVERSE]
    if genre == CODE:
        nombre = reglage(reglages, "revue.relecteurs_code.nombre")
        axes = reglage(reglages, "revue.relecteurs_code.axes")
        champs = [{"axe": i % axes + 1} for i in range(nombre)]
    elif genre == LIVRABLE_CLIENT:
        nombre = reglage(reglages, "revue.relecteurs_livrables_clients.nombre")
        roles = reglage(reglages, "revue.relecteurs_livrables_clients.roles")
        champs = [{"role": roles[i % len(roles)]} for i in range(nombre)]
    elif genre is None:
        dispo = [r for r in dispo if r["profil"] == controleur]
        champs = [{}]
    else:
        raise RefusControle(f"genre « {genre} » : {CODE} ou {LIVRABLE_CLIENT} attendu")
    if not dispo:
        return _humain(intensite, f"0 sur {len(champs)} relecteurs disponibles")
    entrees = [
        {"relecteur": dispo[i % len(dispo)]["profil"], "couches": base, **extra}
        for i, extra in enumerate(champs)
    ]
    return {"intensite": intensite, "entrees": entrees}


def _plan_adverse(
    couches: list[int], reglages: dict[str, Any], dispo: list[dict[str, Any]]
) -> dict[str, Any]:
    nombre = reglage(reglages, "controle.adverse.relecteurs_min")
    if reglage(reglages, "controle.adverse.autres_familles"):
        interdites = _familles_executants(reglages)
        dispo = [r for r in dispo if _autre_famille(r.get("modele"), interdites)]
    if len(dispo) < nombre:
        return _humain(
            3,
            f"{len(dispo)} sur {nombre} relecteurs adverses disponibles "
            "(controle.adverse.relecteurs_min)",
        )
    entrees = [
        {"relecteur": r["profil"], "couches": couches, "role": ADVERSE}
        for r in dispo[:nombre]
    ]
    return {"intensite": 3, "entrees": entrees}


def _autre_famille(modele: Any, interdites: set[str]) -> bool:
    try:
        return famille(modele) not in interdites
    except RefusControle:
        return False  # famille inconnue : rien ne prouve qu'elle est autre


def consolider(
    verdicts: list[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    genre: str | None = None,
) -> dict[str, Any]:
    """Le verdict consolidé `statut` et `constats` des relecteurs d'une carte."""
    if not verdicts:
        raise RefusControle("verdicts : au moins un verdict à consolider")
    for verdict in verdicts:
        lot_du_verdict(verdict, reglages)
    statuts = [v.get("statut") for v in verdicts]
    if ECARTS in statuts:
        statut = ECARTS
    elif all(s == PASSE for s in statuts):
        statut = PASSE
    else:
        statut = HUMAIN_REQUIS
    if (
        genre == LIVRABLE_CLIENT
        and statut == PASSE
        and reglage(reglages, "revue.relecteurs_livrables_clients.fait_par_humain")
    ):
        statut = HUMAIN_REQUIS  # EX-338 : seul un humain marque « fait »
    separes = genre == CODE and not reglage(reglages, "revue.relecteurs_code.fusion")
    if separes:
        constats: list[Any] = [list(v["constats"]) for v in verdicts]
    else:
        constats = [c for v in verdicts for c in v["constats"]]
    return {"statut": statut, "constats": constats}

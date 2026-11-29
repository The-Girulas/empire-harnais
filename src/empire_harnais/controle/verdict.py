"""A3-8 · La grille de constats et le verdict ; la conversion vers l'étape 10 du patron (C10).

Un verdict porte `statut`, dans `revue.statuts`, et `constats`. Chaque constat porte
`severite`, dans `revue.severites`, et `constat`, `preuve` et `cause`, non vides : précis,
prouvable, causé par ce travail, gradué ([source privée]). « Aucun constat » est valide.

Le lot : `passe` donne un lot accepté, `ecarts` un lot refusé, `humain_requis` aucun lot.
`revue.verdict_global` faux : un verdict sans statut est accepté, et ne compte aucun lot.

Arbitrage C10 : la grille reste celle du Contrôleur ; `vers_etape_10` rend la forme de la sortie
de l'étape 10 (`patron/contrats.yaml`, étape 10) : `passe` donne `accepte` ; `ecarts` avec un
P0 ou un P1 donne `refuse` ; P0 en `bloquant`, P1 en `majeur`, P2 et P3 en `mineur`.
"""

from __future__ import annotations

from typing import Any

from ._commun import RefusControle, reglage

PASSE, ECARTS, HUMAIN_REQUIS = "passe", "ecarts", "humain_requis"
LOT_DU_STATUT = {PASSE: "accepte", ECARTS: "refuse"}
CHAMPS_DU_CONSTAT = ("constat", "preuve", "cause")
GRAVITES = {"P0": "bloquant", "P1": "majeur", "P2": "mineur", "P3": "mineur"}
GRAVES = ("P0", "P1")


def lot_du_verdict(verdict: dict[str, Any], reglages: dict[str, Any]) -> str | None:
    """Valide le verdict et rend son lot : "accepte", "refuse", ou None (aucun lot)."""
    if not isinstance(verdict, dict):
        raise RefusControle("verdict : une table attendue (statut, constats)")
    statuts = reglage(reglages, "revue.statuts")
    _verifier_constats(verdict, reglage(reglages, "revue.severites"))
    statut = verdict.get("statut")
    if statut is None:
        if reglage(reglages, "revue.verdict_global"):
            raise RefusControle(
                f"statut absent : un de {', '.join(statuts)} attendu (revue.verdict_global vrai)"
            )
        return None
    if statut not in statuts:
        raise RefusControle(
            f"statut « {statut} » : un de {', '.join(statuts)} attendu (revue.statuts)"
        )
    return LOT_DU_STATUT.get(statut)


def _verifier_constats(verdict: dict[str, Any], severites: list[str]) -> None:
    constats = verdict.get("constats")
    if not isinstance(constats, list):
        raise RefusControle("constats : une liste attendue, vide si aucun constat")
    for i, constat in enumerate(constats):
        if not isinstance(constat, dict):
            raise RefusControle(
                f"constats[{i}] : une table attendue (severite, constat, preuve, cause)"
            )
        if constat.get("severite") not in severites:
            raise RefusControle(
                f"constats[{i}].severite « {constat.get('severite')} » : une de "
                f"{', '.join(severites)} attendue (revue.severites)"
            )
        for champ in CHAMPS_DU_CONSTAT:
            texte = constat.get(champ)
            if not isinstance(texte, str) or not texte.strip():
                raise RefusControle(
                    f"constats[{i}].{champ} vide : un texte non vide attendu "
                    "(précis, prouvable, causé par ce travail)"
                )


def vers_etape_10(
    verdict: dict[str, Any],
    reglages: dict[str, Any],
    *,
    auteur: str,
    verificateur: str,
    intensite_controle: int,
    intensite_appliquee: int | None = None,
) -> dict[str, Any]:
    """Le verdict du Contrôleur à la forme de la sortie de l'étape 10 du patron (C10)."""
    lot_du_verdict(verdict, reglages)
    statut = verdict.get("statut")
    if statut not in (PASSE, ECARTS):
        raise RefusControle(
            f"statut « {statut} » : aucun verdict de l'étape 10, un humain tranche"
        )
    if auteur == verificateur:
        raise RefusControle("verificateur : un autre que l'auteur attendu")
    constats = []
    for i, constat in enumerate(verdict["constats"]):
        gravite = GRAVITES.get(constat["severite"])
        if gravite is None:
            raise RefusControle(
                f"constats[{i}].severite « {constat['severite']} » : sans gravité de "
                f"l'étape 10 ({', '.join(GRAVITES)} attendu)"
            )
        constats.append(
            {
                "constat": constat["constat"],
                "gravite": gravite,
                "preuve": constat["preuve"],
            }
        )
    graves = [c for c in verdict["constats"] if c["severite"] in GRAVES]
    if statut == PASSE and graves:
        raise RefusControle(
            "statut passe avec un constat P0 ou P1 : verdict incohérent"
        )
    return {
        "auteur": auteur,
        "verificateur": verificateur,
        "verdict": "refuse" if graves else "accepte",
        "intensite_controle": intensite_controle,
        "intensite_appliquee": intensite_controle
        if intensite_appliquee is None
        else intensite_appliquee,
        "preuves_rejouees": list(verdict.get("preuves_rejouees", [])),
        "cas_limites": list(verdict.get("cas_limites", [])),
        "bonne_question": verdict.get("bonne_question", ""),
        "constats": constats,
    }

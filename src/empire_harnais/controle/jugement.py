"""V2-4 · V24-7 et V24-8 : le rejeu vient du paquet (PI-10, K3) ; la grille du jugé (R36, I-5).

Le Contrôleur ne rejoue rien lui-même : son profil coupe `terminal` et `file`. Les rejeux, et
l'audit déterministe, viennent du paquet qu'une porte a complété (`completer_paquet`) ;
`trancher` rend le statut final. Sans rejeu complet, ou avec un rejeu cité absent, un humain
tranche. `skills_de_la_revue` donne les skills de la carte de revue d'un général jugé.
"""

from __future__ import annotations

import copy
from typing import Any

from ._commun import RefusControle, reglage
from .pieces import GRILLE
from .verdict import ECARTS, HUMAIN_REQUIS, LOT_DU_STATUT, PASSE, lot_du_verdict

PREFIXE_GRILLE = "grille-"


def _blancs(texte: str) -> str:
    return " ".join(texte.split())


def _commande(rejeu: Any) -> str | None:
    commande = rejeu.get("commande") if isinstance(rejeu, dict) else None
    return commande if isinstance(commande, str) and commande.strip() else None


def _complet(rejeu: Any) -> bool:
    code = rejeu.get("code") if isinstance(rejeu, dict) else None
    return (
        _commande(rejeu) is not None
        and isinstance(code, int)
        and not isinstance(code, bool)
        and isinstance(rejeu.get("sortie"), str)
    )


def completer_paquet(
    paquet: dict[str, Any],
    *,
    rejeux: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    harnais: dict[str, Any],
) -> dict[str, Any]:
    """Une copie du paquet avec `rejeux`, `audit` et `harnais` ; l'original ne change pas."""
    if not isinstance(paquet, dict):
        raise RefusControle("paquet : une table attendue")
    for i, rejeu in enumerate(rejeux):
        if _commande(rejeu) is None:
            raise RefusControle(f"rejeux[{i}].commande : un texte non vide attendu")
    complet = copy.deepcopy(paquet)
    complet["rejeux"] = copy.deepcopy(list(rejeux))
    complet["audit"] = copy.deepcopy(list(audit))
    complet["harnais"] = copy.deepcopy(harnais)
    return complet


def _liste(paquet: dict[str, Any], champ: str) -> list[Any]:
    valeur = paquet.get(champ, [])
    if not isinstance(valeur, list):
        raise RefusControle(f"paquet.{champ} : une liste attendue")
    return valeur


def _sortie(
    statut: str | None,
    constats: list[Any],
    raison: str,
    harnais: dict[str, Any],
) -> dict[str, Any]:
    return {
        "statut": statut,
        "constats": constats,
        "raison": raison,
        "lot": LOT_DU_STATUT.get(statut) if statut else None,
        "harnais_commit": harnais["harnais_commit"],
        "modele_juge": harnais["modele_juge"],
    }


def trancher(
    verdict: dict[str, Any], paquet: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    """Le statut final d'un verdict contre le paquet complété ; ni l'un ni l'autre ne change."""
    lot_du_verdict(verdict, reglages)
    harnais = paquet.get("harnais") if isinstance(paquet, dict) else None
    if not isinstance(harnais, dict):
        raise RefusControle(
            "paquet.harnais absent : le commit et le juge, un rapport attendu"
        )
    for champ in ("harnais_commit", "modele_juge"):
        if not isinstance(harnais.get(champ), str) or not harnais[champ]:
            raise RefusControle(f"paquet.harnais.{champ} : un texte non vide attendu")
    harnais = copy.deepcopy(harnais)
    rejeux = _liste(paquet, "rejeux")
    audit = _liste(paquet, "audit")
    constats = copy.deepcopy(verdict["constats"])
    statut = verdict.get("statut")
    if audit:
        constats += copy.deepcopy(audit)
        lot_du_verdict({"statut": ECARTS, "constats": constats}, reglages)
        raison = (
            f"l'audit déterministe rend {len(audit)} constat(s) : il garde sur le juge"
        )
        return _sortie(ECARTS, constats, raison, harnais)
    citees = verdict.get("preuves_rejouees", [])
    for commande in citees if isinstance(citees, list) else []:
        voulue = _blancs(commande) if isinstance(commande, str) else None
        trouves = [
            r for r in rejeux if _commande(r) and _blancs(r["commande"]) == voulue
        ]
        if not any(isinstance(r.get("sortie"), str) for r in trouves):
            raison = (
                f"la commande « {commande} » est citée comme rejouée, le paquet n'en porte "
                "aucun rejeu avec sa sortie : un humain tranche"
            )
            return _sortie(HUMAIN_REQUIS, constats, raison, harnais)
    if statut == PASSE and not any(_complet(r) for r in rejeux):
        raison = "passe sans aucun rejeu complet (commande, code, sortie) au paquet : un humain tranche"
        return _sortie(HUMAIN_REQUIS, constats, raison, harnais)
    return _sortie(statut, constats, f"le statut du juge, {statut}, tenu", harnais)


def skills_de_la_revue(reglages: dict[str, Any], general: str | None) -> list[str]:
    """La grille commune, les skills de `profils.controleur_skills` hors grilles, puis
    `grille-<general>` s'il y est posé ; jamais la grille d'un autre général."""
    posees = reglage(reglages, "profils.controleur_skills")
    rendu = [GRILLE, *[n for n in posees if not n.startswith(PREFIXE_GRILLE)]]
    propre = f"{PREFIXE_GRILLE}{general}"
    if general is not None and propre in posees:
        rendu.append(propre)
    return rendu

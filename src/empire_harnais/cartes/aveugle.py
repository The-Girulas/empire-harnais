"""M3-3 et M3-4 · Le corps de la carte de R30 et son départage (`aveugle-corps`,
`aveugle-departage`).

Le corps est le paquet de `controle.aveugle.presenter`, chaque livrable étant le texte exact de
son fichier, avec les critères de `controle.selection_aveugle` et une consigne fixe. Il ne
porte aucun chemin ni nom de fichier : la correspondance des étiquettes va à son propre
fichier. Le départage lit les jugements d'une carte close (`metadata` de la dernière exécution
`completed`, puis `task.result`, puis `latest_summary`) et applique `controle.aveugle.departager`.
"""

from __future__ import annotations

import os
from typing import Any

from empire_harnais.controle._commun import motifs, premier_secret, reglage
from empire_harnais.controle.aveugle import EGAL, ETIQUETTES, departager, presenter

from .commun import (
    ErreurUsage,
    Refus,
    derniere_completee,
    lire_json,
    lire_texte,
    premier_porteur,
)

REPONSE = (
    "Juge les deux versions A et B contre la demande et les sources, critère par critère, dans "
    "l'ordre de criteres. Rends ton jugement par kanban_complete, dans metadata, sous la clé "
    "jugements : une table qui donne, pour chaque critère, la valeur A, B ou égal. Exemple : "
    '{"jugements": {"livraison": "A", "finition": "égal"}}. Ne cherche pas qui a écrit '
    "quelle version : seul le livrable compte."
)


def former_corps(
    demande: str,
    sources: list[str],
    versions: list[str],
    graine: int,
    reglages: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, int]]:
    """Le corps de la carte, et la correspondance étiquette vers indice de la version. Un
    secret dans un champ refuse tout, le champ nommé."""
    if len(versions) != 2:
        raise ErreurUsage(
            f"--version : exactement deux attendues, {len(versions)} données"
        )
    champ = premier_secret(
        {"demande": demande, "sources": sources, "versions": versions}, motifs(reglages)
    )
    if champ:
        raise Refus(
            f"{champ} : une valeur à forme de secret (secrets.motifs) ; rien d'écrit"
        )
    paquet, correspondance = presenter(
        demande, sources, [{"livrable": v} for v in versions], graine
    )
    corps = {
        "demande": paquet["demande"],
        "sources": paquet["sources"],
        "versions": paquet["versions"],
        "criteres": list(reglage(reglages, "controle.selection_aveugle")),
        "reponse": REPONSE,
    }
    return corps, correspondance


def lire_corps(args: Any) -> tuple[str, list[str], list[str]]:
    demande = lire_texte(args.demande, "--demande")
    sources = [lire_texte(s, "--source") for s in args.source or []]
    versions = [lire_texte(v, "--version") for v in args.version or []]
    return demande, sources, versions


def table_de_correspondance(
    chemins_versions: list[str], correspondance: dict[str, int], graine: int
) -> dict[str, Any]:
    table: dict[str, Any] = {
        etiquette: os.path.abspath(chemins_versions[indice])
        for etiquette, indice in correspondance.items()
    }
    return {**table, "graine": graine}


# ---------------------------------------------------------------- le départage


def jugements_de_la_carte(show: dict[str, Any]) -> dict[str, Any]:
    """Les jugements d'une carte close, du premier objet trouvé qui porte `jugements`."""
    tache = show.get("task")
    if not isinstance(tache, dict):
        raise ErreurUsage(
            "--show : la table task manque (hermes kanban show <id> --json)"
        )
    if tache.get("status") != "done":
        raise Refus(f"carte non close : statut {tache.get('status')!r}, done attendu")
    execution = derniere_completee(show.get("runs") or [])
    sources = (
        (execution or {}).get("metadata"),
        tache.get("result"),
        show.get("latest_summary"),
    )
    porteur = premier_porteur(sources, "jugements")
    if porteur is None:
        raise Refus(
            "jugements absents : ni metadata de la dernière exécution completed, ni "
            "task.result, ni latest_summary"
        )
    jugements = porteur["jugements"]
    if not isinstance(jugements, dict):
        raise Refus("jugements : une table critère vers A, B ou égal attendue")
    return jugements


def departage(
    show: dict[str, Any], correspondance: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    jugements = jugements_de_la_carte(show)
    gagnant = departager(jugements, reglages)
    return {
        "gagnant": gagnant,
        "version": None if gagnant == EGAL else correspondance[gagnant],
        "ordre": list(reglage(reglages, "controle.selection_aveugle")),
        "jugements": jugements,
    }


def lire_correspondance(chemin: str) -> dict[str, Any]:
    table = lire_json(chemin, "--correspondance")
    if not isinstance(table, dict) or not all(
        isinstance(table.get(e), str) and table[e] for e in ETIQUETTES
    ):
        raise ErreurUsage(
            "--correspondance : une table avec A et B (des chemins) attendue"
        )
    return table

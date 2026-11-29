"""Le graphe des cartes d'un playbook : cycles et ordre des dépendances.

Les cartes sont des tables qui portent `id` et `parents`. Les arêtes vont du parent à
l'enfant ; un parent inconnu est ignoré ici (valider le signale à part).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def parents_connus(carte: Mapping[str, Any], ids: Mapping[str, Any]) -> list[str]:
    """Les parents de la carte qui existent parmi `ids`, dans l'ordre du fichier."""
    brut = carte.get("parents") or []
    if not isinstance(brut, list):
        return []
    return [p for p in brut if isinstance(p, str) and p in ids]


def _enfants(index: Mapping[str, Mapping[str, Any]]) -> dict[str, list[str]]:
    enfants: dict[str, list[str]] = {cid: [] for cid in index}
    for cid, carte in index.items():
        for parent in parents_connus(carte, index):
            enfants[parent].append(cid)
    return enfants


def trouver_cycles(index: Mapping[str, Mapping[str, Any]]) -> list[list[str]]:
    """Les cycles trouvés, chacun commencé à sa carte la plus tôt dans le fichier."""
    rang = {cid: i for i, cid in enumerate(index)}
    enfants = _enfants(index)
    etat: dict[str, int] = {}
    cycles: list[list[str]] = []

    def visiter(noeud: str, pile: list[str]) -> None:
        etat[noeud] = 1
        pile.append(noeud)
        for enfant in enfants[noeud]:
            if etat.get(enfant) == 1:
                boucle = pile[pile.index(enfant) :]
                debut = min(range(len(boucle)), key=lambda i: rang[boucle[i]])
                boucle = boucle[debut:] + boucle[:debut]
                if boucle not in cycles:
                    cycles.append(boucle)
            elif enfant not in etat:
                visiter(enfant, pile)
        pile.pop()
        etat[noeud] = 2

    for noeud in index:
        if noeud not in etat:
            visiter(noeud, [])
    return cycles


def ordre_topologique(cartes: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Les cartes, chaque parent avant ses enfants ; à égalité, l'ordre du fichier.

    Suppose le graphe sans cycle (valider l'a vérifié) ; lève ValueError sinon.
    """
    index = {c["id"]: c for c in cartes}
    places: set[str] = set()
    ordre: list[Mapping[str, Any]] = []
    while len(ordre) < len(cartes):
        prete = next(
            (
                c
                for c in cartes
                if c["id"] not in places
                and all(p in places for p in parents_connus(c, index))
            ),
            None,
        )
        if prete is None:
            raise ValueError("cycle dans le graphe des cartes")
        places.add(prete["id"])
        ordre.append(prete)
    return ordre

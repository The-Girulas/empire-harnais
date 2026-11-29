"""Graphes de dépendances : arêtes pendantes et cycles."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def pendantes(aretes: Mapping[str, Sequence[str]]) -> list[tuple[str, str]]:
    """Les couples (nœud, dépendance) dont la dépendance n'est pas un nœud connu."""
    return [(n, d) for n, deps in aretes.items() for d in deps if d not in aretes]


def cycles(aretes: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """Un cycle par ensemble de nœuds bouclés, chacun écrit a → b → a.

    Parcours en profondeur itératif ; les arêtes pendantes sont ignorées.
    """
    couleur: dict[str, int] = {}  # 1 : en cours, 2 : fini
    trouves: list[list[str]] = []
    vus: set[frozenset[str]] = set()
    for depart in aretes:
        if couleur.get(depart):
            continue
        _parcourir(depart, aretes, couleur, trouves, vus)
    return trouves


def _parcourir(depart, aretes, couleur, trouves, vus) -> None:
    pile: list[tuple[str, int]] = [(depart, 0)]
    chemin: list[str] = [depart]
    couleur[depart] = 1
    while pile:
        noeud, i = pile[-1]
        suivants = [d for d in aretes.get(noeud, ()) if d in aretes]
        if i >= len(suivants):
            pile.pop()
            chemin.pop()
            couleur[noeud] = 2
            continue
        pile[-1] = (noeud, i + 1)
        cible = suivants[i]
        if couleur.get(cible) == 1:
            boucle = chemin[chemin.index(cible) :] + [cible]
            cle = frozenset(boucle)
            if cle not in vus:
                vus.add(cle)
                trouves.append(boucle)
        elif not couleur.get(cible):
            couleur[cible] = 1
            pile.append((cible, 0))
            chemin.append(cible)

"""La règle de la Maréchale jouée par la routine de suivi (V27-5, V27-6 ; arbitrage 16).

Avec `actes=True`, le suivi lit les coordinations du flux (`organisation.lire_coordinations`),
en tire les propositions (`organisation.propositions`) et joue, pour chacune, l'argv de
`organisation.commande_carte` : une carte `create` au premier board de production, assignée à
l'orchestrateur, sous la clé d'idempotence de la proposition. Le module `organisation` ne lance
rien ; c'est ici que l'argv part, par l'exécutant des actes de V2-6 (`actes.Jeu`). Un acte fait ne
se refait pas (sa clé `marechale:<cle>` reste en mémoire) ; un acte échoué se refait au passage
suivant, son alerte N2 une seule fois ; `enlisement.agir: false` le rend à blanc.
"""

from __future__ import annotations

from typing import Any

from empire_harnais.organisation import commande_carte, lire_coordinations, propositions

from .actes import Jeu, Prevu
from .enlisement import Executer, Passage

SORTE = "proposition_marechale"
NIVEAU = "N4"


def _texte(p: dict[str, Any]) -> str:
    return (
        f"Règle de la Maréchale : carte ouverte, {p['titre']} (domaine {p['domaine']}, "
        f"{p['compte']} cartes traitées à la main)"
    )


def agir(
    reglages: dict[str, Any],
    memoire: dict[str, Any] | None,
    *,
    source: str,
    executer: Executer | None = None,
) -> Passage:
    """Un passage : chaque proposition de la règle devient sa carte, une fois ; `source` est
    celle des alertes de la routine qui l'appelle."""
    jeu = Jeu(reglages, memoire, executer, source)
    for p in propositions(lire_coordinations(reglages), reglages):
        cle = f"marechale:{p['cle']}"
        if not jeu.a_faire(cle):
            continue
        argv = tuple(commande_carte(p, reglages))
        board = argv[argv.index("--board") + 1]
        jeu.jouer(Prevu(SORTE, board, "", "", cle, (argv,), NIVEAU, _texte(p)))
    return Passage(tuple(jeu.actes), tuple(jeu.alertes), jeu.memoire | jeu.sections())

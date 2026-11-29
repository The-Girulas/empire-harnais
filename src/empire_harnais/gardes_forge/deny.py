"""Les motifs `approvals.deny` des commandes de Hermes qui écrivent, et leur fusion avec ceux
déjà posés dans le `config.yaml` d'un profil.

Hermes compare chaque motif (`fnmatch`, sans casse) au texte entier de la commande et à chaque
commande exécutable qu'elle porte, nom de base du programme compris. Un motif `p s` couvre donc
`p s ...`, un motif `p * s` couvre les options posées avant la sous-commande (`-p a`,
`--reasoning high`). Résidu admis : `p -p a kanban comment t s`, aux mots nus, peut être bloqué ;
un binaire renommé ou un interpréteur ne l'est pas.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from .reglages import lire

PROGRAMME_DE_SECOURS = "hermes"


def _echapper(texte: str) -> str:
    """Rend littéraux les trois signes d'un motif `fnmatch`."""
    return "".join(f"[{c}]" if c in "*?[" else c for c in texte)


def _programme(reglages: Mapping[str, Any]) -> str:
    commandes = reglages.get("commandes")
    liste = commandes.get("hermes") if isinstance(commandes, Mapping) else None
    if isinstance(liste, list):
        nom = os.path.basename(_mot_du_programme(liste)).strip()
        if nom:
            return nom
    return PROGRAMME_DE_SECOURS


def motifs_deny(reglages: Any) -> list[str]:
    """Les motifs à poser sous `approvals.deny`, sans doublon, dans un ordre fixe.

    Lève `ReglageRefuse` si les réglages `gardes_forge` sont refusés.
    """
    cfg = lire(reglages)
    p = _echapper(_programme(reglages))
    motifs: list[str] = []
    for s in cfg["sous_commandes"]:
        motifs += [f"{p} {s}", f"{p} {s} *", f"{p} * {s}", f"{p} * {s} *"]
    return list(dict.fromkeys(motifs))


def _cle(motif: str) -> str:
    return motif.strip().lower()


def motifs_catastrophiques(reglages: Any) -> list[str]:
    """`gardes_forge.catastrophiques` : les motifs des commandes catastrophiques refusées à
    l'orchestratrice (arbitrage 6 de l'intégration de la vague 2), tels que posés.

    Lève `ReglageRefuse` si les réglages `gardes_forge` sont refusés.
    """
    return list(lire(reglages)["catastrophiques"])


def fusionner(existants: Any, motifs: list[str]) -> list[str]:
    """Les motifs déjà posés, tels quels et dans leur ordre, puis ceux de `motifs` qui n'y sont
    pas (sans casse, blancs des bords ôtés, comme Hermes les compare). `existants` nul vaut une
    liste vide.

    Lève `ValueError` si `existants` n'est pas une liste de textes.
    """
    if existants is None:
        existants = []
    if not isinstance(existants, list) or any(
        not isinstance(x, str) for x in existants
    ):
        raise ValueError("existants : une liste de textes attendue")
    vus = {_cle(x) for x in existants}
    sortie = list(existants)
    for motif in motifs:
        if _cle(motif) not in vus:
            vus.add(_cle(motif))
            sortie.append(motif)
    return sortie


def deny_fusionne(existants: Any, reglages: Any) -> list[str]:
    """Les motifs déjà posés, puis ceux de `motifs_deny` qui n'y sont pas (`fusionner`).

    Lève `ValueError` si `existants` n'est pas une liste de textes.
    """
    return fusionner(existants, motifs_deny(reglages))


def _affectation(mot: str) -> bool:
    """Un mot `NOM=valeur`, comme `env` et le shell les lisent."""
    nom, egal, _ = mot.partition("=")
    return bool(egal) and nom.isidentifier()


def _mot_du_programme(liste: list) -> str:
    """Le mot du programme : un `env` de tête, puis chaque mot `NOM=valeur`, sont
    sautés (H6) ; vide s'il n'en reste aucun."""
    mots = [m.strip() for m in liste if isinstance(m, str)]
    if mots and os.path.basename(mots[0]) == "env":
        mots = mots[1:]
    while mots and _affectation(mots[0]):
        mots = mots[1:]
    return mots[0] if mots else ""

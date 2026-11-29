"""controle-carte : le contrôle de complétude de la carte du brouillard (EX-060, EX-061).

Refuse une carte où une question est ouverte sans propriétaire, où une dépendance
pointe dans le vide, où il y a un cycle, où une facette imposée n'est pas couverte,
ou dont le brouillard n'est ni vide ni accepté. Vérifie aussi que chaque nœud se
ferme dans un état nommé et que l'exploration s'est arrêtée sur preuve.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from . import contrats, graphe
from .documents import ErreurDocument, lire_document
from .formes import est_vide, g, resoudre
from ..config import charger
from .reglages import lire


def verifier_carte(
    carte: Any,
    reglages: Any = None,
    facettes_sup: Iterable[str] = (),
    base: Path | None = None,
) -> list[str]:
    """Les manques d'une carte du brouillard ; vide si elle passe."""
    if reglages is None:
        reglages = charger()
    if not isinstance(carte, dict):
        return ["carte illisible : un dictionnaire YAML est attendu"]
    noeuds, manques = _noeuds(carte, base)
    manques = _destination(carte) + manques
    index, doublons = _index(noeuds)
    manques += doublons
    for ident, n in index.items():
        manques += _forme_noeud(ident, n, reglages)
    manques += _dependances(index)
    manques += _facettes(carte, index, reglages, facettes_sup)
    manques += _brouillard(carte)
    manques += _passes(carte, reglages)
    return manques


def controler_fichier(
    chemin: str | os.PathLike, reglages: Any = None, facettes_sup: Iterable[str] = ()
) -> list[str]:
    """Contrôle un fichier de carte (`.md` à frontmatter ou `.yaml`)."""
    p = Path(chemin).expanduser()
    return verifier_carte(lire_document(p), reglages, facettes_sup, base=p.parent)


def _destination(carte: dict) -> list[str]:
    if "destination" not in carte:
        return ["champ absent : destination"]
    return ["champ vide : destination"] if est_vide(carte["destination"]) else []


def _noeuds(carte: dict, base: Path | None) -> tuple[list, list[str]]:
    """Les nœuds de la carte, et ceux du dossier de tickets s'il est nommé."""
    noeuds = carte.get("noeuds")
    dossier = carte.get("tickets_dossier")
    if noeuds is None and est_vide(dossier):
        return [], ["champ absent : noeuds"]
    if noeuds is not None and not isinstance(noeuds, list):
        return [], [f"type attendu liste : noeuds = {g(noeuds)}"]
    noeuds = list(noeuds or [])
    if est_vide(dossier):
        return noeuds, []
    racine = resoudre(str(dossier), base)
    if not racine.is_dir():
        return noeuds, [f"chemin introuvable : tickets_dossier = {racine}"]
    manques = []
    # Sans égard à la casse : glob("*.md") laisserait un ticket `.MD` hors du contrôle.
    tickets = (f for f in racine.iterdir() if f.is_file() and f.suffix.lower() == ".md")
    for fichier in sorted(tickets):
        try:
            noeuds.append({"id": fichier.stem, **lire_document(fichier)})
        except ErreurDocument as e:
            manques.append(f"ticket illisible : {fichier.name} ({e})")
    return noeuds, manques


def _index(noeuds: list) -> tuple[dict[str, dict], list[str]]:
    index: dict[str, dict] = {}
    manques: list[str] = []
    for i, n in enumerate(noeuds):
        if not isinstance(n, dict):
            manques.append(f"nœud illisible : noeuds[{i}]")
        elif est_vide(n.get("id")):
            manques.append(f"nœud sans identifiant : noeuds[{i}]")
        elif str(n["id"]) in index:
            if f"nœud en double : {n['id']}" not in manques:
                manques.append(f"nœud en double : {n['id']}")
        else:
            index[str(n["id"])] = n
    return index, manques


def _forme_noeud(ident: str, n: dict, reglages: Any) -> list[str]:
    types = contrats.charger()["carte_brouillard"]["types_noeud"]
    ouvert = contrats.charger()["carte_brouillard"]["etat_ouvert"]
    fermes = list(lire(reglages, "patron.exploration.etats_fermeture") or [])
    manques = []
    if n.get("type") not in types:
        manques.append(
            f"type de nœud non permis : {ident} = {g(n.get('type'))} (permis : {', '.join(types)})"
        )
    etat = n.get("etat")
    if etat == ouvert:
        if est_vide(n.get("proprietaire")):
            manques.append(f"question ouverte sans propriétaire : {ident}")
        return manques
    if etat not in fermes:
        permis = ", ".join([ouvert, *fermes])
        quoi = f"= {g(etat)}" if etat is not None else "sans état"
        return manques + [f"état non nommé : {ident} {quoi} (permis : {permis})"]
    if etat == "resolu_source" and est_vide(n.get("source")):
        manques.append(f"nœud résolu sans source : {ident}")
    if etat == "risque_accepte" and est_vide(n.get("accepte_par")):
        manques.append(f"risque accepté sans nom : {ident}")
    if n.get("questions_nouvelles") is None:
        manques.append(
            f"question « quelles questions nouvelles ? » sans réponse : {ident}"
        )
    return manques


def _dependances(index: dict[str, dict]) -> list[str]:
    aretes: dict[str, list[str]] = {}
    for ident, n in index.items():
        deps = n.get("depend_de") or []
        aretes[ident] = [str(d) for d in (deps if isinstance(deps, list) else [deps])]
    manques = [
        f"dépendance dans le vide : {n} dépend de {d}"
        for n, d in graphe.pendantes(aretes)
    ]
    return manques + [f"cycle : {' → '.join(c)}" for c in graphe.cycles(aretes)]


def _liste(valeur: Any, nom: str) -> tuple[list, list[str]]:
    """Une liste telle quelle ; absente, vide ; d'un autre type, refusée (jamais découpée)."""
    if valeur is None or isinstance(valeur, list):
        return list(valeur or []), []
    return [], [f"type attendu liste : {nom} = {g(valeur)}"]


def _facettes(
    carte: dict, index: dict, reglages: Any, facettes_sup: Iterable[str]
) -> list[str]:
    reglees, manques = _liste(
        lire(reglages, "patron.exploration.facettes"),
        "réglage patron.exploration.facettes",
    )
    arme, refus = _liste(carte.get("facettes_arme"), "facettes_arme")
    sup = [facettes_sup] if isinstance(facettes_sup, str) else list(facettes_sup)
    requises, manques = reglees + arme + sup, manques + refus
    declarees = carte.get("facettes") if isinstance(carte.get("facettes"), dict) else {}
    for f in dict.fromkeys(str(x) for x in requises):
        entree = declarees.get(f)
        tickets = entree.get("tickets") if isinstance(entree, dict) else None
        if isinstance(tickets, list) and tickets:
            manques += [
                f"facette couverte par un nœud absent : {f} → {t}"
                for t in tickets
                if str(t) not in index
            ]
        elif isinstance(entree, dict) and "rien_a_voir" in entree:
            if est_vide(entree["rien_a_voir"]):
                manques.append(
                    f"facette sans raison : {f} (« rien à voir ici » demande sa raison)"
                )
        else:
            manques.append(f"facette non couverte : {f}")
    return manques


def _brouillard(carte: dict) -> list[str]:
    if "brouillard" not in carte:
        return ["champ absent : brouillard"]
    b = carte["brouillard"]
    if not isinstance(b, dict):
        return [f"type attendu objet : brouillard = {g(b)}"]
    elements = b.get("elements") or []
    if elements and est_vide(b.get("accepte_par")):
        mot = "élément" if len(elements) == 1 else "éléments"
        return [
            f"brouillard ni vide ni accepté : {len(elements)} {mot} sans acceptation"
        ]
    return []


def _steriles(passe: Any) -> bool:
    q = passe.get("questions_nouvelles") if isinstance(passe, dict) else None
    return q == 0 or q == []


def _passes(carte: dict, reglages: Any) -> list[str]:
    n = lire(reglages, "patron.exploration.passes_steriles_arret")
    if not isinstance(n, int) or n <= 0:
        return []
    passes = carte.get("passes")
    if not isinstance(passes, list):
        return [
            f"passes non tenues : l'arrêt après {n} passes stériles ne se prouve pas"
        ]
    if len(passes) < n or not all(_steriles(p) for p in passes[-n:]):
        if n == 1:
            return ["arrêt non prouvé : la dernière passe doit être stérile"]
        return [f"arrêt non prouvé : les {n} dernières passes doivent être stériles"]
    return []

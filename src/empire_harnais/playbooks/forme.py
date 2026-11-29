"""La forme d'un playbook : champs connus, types, valeurs que Hermes lirait de travers.

Format : architecture, section XX ([source privée]). Les cinq refus
d'EX-073 sont dans valider.py ; ici, seulement la forme du fichier.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

CHAMPS_PLAYBOOK = frozenset(
    {
        "playbook",
        "version",
        "declencheur",
        "niveau",
        "pilote",
        "generaux",
        "intensite_controle",
        "parametres",
        "tolerances",
        "cartes",
        "branches",
        "pieges_connus",
    }
)
CHAMPS_CARTE = frozenset(
    {
        "id",
        "etape",
        "titre",
        "assignee",
        "porte",
        "parents",
        "criteres",
        "skills",
        "monarque",
        "goal_mode",
        "goal_max_turns",
        "modele",
        "provider",
        "duree_max",
        "dossier",
        "emergente",
        "irreversible",
    }
)
BOOLEENS = ("monarque", "goal_mode", "emergente", "irreversible")
NIVEAUX = ("eclair", "quete", "operation", "campagne")
IDENT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# Durées acceptées par hermes_cli/kanban.py:266-283 (`_parse_duration`).
DUREE = re.compile(r"^(\d+|\d+(\.\d+)?[smhd])$")


def cartes_de(playbook: Mapping[str, Any]) -> list[dict[str, Any]]:
    brut = playbook.get("cartes")
    return [c for c in brut if isinstance(c, dict)] if isinstance(brut, list) else []


def index_des_cartes(cartes: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Identifiant valide -> carte ; la première occurrence gagne."""
    index: dict[str, dict[str, Any]] = {}
    for c in cartes:
        cid = c.get("id")
        if isinstance(cid, str) and IDENT.match(cid) and cid not in index:
            index[cid] = c
    return index


def cartes_de_branche(playbook: Mapping[str, Any]) -> dict[str, str]:
    """Carte -> condition de la branche qui l'ajoute."""
    resultat: dict[str, str] = {}
    for b in liste(playbook.get("branches")):
        if isinstance(b, dict):
            for cid in liste(b.get("ajouter")):
                resultat.setdefault(str(cid), str(b.get("si", "")))
    return resultat


def liste(valeur: Any) -> list[Any]:
    return valeur if isinstance(valeur, list) else []


def nom_carte(carte: Mapping[str, Any], rang: int | None = None) -> str:
    cid = carte.get("id")
    return f"« {cid} »" if isinstance(cid, str) and cid else f"n°{rang}"


def est_entier(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def forme_playbook(pb: Mapping[str, Any]) -> list[str]:
    m = [f"playbook : champ inconnu « {k} »" for k in pb if k not in CHAMPS_PLAYBOOK]
    if not (isinstance(pb.get("playbook"), str) and IDENT.match(pb["playbook"])):
        m.append(
            "playbook : « playbook » absent ou invalide (lettres minuscules, chiffres, - et _)"
        )
    if not (est_entier(pb.get("version")) and pb["version"] >= 1):
        m.append("playbook : « version » doit être un entier supérieur ou égal à 1")
    if pb.get("niveau") is not None and pb["niveau"] not in NIVEAUX:
        m.append(f"playbook : niveau « {pb['niveau']} » inconnu ({', '.join(NIVEAUX)})")
    cartes = pb.get("cartes")
    if not isinstance(cartes, list) or not cartes:
        m.append("playbook : aucune carte")
    else:
        m += [
            f"carte n°{i} : n'est pas une table"
            for i, c in enumerate(cartes, 1)
            if not isinstance(c, dict)
        ]
    m += [
        f"playbook : « {k} » doit être une table"
        for k in ("parametres", "tolerances")
        if pb.get(k) is not None and not isinstance(pb[k], dict)
    ]
    m += [
        f"playbook : « {k} » doit être une liste"
        for k in ("generaux", "branches", "pieges_connus")
        if pb.get(k) is not None and not isinstance(pb[k], list)
    ]
    return m


def forme_cartes(cartes: list[dict[str, Any]]) -> list[str]:
    m: list[str] = []
    vus: set[str] = set()
    for rang, c in enumerate(cartes, 1):
        nom = nom_carte(c, rang)
        m += [
            f"carte {nom} : champ inconnu « {k} »" for k in c if k not in CHAMPS_CARTE
        ]
        cid = c.get("id")
        if not (isinstance(cid, str) and IDENT.match(cid)):
            m.append(
                f"carte {nom} : identifiant absent ou invalide (lettres minuscules, chiffres, - et _)"
            )
        elif cid in vus:
            m.append(f"carte {nom} : identifiant en double")
        vus.add(str(cid))
        m += _types_de_carte(c, nom)
    return m


def _types_de_carte(c: Mapping[str, Any], nom: str) -> list[str]:
    m = [
        f"carte {nom} : « {k} » doit valoir true ou false"
        for k in BOOLEENS
        if k in c and not isinstance(c[k], bool)
    ]
    for k in ("parents", "criteres", "skills"):
        if k in c and not (
            isinstance(c[k], list) and all(isinstance(x, str) and x for x in c[k])
        ):
            m.append(f"carte {nom} : « {k} » doit être une liste de textes")
    for k in ("titre", "modele", "provider"):
        if k in c and not (isinstance(c[k], str) and c[k].strip() and "\n" not in c[k]):
            m.append(f"carte {nom} : « {k} » doit être un texte d'une ligne")
    m += _valeurs_hermes(c, nom)
    return m


def _valeurs_hermes(c: Mapping[str, Any], nom: str) -> list[str]:
    """Ce que `hermes kanban create` refuserait ou lirait de travers."""
    m: list[str] = []
    for k in ("titre", "modele", "provider"):
        if isinstance(c.get(k), str) and c[k].startswith("-"):
            m.append(f"carte {nom} : {k} ne doit pas commencer par un tiret")
    for s in c.get("skills") or []:
        if isinstance(s, str) and (s.startswith("-") or "," in s):
            m.append(
                f"carte {nom} : skill « {s} » invalide (ni tiret au début, ni virgule)"
            )
    if c.get("provider") and not c.get("modele"):
        m.append(f"carte {nom} : « provider » exige « modele »")
    if "goal_max_turns" in c and not (
        est_entier(c["goal_max_turns"]) and c["goal_max_turns"] >= 1
    ):
        m.append(
            f"carte {nom} : « goal_max_turns » doit être un entier supérieur ou égal à 1"
        )
    duree = c.get("duree_max")
    if duree is not None and not (
        DUREE.match(str(duree).strip().lower()) and not isinstance(duree, bool)
    ):
        m.append(
            f"carte {nom} : duree_max « {duree} » mal formée (300, 30s, 5m, 2h, 1d)"
        )
    return m + _dossier(c.get("dossier"), nom)


def _dossier(dossier: Any, nom: str) -> list[str]:
    """Absolu et sans « .. » ; instancier refait le second contrôle après remplissage."""
    if dossier is None:
        return []
    if not (isinstance(dossier, str) and est_absolu(dossier)):
        return [f"carte {nom} : dossier « {dossier} » doit être absolu"]
    if ".." in Path(dossier).parts:
        return [f"carte {nom} : dossier « {dossier} » ne doit pas contenir « .. »"]
    return []


def est_absolu(chemin: str) -> bool:
    """Absolu une fois le tilde développé ; un « ~nom » inconnu n'est pas un chemin."""
    try:
        return Path(chemin).expanduser().is_absolute()
    except RuntimeError:  # Path.expanduser : utilisateur introuvable
        return False

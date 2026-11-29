"""valider-playbook : la forme d'un playbook et ses cinq refus.

Format : architecture, section XX ([source privée]). Les cinq refus
(EX-073) : un parent inexistant, un cycle, une carte sans étape ou sans porte, un acte
irréversible sans la porte du Monarque, un assignee qui n'est pas un profil existant.
Rien n'est jugé ici : seule la forme est contrôlée, par du code. Une ligne par manque.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.playbooks import reglages as R
from empire_harnais.playbooks.forme import (
    cartes_de,
    cartes_de_branche,
    est_entier,
    forme_cartes,
    forme_playbook,
    index_des_cartes,
    liste,
    nom_carte,
)
from empire_harnais.playbooks.graphe import trouver_cycles
from empire_harnais.playbooks.profils import normaliser
from empire_harnais.playbooks.roles import RoleInconnu, resoudre

CHAMPS_PARAMETRE = frozenset({"requis", "defaut", "description"})
NOM_PARAMETRE = re.compile(r"^[a-z_][a-z0-9_]{0,63}$")
JETON = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
# Les jetons de l'instance (paquet I) : rendus à l'instanciation, jamais des paramètres.
JETON_INSTANCE = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")
JETONS_CONNUS = ("appel", "nom")


class ErreurPlaybook(Exception):
    """Fichier introuvable, illisible, ou qui n'est pas un playbook (erreur d'usage)."""


def charger_playbook(chemin: str | Path) -> dict[str, Any]:
    p = Path(chemin)
    try:
        texte = p.read_text(encoding="utf-8")
    except FileNotFoundError as e:
        raise ErreurPlaybook(f"playbook introuvable : {p}") from e
    except OSError as e:
        raise ErreurPlaybook(f"playbook illisible : {p} ({e.strerror})") from e
    try:
        donnees = yaml.safe_load(texte)
    except yaml.YAMLError as e:
        raise ErreurPlaybook(f"YAML invalide dans {p} : {e}") from e
    if not isinstance(donnees, dict):
        raise ErreurPlaybook(f"{p} n'est pas un playbook (table YAML attendue)")
    return donnees


def valider(
    playbook: Mapping[str, Any],
    profils: Iterable[str],
    reglages: dict[str, Any] | None = None,
) -> list[str]:
    """La liste des manques, vide si le playbook est accepté."""
    cartes = cartes_de(playbook)
    index = index_des_cartes(cartes)
    portes = {int(e): p for e, p in R.lire(reglages, "portes_par_etape").items()}
    irreversibles = list(R.lire(reglages, "etapes_irreversibles") or [])
    connus = frozenset(normaliser(p) for p in profils)
    return [
        *forme_playbook(playbook),
        *forme_cartes(cartes),
        *_parents_inexistants(cartes, index),
        *[f"cycle : {' -> '.join([*c, c[0]])}" for c in trouver_cycles(index)],
        *_etapes_et_portes(cartes, portes),
        *_irreversibles_sans_monarque(cartes, irreversibles),
        *_profils_inconnus(playbook, cartes, connus, reglages),
        *_parametres(playbook, cartes),
        *_branches(playbook, cartes, index),
    ]


def _parents_inexistants(
    cartes: list[dict[str, Any]], index: Mapping[str, Any]
) -> list[str]:
    """Cas 1 : un parent qui n'existe pas."""
    return [
        f"carte {nom_carte(c)} : parent « {p} » inexistant"
        for c in cartes
        for p in liste(c.get("parents"))
        if isinstance(p, str) and p not in index
    ]


def _etapes_et_portes(
    cartes: list[dict[str, Any]], portes: Mapping[int, str]
) -> list[str]:
    """Cas 3 : une carte sans étape, ou sans la porte de son étape."""
    m: list[str] = []
    for c in cartes:
        nom, etape, porte = nom_carte(c), c.get("etape"), c.get("porte")
        if etape is None:
            m.append(f"carte {nom} : sans étape")
        elif not (est_entier(etape) and 1 <= etape <= 12):
            m.append(f"carte {nom} : étape {etape} hors du patron (1 à 12)")
        elif porte is None and portes.get(etape):
            m.append(
                f"carte {nom} : sans porte (l'étape {etape} a la porte {portes[etape]})"
            )
        elif porte is not None and not portes.get(etape):
            m.append(
                f"carte {nom} : porte {porte} sur l'étape {etape}, qui n'a pas de porte"
            )
        elif porte is not None and porte != portes[etape]:
            m.append(
                f"carte {nom} : porte {porte} au lieu de {portes[etape]} pour l'étape {etape}"
            )
    return m


def _irreversibles_sans_monarque(
    cartes: list[dict[str, Any]], etapes: list[Any]
) -> list[str]:
    """Cas 4 : un acte irréversible sans la porte du Monarque.

    Une carte est irréversible si elle le déclare ou si son étape l'est par réglage ;
    `irreversible: false` n'efface pas l'étape.
    """
    return [
        f"carte {nom_carte(c)} : acte irréversible sans porte du Monarque (monarque: true attendu)"
        for c in cartes
        if (c.get("irreversible") is True or c.get("etape") in etapes)
        and c.get("monarque") is not True
    ]


def _connu(nom: Any, connus: frozenset[str]) -> bool:
    return isinstance(nom, str) and bool(nom.strip()) and normaliser(nom) in connus


def _resolu(nom: Any, reglages: dict[str, Any] | None) -> tuple[Any, str | None]:
    """(le profil d'un rôle `@x`, ou le nom tel quel ; le manque si la clé `profils.x` manque)."""
    if not isinstance(nom, str):
        return nom, None
    try:
        return resoudre(nom, reglages), None
    except RoleInconnu as e:
        return nom, str(e)


def _profils_inconnus(
    pb: Mapping[str, Any],
    cartes: list[dict[str, Any]],
    connus: frozenset[str],
    reglages: dict[str, Any] | None = None,
) -> list[str]:
    """Cas 5 : un assignee (ou le pilote, un général) qui n'est pas un profil existant. Un rôle
    (`@orchestrateur`) se résout par les réglages avant ce contrôle (V2-8, V28-13)."""
    m: list[str] = []

    def verifier(nom: Any, quoi: str, designation: str) -> None:
        resolu, manque = _resolu(nom, reglages)
        if manque:
            m.append(f"{quoi} : {manque}")
        elif not _connu(resolu, connus):
            profil = f" (profil « {resolu} »)" if resolu != nom else ""
            m.append(f"{designation} « {nom} »{profil} n'est pas un profil existant")

    if pb.get("pilote") is not None:
        verifier(pb["pilote"], "pilote", "pilote")
    for g in liste(pb.get("generaux")):
        verifier(g, "général", "général")
    for c in cartes:
        assignee = c.get("assignee")
        if assignee is None or assignee == "":
            m.append(f"carte {nom_carte(c)} : sans assignee")
        else:
            carte = f"carte {nom_carte(c)}"
            verifier(assignee, carte, f"{carte} : assignee")
    return m


def _parametres(pb: Mapping[str, Any], cartes: list[dict[str, Any]]) -> list[str]:
    """Seuls les paramètres déclarés varient : chaque {jeton} doit être déclaré."""
    declares = pb.get("parametres") if isinstance(pb.get("parametres"), dict) else {}
    m: list[str] = []
    for nom, spec in declares.items():
        if not NOM_PARAMETRE.match(str(nom)):
            m.append(f"paramètre « {nom} » : nom invalide (minuscules, chiffres et _)")
        if spec is not None and not isinstance(spec, dict):
            m.append(f"paramètre « {nom} » : table attendue")
        elif spec:
            m += [
                f"paramètre « {nom} » : champ inconnu « {k} »"
                for k in spec
                if k not in CHAMPS_PARAMETRE
            ]
            if "requis" in spec and not isinstance(spec["requis"], bool):
                m.append(f"paramètre « {nom} » : « requis » doit valoir true ou false")
    for c in cartes:
        textes = [c.get("titre"), *liste(c.get("criteres"))]
        rendus = [t for t in textes if isinstance(t, str)]
        # `{{appel}}` et `{{nom}}` sont rendus à l'instanciation : jamais des paramètres ;
        # tout autre `{{jeton}}` est refusé (V2-8, V28-13).
        m += [
            f"carte {nom_carte(c)} : jeton inconnu : {{{{{j}}}}}"
            for j in dict.fromkeys(j for t in rendus for j in JETON_INSTANCE.findall(t))
            if j not in JETONS_CONNUS
        ]
        textes_parametres = [JETON_INSTANCE.sub("", t) for t in rendus]
        textes_parametres.append(c.get("dossier"))
        jetons = dict.fromkeys(
            j for t in textes_parametres if isinstance(t, str) for j in JETON.findall(t)
        )
        m += [
            f"carte {nom_carte(c)} : paramètre « {j} » non déclaré"
            for j in jetons
            if j not in declares
        ]
    return m


def _branches(
    pb: Mapping[str, Any], cartes: list[dict[str, Any]], index: Mapping[str, Any]
) -> list[str]:
    """Une branche ajoute des cartes qui existent ; une carte de base n'en dépend pas."""
    m: list[str] = []
    for rang, b in enumerate(liste(pb.get("branches")), 1):
        if not (
            isinstance(b, dict)
            and isinstance(b.get("si"), str)
            and isinstance(b.get("ajouter"), list)
        ):
            m.append(
                f"branche n°{rang} : « si » (texte) et « ajouter » (liste) attendus"
            )
            continue
        m += [
            f"branche « {b['si']} » : carte « {cid} » inexistante"
            for cid in b["ajouter"]
            if cid not in index
        ]
    branches = cartes_de_branche(pb)
    for c in cartes:
        if c.get("id") not in branches:
            m += [
                f"carte {nom_carte(c)} : parent « {p} » n'existe que dans une branche"
                for p in liste(c.get("parents"))
                if p in branches
            ]
    return m

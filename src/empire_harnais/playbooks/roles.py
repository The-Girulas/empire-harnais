"""Les rôles d'un playbook : `@orchestrateur` et `@controleur` se lisent dans `profils.*` (V2-8, V28-13).

Un playbook du harnais est publiable : il ne nomme pas le profil de l'orchestrateur ni celui du
Contrôleur, qui sont des clés d'instance (`profils.orchestrateur`, `profils.controleur`). Il écrit
un rôle, `@<rôle>`, que `valider` et `planifier` résolvent par les réglages. Un nom sans `@` est un
profil et revient tel quel.
"""

from __future__ import annotations

import re
from typing import Any

from empire_harnais import config

NOM_ROLE = re.compile(r"[a-z][a-z0-9_]*")


class RoleInconnu(ValueError):
    """Un rôle dont la clé `profils.<rôle>` est absente ou vide ; le message nomme la clé."""


def est_un_role(nom: Any) -> bool:
    return isinstance(nom, str) and nom.startswith("@")


def resoudre(nom: str, reglages: dict[str, Any] | None) -> str:
    """Le profil d'un rôle (`@orchestrateur`), ou le nom tel quel s'il n'a pas de `@`."""
    if not est_un_role(nom):
        return nom
    role = nom[1:]
    cle = f"profils.{role}"
    valeur = (
        config.valeur(reglages or {}, cle, None) if NOM_ROLE.fullmatch(role) else None
    )
    if not isinstance(valeur, str) or not valeur.strip():
        raise RoleInconnu(f"rôle {nom} : la clé {cle} est absente ou vide")
    return valeur.strip()

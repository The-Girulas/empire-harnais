"""Les profils connus, lus comme Hermes v0.22.5 les lit, sans jamais ouvrir un fichier.

Sources dans le code installé (~/.hermes/hermes-agent) :
- hermes_cli/profiles.py:496-504, `list_profile_names` : `default`, plus chaque dossier
  vivant de `<racine>/profiles/` ;
- hermes_cli/profiles.py:476-493, `_iter_named_profile_dirs` : un dossier dont le nom suit
  la grammaire, qui porte un marqueur d'identité et n'a pas de pierre tombale ;
- hermes_constants.py:381-402 : pierre tombale `profiles/.deleted/<nom>`, marqueurs,
  grammaire `^[a-z0-9][a-z0-9_-]{0,63}$` ;
- hermes_cli/profiles.py:362-387, `normalize_profile_name` : `default` sans casse, les
  autres noms en minuscules (Hermes normalise ainsi l'assignee d'une carte,
  hermes_cli/kanban_db.py:1021-1027).
Écart voulu : parmi les marqueurs de Hermes, on ne regarde ni `.env` ni `auth.json`
(fichiers de secrets) ; un dossier qui n'aurait que ceux-là n'est pas compté, ce qui est
plus strict.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from empire_harnais.playbooks import reglages as R

GRAMMAIRE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
MARQUEURS = ("config.yaml", "SOUL.md", "profile.yaml", "state.db")


def normaliser(nom: str) -> str:
    """Le nom canonique d'un profil, comme `normalize_profile_name`."""
    propre = str(nom).strip()
    return "default" if propre.casefold() == "default" else propre.lower()


def _est_profil(dossier: Path) -> bool:
    if (
        not dossier.is_dir()
        or dossier.name == "default"
        or not GRAMMAIRE.match(dossier.name)
    ):
        return False
    if (dossier.parent / ".deleted" / dossier.name).exists():
        return False
    return any((dossier / m).is_file() or (dossier / m).is_symlink() for m in MARQUEURS)


def profils_connus(racine_hermes: Path) -> frozenset[str]:
    """`default` et chaque profil nommé vivant sous `<racine_hermes>/profiles/`."""
    racine = Path(racine_hermes).expanduser() / "profiles"
    noms = {"default"}
    if racine.is_dir():
        noms.update(d.name for d in sorted(racine.iterdir()) if _est_profil(d))
    return frozenset(noms)


def profils_effectifs(reglages: dict[str, Any] | None) -> frozenset[str]:
    """La liste `playbooks.profils` si elle est donnée, sinon les profils de l'installation."""
    explicites: Iterable[str] = R.lire(reglages, "profils") or ()
    if explicites:
        return frozenset(normaliser(p) for p in explicites)
    return profils_connus(R.chemin(reglages, "chemins.hermes", "~/.hermes"))

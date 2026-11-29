"""Le contexte d'un crochet : profil, carte et board, HERMES_HOME.

Les crochets de Hermes ne portent ni le profil ni la carte (charges utiles relevées dans
model_tools.py:691-696, tools/delegate_tool.py:355-359, hermes_cli/lifecycle.py:81-97).
On les tire, dans l'ordre :
- profil : `hermes_cli.profiles.current_profile_name()` dans la passerelle (il suit la
  surcharge de HERMES_HOME d'un profil servi, hermes_cli/profiles.py:2053-2070), sinon
  HERMES_PROFILE_NAME ou HERMES_PROFILE, sinon le nom tiré de HERMES_HOME ;
- carte et board : HERMES_KANBAN_TASK et HERMES_KANBAN_BOARD, posés par le répartiteur
  sur chaque worker (hermes_cli/kanban_db_dispatch.py:2812, 2852).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

VARIABLES_PROFIL = ("HERMES_PROFILE_NAME", "HERMES_PROFILE")


def _profil_hermes() -> str | None:
    """Le profil selon Hermes lui-même, quand le code tourne dans un processus Hermes."""
    try:
        from hermes_cli.profiles import current_profile_name
    except ImportError:
        return None
    try:
        return current_profile_name(None)
    except Exception:
        return None


def profil_depuis_home(home: str | None, racine: Path) -> str | None:
    """`default` pour la racine de Hermes, `<nom>` pour `<racine>/profiles/<nom>`."""
    if not home:
        return None
    chemin = Path(os.path.expanduser(home)).resolve()
    racine = racine.expanduser().resolve()
    if chemin == racine:
        return "default"
    if chemin.parent == racine / "profiles":
        return chemin.name
    return None


def profil(
    racine: Path, environ: Mapping[str, str] = os.environ, defaut: str | None = None
) -> str | None:
    """Le profil pour lequel le crochet tourne."""
    trouve = _profil_hermes()
    if trouve and trouve != "custom":
        return trouve
    for nom in VARIABLES_PROFIL:
        valeur = (environ.get(nom) or "").strip()
        if valeur:
            return valeur
    return profil_depuis_home(environ.get("HERMES_HOME"), racine) or defaut


def carte_et_board(environ: Mapping[str, str] = os.environ) -> dict[str, str]:
    """La carte et le board d'un worker Kanban ; vide hors d'un worker."""
    sortie: dict[str, str] = {}
    carte = (environ.get("HERMES_KANBAN_TASK") or "").strip()
    if carte:
        sortie["carte"] = carte
        board = (environ.get("HERMES_KANBAN_BOARD") or "").strip()
        if board:
            sortie["board"] = board
    return sortie


def hermes_home(racine: Path, environ: Mapping[str, str] = os.environ) -> Path:
    """Le HERMES_HOME du profil courant (où vit sa state.db)."""
    try:
        from hermes_constants import get_hermes_home
    except ImportError:
        get_hermes_home = None
    if get_hermes_home is not None:
        try:
            return Path(get_hermes_home())
        except Exception:
            pass
    home = (environ.get("HERMES_HOME") or "").strip()
    return Path(os.path.expanduser(home)) if home else racine.expanduser()

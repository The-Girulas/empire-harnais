"""Les réglages du module depot, lus par `config.valeur` (le chargeur garantit les défauts)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import config

PROFIL_RACINE = "default"
ENSEMBLE, DISTRIBUTION = "ensemble", "distribution"
# hermes_constants.py:393 et 395 (v0.22.5).
MARQUEURS = ("config.yaml", ".env", "SOUL.md", "profile.yaml", "auth.json", "state.db")
NOM_DE_PROFIL = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


def v(reglages: dict[str, Any], cle: str) -> Any:
    """Une clé sous `depot.` ; elle existe toujours après `config.charger` (règle 3 du chargeur)."""
    return config.valeur(reglages, f"depot.{cle}")


def developper(chemin: str | os.PathLike) -> Path:
    return Path(os.path.expanduser(str(chemin)))


def hermes(reglages: dict[str, Any]) -> Path:
    return developper(config.valeur(reglages, "chemins.hermes"))


def mode(reglages: dict[str, Any]) -> str:
    return v(reglages, "mode")


def _est_un_profil(dossier: Path) -> bool:
    """La règle de Hermes (hermes_cli/profiles.py:476-493) : un nom valide, un marqueur
    d'identité, pas de pierre tombale sous profiles/.deleted (hermes_constants.py:381-402)."""
    return (
        dossier.is_dir()
        and dossier.name != PROFIL_RACINE
        and NOM_DE_PROFIL.fullmatch(dossier.name) is not None
        and any(
            (dossier / m).is_file() or (dossier / m).is_symlink() for m in MARQUEURS
        )
        and not (dossier.parent / ".deleted" / dossier.name).exists()
    )


def profils(racine: Path) -> dict[str, Path]:
    """Nom -> dossier : `default` est la racine (hermes_cli/profiles.py:1041-1044), puis chaque profil nommé
    de profiles/, reconnu comme Hermes le reconnaît."""
    trouves = {PROFIL_RACINE: racine}
    dossier = racine / "profiles"
    if dossier.is_dir():
        for sous in sorted(dossier.iterdir()):
            if _est_un_profil(sous):
                trouves[sous.name] = sous
    return trouves


@dataclass(frozen=True)
class Cible:
    """Un dépôt : son dossier git, son arbre de travail, où vivent ses règles, et son profil
    (None : toute l'installation, en mode ensemble)."""

    git_dir: Path
    work_tree: Path
    fichier_regles: Path
    profil: str | None


def cibles(reglages: dict[str, Any], profil: str | None = None) -> list[Cible]:
    """Les dépôts visés. Ensemble : un seul, règles dans <git_dir>/info/exclude.
    Distribution : un par profil, .git et .gitignore dans le profil (profile-distributions.md)."""
    racine = hermes(reglages)
    if mode(reglages) == ENSEMBLE:
        g = developper(v(reglages, "git_dir"))
        return [Cible(g, racine, g / "info" / "exclude", None)]
    tous = profils(racine)
    noms = [profil] if profil else list(tous)
    return [
        Cible(tous[n] / ".git", tous[n], tous[n] / ".gitignore", n)
        for n in noms
        if n in tous
    ]


def pathspec(reglages: dict[str, Any], profil: str | None) -> list[str]:
    """Ce qu'un commit d'un seul profil indexe, en mode ensemble."""
    if profil is None or mode(reglages) == DISTRIBUTION:
        return ["."]
    if profil == PROFIL_RACINE:
        return [".", ":(exclude)profiles"]
    return [f"profiles/{profil}"]

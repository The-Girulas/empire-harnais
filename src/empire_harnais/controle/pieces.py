"""A3-11 · Les skills du profil controleur : la grille et `profils.controleur_skills` (EX-330).

Un skill existe sous `<profil>/skills/` par un dossier de son nom qui porte un `SKILL.md`. La
grille est `skills/empire/grille-controleur/SKILL.md` ; la routine la passe par `--skill`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._commun import RefusControle, reglage

GRILLE = "grille-controleur"


def skills_du_controleur(reglages: dict[str, Any]) -> list[str]:
    """La grille, puis chaque nom de `profils.controleur_skills`."""
    return [GRILLE, *reglage(reglages, "profils.controleur_skills")]


def verifier_skills(dossier_profil: str | Path, reglages: dict[str, Any]) -> list[str]:
    """Les skills attendus du profil ; un refus qui nomme chaque skill absent."""
    attendus = skills_du_controleur(reglages)
    racine = Path(dossier_profil) / "skills"
    presents = (
        {p.parent.name for p in racine.rglob("SKILL.md")} if racine.is_dir() else set()
    )
    absents = [nom for nom in attendus if nom not in presents]
    if absents:
        raise RefusControle(
            f"skill absent de {racine} : {', '.join(absents)} "
            "(la grille et profils.controleur_skills ; EX-330)"
        )
    return attendus

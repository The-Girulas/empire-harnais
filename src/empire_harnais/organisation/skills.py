"""Les clés de skills : le dossier commun versionné et le dossier de création sous git
(V27-7, EX-528, EX-529). Lecture seule. Faits de Hermes : `skills.external_dirs` se lit en
lecture seule, `skills.create_dir` reçoit les skills neuves.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux.reglages import dossier_hermes

CLE_EXTERNES = "hermes.skills.external_dirs"
CLE_CREATION = "hermes.skills.create_dir"


def _sous_git(chemin: Path) -> bool:
    return any((p / ".git").exists() for p in (chemin, *chemin.parents))


def _motif_chemin(brut: str, hermes: Path) -> tuple[Path | None, str | None]:
    """(chemin résolu, premier manque) d'un dossier, dans l'ordre des contrôles."""
    chemin = Path(brut).expanduser()
    if not chemin.is_absolute():
        return None, f"{brut} : chemin non absolu"
    chemin = chemin.resolve()
    if chemin.is_relative_to(hermes.resolve()):
        return chemin, f"{brut} : sous chemins.hermes"
    if not chemin.is_dir():
        return chemin, f"{brut} : dossier introuvable"
    if not _sous_git(chemin):
        return chemin, f"{brut} : hors de git"
    return chemin, None


def _non_pose(valeur: Any) -> bool:
    return valeur is None or valeur == "" or valeur == []


def _externes(reglages: dict[str, Any], hermes: Path) -> tuple[list[str], list[Path]]:
    valeur = config.valeur(reglages, CLE_EXTERNES, None)
    if _non_pose(valeur):
        return [f"skills : {CLE_EXTERNES} : clé non posée"], []
    textes = isinstance(valeur, list) and all(
        isinstance(x, str) and x.strip() for x in valeur
    )
    if not textes:
        return [f"skills : {CLE_EXTERNES} : une liste de textes attendue"], []
    motifs, chemins = [], []
    for brut in valeur:
        chemin, motif = _motif_chemin(brut, hermes)
        if motif:
            motifs.append(f"skills : {CLE_EXTERNES} : {motif}")
        elif chemin is not None:
            chemins.append(chemin)
    return motifs, chemins


def _creation(
    reglages: dict[str, Any], hermes: Path, externes: list[Path]
) -> list[str]:
    valeur = config.valeur(reglages, CLE_CREATION, None)
    if _non_pose(valeur):
        return [f"skills : {CLE_CREATION} : clé non posée"]
    if not isinstance(valeur, str):
        return [f"skills : {CLE_CREATION} : un texte attendu"]
    chemin, motif = _motif_chemin(valeur, hermes)
    if motif:
        return [f"skills : {CLE_CREATION} : {motif}"]
    if chemin in externes:
        return [f"skills : {CLE_CREATION} : aussi dans {CLE_EXTERNES}"]
    return []


def verifier_skills(reglages: dict[str, Any]) -> list[str]:
    """Les motifs des deux clés de skills ; vide si elles tiennent."""
    hermes = dossier_hermes(reglages)
    motifs, externes = _externes(reglages, hermes)
    return motifs + _creation(reglages, hermes, externes)

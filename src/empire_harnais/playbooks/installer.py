"""L'installation des playbooks du harnais dans le dossier des playbooks de l'instance (V2-8, V28-15).

Le harnais est publiable : ses playbooks vivent sous `playbooks/` à sa racine, et le bloc final les
copie vers `<chemins.empire>/Playbooks` (ou `playbooks.dossier`). Chaque `*.yaml` de la source se
compare au dossier d'arrivée :

- `copier` : absent à l'arrivée ;
- `identique` : mêmes octets ;
- `remplacer` : version d'arrivée plus basse ; l'ancien fichier part d'abord sous
  `<arrivée>/archive/<playbook>-v<version>.yaml` ;
- `refus` : version d'arrivée égale ou plus haute et octets différents, source ou arrivée
  illisible, archive déjà prise ; le motif le dit.

Sans `executer`, rien n'est écrit, pas même le dossier d'arrivée. Avec `executer` et un refus, rien
n'est écrit non plus. Aucun fichier d'arrivée n'est jamais supprimé.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

SORTES = ("copier", "identique", "remplacer", "refus")


@dataclass(frozen=True)
class Action:
    playbook: str
    sorte: str
    motif: str = ""


def dossier_source(reglages: dict[str, Any]) -> Path:
    source = config.valeur(reglages, "playbooks.source", None)
    if source:
        return Path(source).expanduser()
    racine = config.racine_du_depot()  # HP-2 : jamais une remontée de __file__
    if racine is None:
        raise ValueError(
            "playbooks.source est nul et le paquet n'est pas installé depuis un dossier : "
            "poser playbooks.source"
        )
    return racine / "playbooks"


def dossier_d_arrivee(reglages: dict[str, Any]) -> Path:
    choisi = config.valeur(reglages, "playbooks.dossier", None)
    if choisi:
        return Path(choisi).expanduser()
    empire = config.valeur(reglages, "chemins.empire", "~/empire/Bibliotheque")
    return Path(str(empire)).expanduser() / "Playbooks"


def _version(octets: bytes) -> int | None:
    try:
        donnees = yaml.safe_load(octets.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError):
        return None
    version = donnees.get("version") if isinstance(donnees, dict) else None
    return (
        None if isinstance(version, bool) or not isinstance(version, int) else version
    )


def _decider(fichier: Path, arrivee: Path) -> Action:
    nom = fichier.stem
    octets = fichier.read_bytes()
    version = _version(octets)
    if version is None:
        return Action(nom, "refus", "source illisible : version entière attendue")
    cible = arrivee / fichier.name
    if not cible.is_file():
        return Action(nom, "copier")
    deja = cible.read_bytes()
    if deja == octets:
        return Action(nom, "identique")
    ancienne = _version(deja)
    if ancienne is None:
        return Action(nom, "refus", "fichier d'arrivée illisible : rien n'est remplacé")
    if ancienne >= version:
        return Action(
            nom,
            "refus",
            f"version d'arrivée {ancienne} égale ou plus haute que celle de la source "
            f"({version}) et octets différents",
        )
    archive = arrivee / "archive" / f"{nom}-v{ancienne}.yaml"
    if archive.exists() and archive.read_bytes() != deja:
        return Action(
            nom, "refus", f"archive {archive.name} déjà prise par un autre fichier"
        )
    return Action(nom, "remplacer", f"version {ancienne} vers {version}")


def _ecrire(chemin: Path, octets: bytes) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(f".{chemin.name}.tmp")
    temporaire.write_bytes(octets)
    os.replace(temporaire, chemin)


def _appliquer(source: Path, arrivee: Path, actions: list[Action]) -> None:
    for action in actions:
        fichier = source / f"{action.playbook}.yaml"
        cible = arrivee / fichier.name
        if action.sorte == "remplacer":
            ancien = cible.read_bytes()
            archive = (
                arrivee / "archive" / f"{action.playbook}-v{_version(ancien)}.yaml"
            )
            _ecrire(archive, ancien)
        if action.sorte in ("copier", "remplacer"):
            _ecrire(cible, fichier.read_bytes())


def installer(
    reglages: dict[str, Any],
    *,
    source: Path | str | None = None,
    destination: Path | str | None = None,
    executer: bool = False,
) -> list[Action]:
    """Le plan d'installation, et son exécution avec `executer` si aucun refus ne tombe."""
    depart = Path(source).expanduser() if source else dossier_source(reglages)
    arrivee = (
        Path(destination).expanduser() if destination else dossier_d_arrivee(reglages)
    )
    if not depart.is_dir():
        raise ValueError(f"{depart} : la source des playbooks n'est pas un dossier")
    actions = [_decider(f, arrivee) for f in sorted(depart.glob("*.yaml"))]
    if executer and not any(a.sorte == "refus" for a in actions):
        _appliquer(depart, arrivee, actions)
    return actions

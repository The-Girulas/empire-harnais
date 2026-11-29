"""Le plan des cartes d'essai du banc du Contrôleur : une carte par cas (J2, A4-3).

Pour un banc juste (A4-1) et une version de doctrine nommée par son empreinte, une commande
`hermes kanban create` par cas, à la forme de playbooks/instancier.py (le board se choisit au
niveau de `kanban`, hermes_cli/kanban_parser.py:470 du Hermes installé) :

    <commandes.hermes> -p <profil> kanban --board <boards.campagne> create <titre>
      --assignee <profils.controleur> --idempotency-key <cas>:<empreinte>
      --body-file <fichier> --json

`--body-file` lit le corps d'un fichier (kanban_parser.py:163-166) ; `--idempotency-key` rend
la carte non archivée qui porte déjà la clé au lieu d'un doublon (:181-183). Le board est
`boards.campagne`, refusé s'il est nul ou dans `boards.production` : aucune carte d'un board de
production vers un profil d'essai ([source privée]). Le profil de `-p` est un argument obligatoire.

Le fichier de corps ne porte que les sections Demande et Pièces du cas : jamais l'en-tête, donc
jamais `verdict_attendu`, ni le critère, ni le plancher ([source privée]). Il s'écrit dans un dossier
de travail donné, refusé s'il est dans un dépôt git (reconnu sans rien lancer : un `.git` dans
lui ou au-dessus). Rien n'est lancé ici : aucun sous-processus. Le plan n'affiche que des
identifiants de cas, des chemins et des empreintes.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import config

from . import cas as cs

# Un nom de profil de Hermes : minuscules, chiffres, tirets et soulignés (hermes_constants.py:395).
NOM_PROFIL = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


class PlanRefuse(ValueError):
    """Le plan ne se fait pas ; `raisons` porte une ligne par refus, sans texte de cas."""

    def __init__(self, raisons: list[str]):
        self.raisons = list(raisons)
        super().__init__(" ; ".join(self.raisons))


@dataclass(frozen=True)
class Commande:
    cas: str
    argv: tuple[str, ...]
    corps: Path


@dataclass(frozen=True)
class Plan:
    version: str
    board: str
    commandes: tuple[Commande, ...]


def dans_un_depot_git(dossier: Path) -> Path | None:
    """Le dossier qui porte un `.git`, le donné ou un parent ; None hors de tout dépôt."""
    courant = Path(dossier).expanduser().resolve()
    for candidat in (courant, *courant.parents):
        if (candidat / ".git").exists():
            return candidat
    return None


def _board(reglages: dict[str, Any]) -> str:
    board = config.valeur(reglages, "boards.campagne", None)
    production = config.valeur(
        reglages,
        config.CLE_BOARDS_PRODUCTION,
        config.du_socle(config.CLE_BOARDS_PRODUCTION),
    )
    if not board:
        raise PlanRefuse(["boards.campagne est nul : aucun board de campagne"])
    if board in (production or ()):
        raise PlanRefuse(
            [
                f"boards.campagne « {board} » est un board de production (boards.production)"
            ]
        )
    return str(board)


def _assignee(reglages: dict[str, Any]) -> str:
    assignee = config.valeur(reglages, "profils.controleur", None)
    if not isinstance(assignee, str) or not NOM_PROFIL.fullmatch(assignee):
        raise PlanRefuse(["profils.controleur absent ou hors de la forme d'un profil"])
    return assignee


def planifier(
    racine: Path,
    *,
    version: Path,
    profil: str,
    travail: Path,
    reglages: dict[str, Any],
    arme: str = cs.ARME_DEFAUT,
) -> Plan:
    """Le plan d'un banc juste : une commande par cas, et ses fichiers de corps écrits sous
    `travail`. Tout refus lève PlanRefuse avant le premier fichier écrit."""
    racine, version, travail = (
        Path(p).expanduser() for p in (racine, version, travail)
    )
    if not isinstance(profil, str) or not NOM_PROFIL.fullmatch(profil):
        raise PlanRefuse(["--profil : un nom de profil de Hermes est attendu"])
    board = _board(reglages)
    assignee = _assignee(reglages)
    hermes = config.commande_hermes(reglages)
    if not version.is_dir():
        raise PlanRefuse([f"{version} : la version de doctrine n'est pas un dossier"])
    if not travail.is_dir():
        raise PlanRefuse([f"{travail} : le dossier de travail n'existe pas"])
    depot = dans_un_depot_git(travail)
    if depot is not None:
        raise PlanRefuse([f"{travail} : dans le dépôt git {depot}, refusé"])
    forme = cs.controler_forme(
        racine,
        arme=arme,
        fichier_pieges=str(config.valeur(reglages, "banc.fichier_pieges")),
        motifs=tuple(config.valeur(reglages, "banc.motifs", None) or ()),
    )
    if not forme.juste:
        raise PlanRefuse([m.ligne() for m in forme.manques])
    empreinte = cs.empreinte_dossier(version)
    commandes = []
    for un in sorted(forme.cas, key=lambda c: c.ident):
        corps = travail / f"{un.ident}.md"
        fd = os.open(corps, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(cs.corps_de_carte(un.chemin.read_text(encoding="utf-8")))
        argv = (
            *hermes, "-p", profil, "kanban", "--board", board, "create",
            f"Épreuve {un.ident}", "--assignee", assignee,
            "--idempotency-key", f"{un.ident}:{empreinte}",
            "--body-file", str(corps), "--json",
        )  # fmt: skip
        commandes.append(Commande(un.ident, argv, corps))
    return Plan(empreinte, board, tuple(commandes))

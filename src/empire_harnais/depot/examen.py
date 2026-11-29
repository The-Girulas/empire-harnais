"""L'examen d'un index avant commit, commun à `empire depot commit` et au crochet pre-commit.

Quatre gardes, toutes lues sur ce qui sera commis (l'index), jamais sur l'arbre :
1. un dépôt imbriqué (gitlink) : son contenu ne serait pas versionné ;
2. un chemin sensible par nature (sensibles.py), quelle que soit la règle qui l'a laissé passer ;
3. un secret en clair dans un fichier de réglages (releve.py), que gitleaks ne voit pas toujours
   (la clé de 12 signes de [source privée], § 5) ;
4. une fuite trouvée par gitleaks dans l'export de l'index.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from empire_harnais.depot import fuites, releve, sensibles
from empire_harnais.depot import reglages as rg
from empire_harnais.depot.git import GITLINK, Git, GitEnPanne


@dataclass(frozen=True)
class Refus:
    type: str  # emplacement, depot_imbrique, chemin_sensible, secret_en_clair, fuite, scan, git
    chemin: str = ""
    detail: str = ""

    def message(self) -> str:
        if self.type == "depot_imbrique":
            return (
                f"dépôt imbriqué : {self.chemin} (son contenu ne serait pas versionné) ; "
                f'le laisser hors du dépôt (depot.exclus : "/{self.chemin}/") '
                "ou retirer son .git à la relève"
            )
        if self.type == "chemin_sensible":
            return f"chemin sensible indexé ({self.detail}) : {self.chemin}"
        if self.type in ("secret_en_clair", "fuite"):
            return self.detail
        return f"{self.type} : {self.detail}" if self.detail else self.type

    def en_dict(self) -> dict[str, str]:
        return {"type": self.type, "chemin": self.chemin, "message": self.message()}


def profil_du_chemin(chemin: str) -> str:
    parties = PurePosixPath(chemin).parts
    return (
        parties[1]
        if len(parties) > 2 and parties[0] == "profiles"
        else rg.PROFIL_RACINE
    )


def _structure(entrees: list[tuple[str, str]], reglages: dict[str, Any]) -> list[Refus]:
    refus = [Refus("depot_imbrique", c) for m, c in entrees if m == GITLINK]
    for _, chemin in entrees:
        nature = sensibles.nature(chemin, reglages)
        if nature:
            refus.append(Refus("chemin_sensible", chemin, nature))
    return refus


def _releve(export: Path, chemins: list[str], reglages: dict[str, Any]) -> list[Refus]:
    noms = set(rg.v(reglages, "releve.fichiers"))
    refus = []
    for chemin in chemins:
        if PurePosixPath(chemin).name in noms and (export / chemin).is_file():
            for c in releve.relever_fichier(
                export / chemin, reglages, profil_du_chemin(chemin), chemin
            ):
                refus.append(Refus("secret_en_clair", chemin, c.ligne()))
    return refus


def _fuites(export: Path, reglages: dict[str, Any]) -> list[Refus]:
    try:
        trouvees = fuites.scanner_dossier(export, reglages)
    except fuites.ScanImpossible as exc:
        return [Refus("scan", "", str(exc))]
    return [Refus("fuite", f.fichier, f.ligne_texte()) for f in trouvees]


def examiner_index(git: Git, reglages: dict[str, Any]) -> tuple[list[Refus], list[str]]:
    """(refus, chemins indexés). L'index n'est pas modifié ; l'export vit dans un dossier temporaire."""
    try:
        entrees = git.entrees()
        liens = {c for m, c in entrees if m == GITLINK}
        changes = [c for c in git.changes() if c not in liens]
    except GitEnPanne as exc:
        return [Refus("git", "", str(exc))], []
    refus = _structure(entrees, reglages)
    if changes:
        with tempfile.TemporaryDirectory(prefix="empire-depot-export-") as tmp:
            export = Path(tmp) / "index"
            export.mkdir()
            try:
                git.exporter(changes, export)
            except GitEnPanne as exc:
                return [*refus, Refus("git", "", str(exc))], [c for _, c in entrees]
            refus += _releve(export, changes, reglages)
            refus += _fuites(export, reglages)
    return refus, [c for _, c in entrees]

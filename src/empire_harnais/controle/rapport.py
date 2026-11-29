"""V2-4 · V24-5 : le commit du harnais et le modèle juge, dans chaque rapport (EX-305, R66).

`commit_du_harnais` rend l'empreinte de 40 caractères hexadécimaux : le fichier `COMMIT` du
dossier du module (que `git archive` remplit par `export-subst`, voir `.gitattributes`), sinon
le `.git` du dépôt, lu par fichiers, sans processus. Sans l'un ni l'autre, un refus.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from empire_harnais import config

from ._commun import RefusControle, reglage

EMPREINTE = re.compile(r"^[0-9a-f]{40}$")
FICHIER_COMMIT = Path(__file__).resolve().parent / "COMMIT"
NON_CHOISI = "non choisi"


def _lire(chemin: Path) -> str | None:
    try:
        return chemin.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None


def _dossier_git(depot: Path) -> Path | None:
    git = depot / ".git"
    if git.is_dir():
        return git
    texte = _lire(git) if git.is_file() else None
    if texte and texte.startswith("gitdir:"):
        cible = Path(texte.removeprefix("gitdir:").strip())
        return cible if cible.is_absolute() else (depot / cible)
    return None


def _dans_packed_refs(dossier: Path, ref: str) -> str | None:
    texte = _lire(dossier / "packed-refs")
    for ligne in (texte or "").splitlines():
        morceaux = ligne.split()
        if len(morceaux) == 2 and morceaux[1] == ref and EMPREINTE.match(morceaux[0]):
            return morceaux[0]
    return None


def _de_depot(depot: Path) -> str | None:
    git = _dossier_git(depot)
    head = _lire(git / "HEAD") if git else None
    if git is None or not head:
        return None
    if not head.startswith("ref: "):
        return head if EMPREINTE.match(head) else None
    ref = head.removeprefix("ref: ").strip()
    communs = [git]
    commun = _lire(git / "commondir")
    if commun:
        communs.append(git / commun)
    for dossier in communs:
        libre = _lire(dossier / ref)
        if libre and EMPREINTE.match(libre):
            return libre
        pris = _dans_packed_refs(dossier, ref)
        if pris:
            return pris
    return None


def commit_du_harnais(
    *, fichier: str | os.PathLike | None = None, depot: str | os.PathLike | None = None
) -> str:
    """L'empreinte du commit du harnais : `fichier` s'il en porte une, sinon le `.git` de
    `depot` ; sinon un refus qui dit « commit »."""
    chemin = Path(fichier) if fichier is not None else FICHIER_COMMIT
    texte = _lire(chemin) if chemin.is_file() else None
    if texte and EMPREINTE.match(texte):
        return texte
    # La racine du dépôt se lit par config.racine_du_depot, jamais par __file__ (HP-2).
    racine = Path(depot) if depot is not None else config.racine_du_depot()
    trouve = _de_depot(racine) if racine is not None else None
    if trouve:
        return trouve
    git = racine / ".git" if racine is not None else "le dépôt (introuvable)"
    raise RefusControle(
        f"commit du harnais introuvable : {chemin} n'est pas rempli et {git} "
        "ne se lit pas (un export figé remplit COMMIT par git archive)"
    )


def rapport_harnais(
    reglages: dict[str, Any],
    *,
    fichier: str | os.PathLike | None = None,
    depot: str | os.PathLike | None = None,
) -> dict[str, str]:
    """Le commit du harnais et le modèle juge (`modeles.controleur`, « non choisi » si nul)."""
    juge = reglage(reglages, "modeles.controleur")
    return {
        "harnais_commit": commit_du_harnais(fichier=fichier, depot=depot),
        "modele_juge": NON_CHOISI if juge is None else str(juge),
    }

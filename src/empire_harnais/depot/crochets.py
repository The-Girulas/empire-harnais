"""Les crochets git du dépôt (pre-commit, pre-push), posés par `empire depot preparer`.

Ils gardent aussi un `git commit` ou un `git push` lancé à la main : le même examen que
`empire depot commit` (examen.py), le même scan d'historique que `empire depot envoyer`.
Ils lisent les réglages figés à la préparation (<git_dir>/empire-depot.json) et le dépôt
dans les variables que git leur passe (GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE ; githooks(5)).
Sortie non nulle sur un refus ou un scan impossible : git n'achève alors ni commit ni envoi.
"""

from __future__ import annotations

import json
import os
import shlex
import stat
import sys
from pathlib import Path
from typing import Any

from empire_harnais.depot import fuites
from empire_harnais.depot.examen import examiner_index
from empire_harnais.depot.git import Git

ZERO = "0" * 40
GABARIT = """#!/bin/sh
# Posé par `empire depot preparer` (paquet B2, harnais de l'Empire). Ne pas modifier.
exec {python} -B -m empire_harnais.depot.crochets {crochet} {reglages} "$@"
"""


def ecrire(git_dir: Path, fichier_reglages: Path) -> None:
    dossier = git_dir / "hooks"
    dossier.mkdir(parents=True, exist_ok=True)
    for crochet in ("pre-commit", "pre-push"):
        chemin = dossier / crochet
        chemin.write_text(
            GABARIT.format(
                python=shlex.quote(sys.executable),
                crochet=crochet,
                reglages=shlex.quote(str(fichier_reglages)),
            ),
            encoding="utf-8",
        )
        chemin.chmod(chemin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _depot_du_crochet(reglages: dict[str, Any]) -> Git:
    git_dir = Path(os.environ.get("GIT_DIR") or ".git").resolve()
    arbre = Path(os.environ.get("GIT_WORK_TREE") or os.getcwd()).resolve()
    index = os.environ.get("GIT_INDEX_FILE")
    delai = int(reglages.get("depot", {}).get("delai_s") or 600)
    return Git(git_dir, arbre, Path(index).resolve() if index else None, delai)


def pre_commit(reglages: dict[str, Any]) -> int:
    refus, _ = examiner_index(_depot_du_crochet(reglages), reglages)
    for r in refus:
        print(f"empire depot : {r.message()}", file=sys.stderr)
    return 1 if refus else 0


def plages(lignes: list[str]) -> list[str]:
    """Les plages à scanner, d'après les lignes que git passe à pre-push (githooks(5))."""
    resultat = []
    for ligne in lignes:
        morceaux = ligne.split()
        if len(morceaux) != 4 or morceaux[1] == ZERO:
            continue  # une suppression de branche n'envoie aucun contenu
        local, distant = morceaux[1], morceaux[3]
        resultat.append(local if distant == ZERO else f"{distant}..{local}")
    return resultat


def pre_push(reglages: dict[str, Any], entree: str) -> int:
    g = _depot_du_crochet(reglages)
    code = 0
    for plage in plages(entree.splitlines()):
        try:
            trouvees = fuites.scanner_historique(g, plage, reglages)
        except fuites.ScanImpossible as exc:
            print(f"empire depot : scan impossible : {exc}", file=sys.stderr)
            code = 1
            continue
        for f in trouvees:
            print(f"empire depot : {f.ligne_texte()}", file=sys.stderr)
            code = 1
    return code


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2 or args[0] not in ("pre-commit", "pre-push"):
        print(
            "usage : crochets pre-commit|pre-push <empire-depot.json>", file=sys.stderr
        )
        return 2
    try:
        reglages = json.loads(Path(args[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"empire depot : réglages du crochet illisibles ({exc})", file=sys.stderr)
        return 1
    if args[0] == "pre-commit":
        return pre_commit(reglages)
    return pre_push(reglages, sys.stdin.read())


if __name__ == "__main__":
    sys.exit(main())

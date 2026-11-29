"""La taille des fichiers et des fonctions (V27-9, EX-461). « Moins de N lignes » se lit au pied
de la lettre : N lignes sont refusées.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from empire_harnais.organisation import reglages as rg


def _fichiers(racine: Path) -> list[tuple[Path, str]]:
    if racine.is_file():
        return [(racine, racine.name)]
    trouves = [p for p in racine.rglob("*.py") if "__pycache__" not in p.parts]
    return [(p, p.relative_to(racine).as_posix()) for p in sorted(trouves)]


def _fonctions(arbre: ast.AST) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    noeuds = [
        n
        for n in ast.walk(arbre)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    return sorted(noeuds, key=lambda n: n.lineno)


def _juger(chemin: Path, rel: str, fichier_max: int, fonction_max: int) -> list[str]:
    try:
        texte = chemin.read_text(encoding="utf-8")
        arbre = ast.parse(texte)
    except (OSError, SyntaxError, ValueError):
        return [f"taille : {rel} : illisible"]
    motifs = []
    lignes = len(texte.splitlines())
    if lignes >= fichier_max:
        motifs.append(
            f"taille : {rel} : {lignes} lignes, moins de {fichier_max} exigées"
        )
    for f in _fonctions(arbre):
        n = (f.end_lineno or f.lineno) - f.lineno + 1
        if n >= fonction_max:
            motifs.append(
                f"fonction : {rel}:{f.lineno} {f.name} : {n} lignes, "
                f"moins de {fonction_max} exigées"
            )
    return motifs


def mesurer(racine: str | Path, reglages: dict[str, Any]) -> list[str]:
    """Les motifs de taille d'un fichier `.py` ou de chaque `.py` d'un dossier."""
    fichier_max = rg.entier(reglages, rg.CLE_FICHIER)
    fonction_max = rg.entier(reglages, rg.CLE_FONCTION)
    racine = Path(racine)
    if not racine.exists():
        raise rg.Refus(f"{racine} : introuvable")
    motifs: list[str] = []
    for chemin, rel in _fichiers(racine):
        motifs += _juger(chemin, rel, fichier_max, fonction_max)
    return motifs

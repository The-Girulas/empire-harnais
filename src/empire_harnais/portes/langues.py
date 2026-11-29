"""Ce que dit le texte d'un script, selon sa langue (porte du Tableau, W1, R02).

- Bash : ses commentaires, que l'analyseur du garde (A4, `garde.bash.decouper`) ne retire pas ;
- la première ligne `#!` d'un fichier lancé lui-même, qui dit sa langue ;
- un code (Python, ou toute autre langue) : ses chaînes, lues par `ast` pour Python et entre
  guillemets sinon, et les modules Python qu'il importe (`pytest_plugins` compris).
Ce qu'un code Python exécute est lu par `portes.executions`.
Fonctions pures : aucune lecture de disque ici (`portes.scripts` lit les fichiers).
"""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Iterator

from .calcul import _famille as famille_de

CHEMIN_MAX = 1024
CHAINE = re.compile(r"'([^'\n]{1,1024})'|\"([^\"\n]{1,1024})\"")
DEBUT_DE_MOT = ";&|()<>"


def sans_commentaires(texte: str) -> str:
    """Un texte Bash sans ses commentaires : un `#` en tête de mot, hors guillemets, ouvre un
    commentaire jusqu'à la fin de la ligne (bash(1), COMMENTS) ; `#!` en tête aussi. Les
    guillemets courent d'une ligne à l'autre."""
    sortie: list[str] = []
    simple = double = False
    precedent, i = "\n", 0
    while i < len(texte):
        c = texte[i]
        if c == "\\" and not simple:
            sortie.append(texte[i : i + 2])
            precedent, i = texte[i + 1 : i + 2] or c, i + 2
            continue
        if c == "'" and not double:
            simple = not simple
        elif c == '"' and not simple:
            double = not double
        elif c == "#" and not (simple or double) and _debut_de_mot(precedent):
            fin = texte.find("\n", i)
            if fin == -1:
                break
            i = fin
            continue
        sortie.append(c)
        precedent, i = c, i + 1
    return "".join(sortie)


def _debut_de_mot(precedent: str) -> bool:
    return precedent.isspace() or precedent in DEBUT_DE_MOT


def shell_par_entete(texte: str) -> bool:
    """La langue d'un fichier lancé lui-même : son `#!` ; sans `#!`, `/bin/sh` le lit."""
    if not texte.startswith("#!"):
        return True
    mots = texte.split("\n", 1)[0][2:].split()
    if mots and os.path.basename(mots[0]) == "env":
        mots = [m for m in mots[1:] if not m.startswith("-") and "=" not in m]
    return not mots or famille_de(os.path.basename(mots[0])) == "shell"


def chaines(texte: str) -> Iterator[str]:
    """Les chaînes d'un code : par `ast` s'il est du Python, entre guillemets sinon."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError):
        for m in CHAINE.finditer(texte):
            yield m.group(1) or m.group(2) or ""
        return
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
            yield noeud.value


def mots_des_chaines(texte: str) -> Iterator[str]:
    """Chaque chaîne entière (un chemin peut porter des blancs) et chacun de ses mots."""
    for chaine in chaines(texte):
        for mot in dict.fromkeys([chaine.strip(), *chaine.split()]):
            if mot and len(mot) <= CHEMIN_MAX and "\n" not in mot and "\0" not in mot:
                yield mot


def _greffons(noeud: ast.AST) -> list[str]:
    """Les modules de `pytest_plugins = [...]` (un conftest les importe à son chargement)."""
    if not isinstance(noeud, ast.Assign) or not any(
        isinstance(c, ast.Name) and c.id == "pytest_plugins" for c in noeud.targets
    ):
        return []
    return [
        n.value
        for n in ast.walk(noeud.value)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def imports(texte: str) -> list[str]:
    """Les modules qu'un code Python importe (absolus), dans l'ordre ; vide hors Python."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError):
        return []
    modules: list[str] = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            modules += [a.name for a in noeud.names]
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and not noeud.level:
            modules.append(noeud.module)
        modules += _greffons(noeud)
    return list(dict.fromkeys(modules))

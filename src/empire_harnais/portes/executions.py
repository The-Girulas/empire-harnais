"""Ce qu'un code Python exécute, lu par `ast` (porte du Tableau, W1, reprise).

- Du Python lu ailleurs, quelle que soit l'extension du fichier :
  - les chaînes passées à `exec`, `eval`, `compile`, `execfile` appelés par leur nom (les
    fonctions natives : `re.compile` ou `model.eval()` n'en sont pas), ou à `exec_module` ;
  - le chemin d'un chargeur : `runpy.run_path`, `importlib.util.spec_from_file_location`,
    `imp.load_source`, `SourceFileLoader` ;
  - dans un code qui appelle `exec`, `eval`, `compile` ou `execfile`, le fichier ouvert par
    `open(…)` ou `Path(…)` (`code = open('f.txt').read(); exec(code)`).
- Une commande : celle de `os.system`, `os.popen`, `subprocess` (`run` et `call` tirés de
  subprocess seulement), `os.exec*`, `os.spawn*`, écrite en clair (une chaîne, ou une liste de
  chaînes) ; sinon, les chaînes que porte l'appel, chacune lue si elle nomme un fichier, dans la
  langue du premier mot de la liste.
Un code qui lit seulement un fichier (`print(open('notes.md').read())`) ne le fait pas lire.
"""

from __future__ import annotations

import ast
import os
import shlex
from dataclasses import dataclass

from .calcul import _famille as famille_de

EXEC_NATIFS = frozenset({"exec", "eval", "compile", "execfile"})
# Le rang de l'argument qui porte le chemin du fichier chargé.
CHARGEURS = {
    "run_path": 0,
    "spec_from_file_location": 1,
    "load_source": 1,
    "SourceFileLoader": 1,
}
LECTURES = frozenset({"open", "Path", "PosixPath", "PurePath", "PurePosixPath"})
EXEC_SHELL = frozenset(
    {"system", "popen", "Popen", "check_call", "check_output", "getoutput",
     "getstatusoutput", "spawnl", "spawnlp", "spawnv", "spawnvp", "spawnle", "spawnlpe",
     "spawnve", "spawnvpe", "execl", "execlp", "execle", "execlpe", "execv", "execvp",
     "execve", "execvpe", "startfile", "create_subprocess_exec", "create_subprocess_shell",
     "spawn"}
)  # fmt: skip
# `run` et `call` ne lancent une commande que tirés de subprocess (asyncio.run, app.run...).
DE_SUBPROCESS = frozenset({"run", "call"})


@dataclass(frozen=True)
class Executions:
    python: tuple[
        str, ...
    ] = ()  # les chaînes à lire comme du Python, s'il s'agit de fichiers
    commandes: tuple[str, ...] = ()  # les commandes écrites en clair
    fichiers: tuple[
        tuple[str, str | None], ...
    ] = ()  # (chaîne, langue) d'un appel indirect


def _nom_appel(fonction: ast.AST) -> tuple[str, str]:
    """(nom de la fonction, nom de l'objet qui la porte, vide pour un nom seul)."""
    if isinstance(fonction, ast.Name):
        return fonction.id, ""
    if isinstance(fonction, ast.Attribute):
        porteur = fonction.value.id if isinstance(fonction.value, ast.Name) else "?"
        return fonction.attr, porteur
    return "", "?"


def _de_subprocess(arbre: ast.AST) -> frozenset[str]:
    """Les noms sous lesquels le code voit subprocess, ou ses fonctions importées."""
    noms = {"subprocess"}
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            noms |= {a.asname or a.name for a in n.names if a.name == "subprocess"}
        elif isinstance(n, ast.ImportFrom) and n.module == "subprocess":
            noms |= {a.asname or a.name for a in n.names}
    return frozenset(noms)


def _chaines(noeud: ast.AST) -> list[str]:
    return [
        n.value
        for n in ast.walk(noeud)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def _commande_ecrite(argument: ast.AST) -> str | None:
    if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
        return argument.value
    if isinstance(argument, (ast.List, ast.Tuple)) and all(
        isinstance(e, ast.Constant) and isinstance(e.value, str) for e in argument.elts
    ):
        return shlex.join(e.value for e in argument.elts)
    return None


def _langue(argument: ast.AST) -> str | None:
    """La langue que dit le premier mot d'une liste de commande (`['bash', …]`)."""
    if isinstance(argument, (ast.List, ast.Tuple)) and argument.elts:
        premier = argument.elts[0]
        if isinstance(premier, ast.Constant) and isinstance(premier.value, str):
            return famille_de(os.path.basename(premier.value))
    return None


def _appels(arbre: ast.AST) -> list[tuple[ast.Call, str, str]]:
    return [
        (n, *_nom_appel(n.func)) for n in ast.walk(arbre) if isinstance(n, ast.Call)
    ]


def executions(texte: str) -> Executions:
    """Ce que le code Python `texte` exécute ; vide hors Python."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError):
        return Executions()
    subprocess_ = _de_subprocess(arbre)
    appels = _appels(arbre)
    execute = any(nom in EXEC_NATIFS and not porteur for _, nom, porteur in appels)
    python: list[str] = []
    commandes: list[str] = []
    fichiers: list[tuple[str, str | None]] = []
    for n, nom, porteur in appels:
        if (nom in EXEC_NATIFS and not porteur) or nom == "exec_module":
            python += [c for a in n.args for c in _chaines(a)]
        if nom in CHARGEURS and len(n.args) > CHARGEURS[nom]:
            python += _chaines(n.args[CHARGEURS[nom]])
        if execute and nom in LECTURES and n.args:
            python += _chaines(n.args[0])
        de_sp = nom in DE_SUBPROCESS and (
            porteur in subprocess_ or (not porteur and nom in subprocess_)
        )
        if (nom in EXEC_SHELL or de_sp) and n.args:
            ecrite = _commande_ecrite(n.args[0])
            if ecrite is not None:
                commandes.append(ecrite)
            else:
                langue = _langue(n.args[0])
                fichiers += [(c, langue) for c in _chaines(n.args[0])]
    return Executions(tuple(python), tuple(commandes), tuple(fichiers))

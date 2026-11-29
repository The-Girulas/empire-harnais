"""L'arithmétique du shell, `$((…))`, calculée sans rien exécuter (porte du Tableau, W1, reprise).

`curl http://127.0.0.1:$((58000+62))/x` vise le port 58062 : la porte calcule la valeur quand
l'expression n'a que des entiers et des variables connues (bash(1), ARITHMETIC EVALUATION),
bornée à 64 bits comme bash ; sinon, la valeur reste inconnue (un calcul).
"""

from __future__ import annotations

import ast
import operator
import re
from collections.abc import Mapping


def _decalage(n: int) -> int:
    if not 0 <= n <= 63:
        raise ValueError("décalage hors de 64 bits")
    return n


OPERATIONS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: lambda a, b: int(a / b), ast.FloorDiv: lambda a, b: int(a / b),
    ast.Mod: operator.mod, ast.LShift: lambda a, b: a << _decalage(b),
    ast.RShift: lambda a, b: a >> _decalage(b),
    ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
}  # fmt: skip


def _valeur(noeud: ast.AST) -> int:
    if isinstance(noeud, ast.Constant) and type(noeud.value) is int:
        return noeud.value
    if isinstance(noeud, ast.UnaryOp) and isinstance(noeud.op, (ast.USub, ast.UAdd)):
        v = _valeur(noeud.operand)
        return -v if isinstance(noeud.op, ast.USub) else v
    if isinstance(noeud, ast.BinOp) and type(noeud.op) in OPERATIONS:
        valeur = OPERATIONS[type(noeud.op)](_valeur(noeud.left), _valeur(noeud.right))
        if abs(valeur) >= 2**63:  # bash calcule sur 64 bits : au-delà, non lu
            raise ValueError("expression arithmétique hors de 64 bits")
        return valeur
    raise ValueError("expression arithmétique non lue")


def arithmetique(expression: str, env: Mapping[str, str]) -> str | None:
    """La valeur de `$((expression))` quand elle n'a que des entiers et des variables connues ;
    None sinon."""
    connue = re.sub(
        r"\$?\{?([A-Za-z_][A-Za-z0-9_]*)\}?",
        lambda m: env.get(m.group(1), "?"),
        expression,
    )
    try:
        valeur = _valeur(ast.parse(connue.strip(), mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    return str(valeur)

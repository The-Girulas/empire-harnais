"""Lire une ligne de commande du terminal : ses segments, et ceux qui sont du Kanban de Hermes.

Un crochet ne voit qu'une chaîne de shell (V22-3). On la découpe par `shlex` (POSIX, avec
ponctuation) en segments aux séparateurs `;`, `&&`, `||`, `|`, `&`, les fins de ligne valant `;`.
Un segment est une commande Kanban quand son premier jeton, après les affectations `NOM=valeur`
et un `env` de tête, est le programme de Hermes, suivi, après ses options, de `kanban` et d'un
verbe. Rien ne s'exécute ici.
"""

from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass

AFFECTATION = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
SEPARATEURS = frozenset(";&|()")
OPTIONS_A_VALEUR = frozenset({"-p", "--profile"})
JETONS_MAX = 4000


class CommandeIllisible(ValueError):
    """`shlex` ne découpe pas la commande."""


@dataclass(frozen=True)
class CommandeKanban:
    """Une commande `<programme> kanban <verbe> ...` : le verbe et les jetons qui le suivent."""

    verbe: str
    arguments: tuple[str, ...]

    def positionnels(self) -> list[str]:
        """Les jetons suivants qui ne sont pas des options."""
        return [a for a in self.arguments if not a.startswith("-")]

    def option(self, nom: str) -> str | None:
        """La valeur de `--nom <v>` ou `--nom=<v>` (la dernière posée), sinon None."""
        trouvee: str | None = None
        suite = False
        for a in self.arguments:
            if suite:
                trouvee, suite = a, False
            elif a == f"--{nom}":
                suite = True
            elif a.startswith(f"--{nom}="):
                trouvee = a.split("=", 1)[1]
        return trouvee


def segments(commande: str) -> list[list[str]]:
    """Les segments de la commande ; lève `CommandeIllisible` si `shlex` ne la découpe pas."""
    texte = commande.replace("\r\n", ";").replace("\n", ";").replace("\r", ";")
    try:
        lecteur = shlex.shlex(texte, posix=True, punctuation_chars=True)
        lecteur.whitespace_split = True
        jetons = list(lecteur)
    except ValueError as e:
        raise CommandeIllisible(str(e)) from e
    if len(jetons) > JETONS_MAX:
        raise CommandeIllisible("commande trop longue")
    sortie: list[list[str]] = [[]]
    for jeton in jetons:
        if jeton and all(c in SEPARATEURS for c in jeton):
            sortie.append([])
        else:
            sortie[-1].append(jeton)
    return [s for s in sortie if s]


def _passer_affectations(jetons: list[str], i: int) -> int:
    while i < len(jetons) and AFFECTATION.match(jetons[i]):
        i += 1
    return i


def _commande_kanban(jetons: list[str], programme: str) -> CommandeKanban | None:
    i = _passer_affectations(jetons, 0)
    if i < len(jetons) and os.path.basename(jetons[i]) == "env":
        i = _passer_affectations(jetons, i + 1)
    if i >= len(jetons) or os.path.basename(jetons[i]) != programme:
        return None
    i += 1
    while i < len(jetons) and jetons[i].startswith("-"):
        i += 2 if jetons[i] in OPTIONS_A_VALEUR else 1
    if i + 1 >= len(jetons) or jetons[i] != "kanban":
        return None
    return CommandeKanban(jetons[i + 1], tuple(jetons[i + 2 :]))


def commandes_kanban(commande: str, programme: str) -> list[CommandeKanban]:
    """Les commandes Kanban de la ligne ; lève `CommandeIllisible` si elle ne se découpe pas."""
    return [
        c
        for s in segments(commande)
        if (c := _commande_kanban(s, os.path.basename(programme))) is not None
    ]


def nomme_kanban(commande: str, programme: str) -> bool:
    """La ligne porte-t-elle, en texte, le nom du programme et `kanban` (le doute d'un
    découpage impossible) ?"""
    return os.path.basename(programme) in commande and "kanban" in commande

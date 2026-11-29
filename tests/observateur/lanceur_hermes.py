"""`hermes kanban …` pour les essais : le vrai gestionnaire, sans le préambule de `main`.

Usage : python -I -B lanceur_hermes.py <racine hermes-agent> kanban [--board B] <action> …

Même analyseur (hermes_cli/kanban_parser.py:457, branché par hermes_cli/main.py:3341-3342) et
même gestionnaire (`kanban_command`, hermes_cli/kanban.py:139) que `hermes kanban`. Seul le
préambule de `hermes_cli.main.main` manque : il préparerait 1,3 Go de dépendances pour le
HERMES_HOME jetable de chaque essai. Exécuté par l'interpréteur de la passerelle, jamais par pytest.
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    sys.path.insert(0, sys.argv[1])
    from hermes_cli.kanban import build_parser, kanban_command

    analyseur = argparse.ArgumentParser(prog="hermes")
    build_parser(analyseur.add_subparsers(dest="command"))
    return int(kanban_command(analyseur.parse_args(sys.argv[2:])) or 0)


if __name__ == "__main__":
    sys.exit(main())

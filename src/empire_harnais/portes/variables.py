"""Les variables d'environnement qui font lancer un fichier ou une commande (porte du Tableau, W1).

Posées dans la commande (`BASH_ENV=f bash -c …`, `export GIT_PAGER=…`, `env ENV=f sh -c …`) :
- `BASH_ENV` : bash non interactif lit ce fichier avant tout (bash(1), INVOCATION) ; `ENV`, de
  même pour sh en mode POSIX ;
- une commande que lancent git ou les outils ordinaires : `GIT_PAGER`, `GIT_EDITOR`,
  `GIT_SSH_COMMAND`, `GIT_SSH`, `GIT_ASKPASS`, `SSH_ASKPASS`, `GIT_EXTERNAL_DIFF`,
  `GIT_SEQUENCE_EDITOR` (git(1), ENVIRONMENT VARIABLES), `PAGER`, `MANPAGER`, `EDITOR`,
  `VISUAL`, `LESSOPEN`, `LESSCLOSE`, `BROWSER`, `PROMPT_COMMAND` ;
- `NODE_OPTIONS` : `--require`, `-r`, `--import`, `--loader` chargent un module avant le code.
Le fichier est lu comme un script, la commande jugée comme une commande. Restent hors de
portée, écrits comme limites : `PYTHONPATH`, `PERL5OPT`, `RUBYOPT`, `LD_PRELOAD`,
`DYLD_INSERT_LIBRARIES`, et une variable posée dans un autre appel d'outil.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable

from .calcul import AFFECTATION
from .cibles import RIEN, Cible, Commande, Trouve

FICHIERS = {"BASH_ENV": "shell", "ENV": "shell"}
COMMANDES = frozenset(
    "GIT_PAGER GIT_EDITOR GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS SSH_ASKPASS GIT_EXTERNAL_DIFF "
    "GIT_SEQUENCE_EDITOR PAGER MANPAGER EDITOR VISUAL LESSOPEN LESSCLOSE BROWSER "
    "PROMPT_COMMAND".split()
)
OPTIONS_NODE = frozenset(
    {"--require", "-r", "--import", "--loader", "--experimental-loader"}
)


def _node(valeur: str) -> tuple[Cible, ...]:
    try:
        mots = shlex.split(valeur)
    except ValueError:
        return ()
    cibles = []
    for i, m in enumerate(mots):
        nom, _, attache = m.partition("=")
        if nom in OPTIONS_NODE:
            module = attache or (mots[i + 1] if i + 1 < len(mots) else "")
            cibles += (
                [Cible(module, "node")] if module.startswith((".", "/", "~")) else []
            )
    return tuple(cibles)


def lancees(mots: list[str], developper: Callable[[str], str]) -> Trouve:
    """Ce que les variables posées par les mots d'une commande simple font lancer."""
    trouve = RIEN
    for mot in mots:
        if not AFFECTATION.match(mot):
            continue
        nom, valeur = mot.split("=", 1)
        valeur = developper(valeur)
        if not valeur:
            continue
        if nom in FICHIERS:
            trouve += Trouve(cibles=(Cible(valeur, FICHIERS[nom]),))
        elif nom in COMMANDES:
            commande = valeur.lstrip("|")
            trouve += Trouve(commandes=(Commande(f"variable {nom}", commande, valeur),))
        elif nom == "NODE_OPTIONS":
            trouve += Trouve(cibles=_node(valeur))
    return trouve

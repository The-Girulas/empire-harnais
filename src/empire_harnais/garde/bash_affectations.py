"""Les affectations d'une commande, jugées (W4b, manque 2 du second Contrôleur de W4).

Une variable posée devant une commande (`VAR=valeur cmd`, `env VAR=valeur cmd`) peut faire
lancer un programme, ou écrire un fichier, par une lecture connue. Essais du 29 octobre 2026
dans un dossier d'essai (`[source privée]`, cas 2) : `GIT_EXTERNAL_DIFF`,
le trio `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>`, `GIT_CONFIG_VALUE_<n>`, `GIT_CONFIG_PARAMETERS`
(git(1), « ENVIRONMENT VARIABLES »), `LESSOPEN` (less(1), « INPUT PREPROCESSOR ») ont lancé
leur commande ; `GIT_TRACE` a écrit son fichier.

La règle, du côté du refus :
- une liste fermée de variables inoffensives (langue, fuseau, couleurs, taille du terminal)
  passe sans jugement ; une variable remise à sa valeur courante (`HOME="$HOME"`) aussi ;
- toute autre fait juger la commande par la règle des commandes inconnues, ses affectations
  comprises (`bash_outils.inconnue` : refusée si le texte nomme une zone) ;
- une variable dont la valeur est une commande (`GIT_EXTERNAL_DIFF`, `LESSOPEN`, `PAGER`...)
  voit sa valeur jugée comme une commande, depuis le dossier courant, même déclarée seule
  (`export GIT_EXTERNAL_DIFF=…`) ;
- git, avec une telle affectation, voit son dépôt jugé comme écrit, comme pour `git -c`.
"""

from __future__ import annotations

import re
import shlex

from empire_harnais.garde.bash_outils import Contexte, mots
from empire_harnais.garde.regles import Action

AFFECTATION = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
INOFFENSIVES = mots(
    "LANG LANGUAGE TZ NO_COLOR CLICOLOR CLICOLOR_FORCE FORCE_COLOR TERM COLORTERM COLUMNS"
) | mots("LINES PYTHONDONTWRITEBYTECODE PYTHONUNBUFFERED PYTHONIOENCODING")
_LOCALE = re.compile(r"^LC_[A-Z_]+$")
# Un lecteur de page qui ne lance rien d'autre.
PAGEURS = mots("GIT_PAGER PAGER MANPAGER")
PAGEURS_SURS = frozenset({"cat", ""})
# Les variables dont la valeur est une commande (git(1), less(1), bash(1) ; la même liste que
# la porte du Tableau, `portes/variables.py`, plus `GIT_PROXY_COMMAND`).
COMMANDES = (
    mots(
        "GIT_PAGER GIT_EDITOR GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS SSH_ASKPASS GIT_EXTERNAL_DIFF"
    )
    | mots(
        "GIT_SEQUENCE_EDITOR GIT_PROXY_COMMAND PAGER MANPAGER EDITOR VISUAL LESSOPEN LESSCLOSE"
    )
    | mots("BROWSER PROMPT_COMMAND")
)
# La valeur d'un réglage de git passé par l'environnement peut être une commande
# (`diff.external`, `core.pager`, `core.sshCommand`...).
_VALEUR_GIT = re.compile(r"^GIT_CONFIG_VALUE_\d+$")


def inoffensive(mot: str, ctx: Contexte) -> bool:
    """Vrai pour une affectation qui ne lance ni n'écrit rien."""
    nom, _, valeur = mot.partition("=")
    if nom in INOFFENSIVES or _LOCALE.match(nom):
        return True
    if nom in PAGEURS and valeur.strip() in PAGEURS_SURS:
        return True
    courante = ctx.env.get(nom)
    return courante is not None and ctx.developper(valeur) == courante


def a_juger(affectations: list[str], ctx: Contexte) -> list[str]:
    """Les affectations qui ne sont pas inoffensives."""
    return [a for a in affectations if not inoffensive(a, ctx)]


def _commandes_de(nom: str, valeur: str) -> list[str]:
    """Les commandes que porte la valeur d'une variable (aucune pour une variable ordinaire)."""
    if nom in COMMANDES or _VALEUR_GIT.match(nom):
        return [valeur.lstrip("|").replace("%s", "")]
    if nom == "GIT_CONFIG_PARAMETERS":  # 'cle'='valeur' 'cle2'='valeur2'
        try:
            elements = shlex.split(valeur)
        except ValueError:
            return [valeur]
        return [e.partition("=")[2] for e in elements]
    return []


def commandes_jugees(affectations: list[str], ctx: Contexte) -> list[Action]:
    """Chaque valeur qui est une commande, jugée comme une commande depuis le dossier courant."""
    actions: list[Action] = []
    for mot in affectations:
        nom, _, valeur = mot.partition("=")
        for commande in _commandes_de(nom, valeur):
            if commande.strip():
                actions += ctx.sous_shell(commande)
    return actions

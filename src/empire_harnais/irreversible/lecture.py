"""Lire le texte d'un lanceur comme le shell et le serveur le liront (W3, R64, reprise).

Le crochet ne voit que le texte d'un appel (terminal, execute_code, process_manage). Avant d'y
chercher une voie vers le Tableau (deblocage.py), il le lit comme ceux qui l'exécuteront :
- le shell retire une continuation de ligne (antislash puis fin de ligne), les antislashs et les
  guillemets, et joint les mots collés : `"unbl"ock`, `un''block` et `unbloc\\k` font
  `unblock` (prouvé dans un Hermes isolé par le Contrôleur de W3 : « Unblocked ») ;
- le serveur du Tableau route un chemin décodé (%XX), et curl retire les segments `.` et `..`
  avant d'envoyer : `kanban/./tasks`, `kanban/%74asks` et `kanban/x/../tasks` mènent aux cartes.
Ce qui reste illisible se dit : une substitution ou une indirection (`$`, accent grave, accolades,
jokers, redirection d'entrée, caractère de contrôle, `eval`, `exec`, `xargs`, `source`, un
interpréteur lancé sur un texte qu'on ne voit pas). Et un verbe de `hermes kanban` que le shell
bâtit (`${V}ock`, `unbl{o,}ck`, `$(printf …)`) est une voie douteuse.
"""

from __future__ import annotations

import re
from urllib.parse import unquote

CONTINUATION = re.compile(r"\\\r?\n")
RETIRES = re.compile(r"[\\'\"]")
DECODAGES_MAX = 3
BARRES = re.compile(r"(?<!:)/{2,}")
POINT = re.compile(r"/\.(?=[/\s?#]|$)")
POINT_POINT = re.compile(r"/[^/\s]+/\.\.(?=[/\s?#]|$)")

# Les signes d'un texte que le shell (ou l'interpréteur) complète à l'exécution.
INDIRECTION = re.compile(
    r"[$`<{}*?\[\]]|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]"
    r"|(?<![\w])(?:eval|exec|xargs|parallel|source|sh|bash|zsh|dash|ksh|fish"
    r"|python[\d.]*|perl|ruby|node|osascript)(?![\w])",
    re.IGNORECASE,
)

# Le mot `kanban` seul (pas `~/.hermes/kanban/…`, `kanban.db`, `kanban_unblock`).
KANBAN = re.compile(r"(?<![\w./-])kanban(?![\w.-])", re.IGNORECASE)
# Un mot que le shell ou l'interpréteur complète : substitution, accolades, joker, concaténation,
# format, caractère de contrôle (un retour arrière que le terminal applique).
BATI = re.compile(r"[$`*?\[\]{}()<+%\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
DOUTEUX = re.compile(r"[$`*?\[{]")
BORDS = ",;()[]"
OPTION_BOARD = "--board"  # la seule option de `hermes kanban` qui prend une valeur

# HTTP : la racine du Tableau, ses cartes, et les signes d'une méthode d'écriture.
RACINE_TABLEAU = "api/plugins/kanban"  # hermes_cli/web_server_dashboard.py:1185-1187
ROUTE_CARTES = RACINE_TABLEAU + "/tasks"  # plugin_api.py:692, 858
METHODE = re.compile(r"(?<![a-wyz0-9_])(?:patch|post|put|delete)(?![a-z0-9_])")
DONNEES = re.compile(
    r"(?:^|\s)(?:-[A-Za-z]*[dFT](?![\w-])|--(?:data[\w-]*|json|form[\w-]*|upload-file"
    r"|request|method|post-data|post-file|body-data|body-file)(?![\w-]))"
    r"|\b(?:data|method)\s*="
)


def comme_le_shell(texte: str) -> str:
    """Le texte après ce que le shell retire : continuations, antislashs, guillemets."""
    return RETIRES.sub("", CONTINUATION.sub("", texte))


def comme_le_serveur(texte: str) -> str:
    """Les chemins tels que le serveur les route : %XX décodés (jusqu'à trois fois), barres
    doublées réduites, segments `.` et `..` retirés."""
    lu = texte
    for _ in range(DECODAGES_MAX):
        decode = unquote(lu)
        if decode == lu:
            break
        lu = decode
    lu = BARRES.sub("/", lu)
    avant = None
    while avant != lu:
        avant = lu
        lu = POINT_POINT.sub("", POINT.sub("", lu))
    return lu


def indirection(texte: str) -> bool:
    """Vrai si le texte (lu comme le shell) porte une substitution ou une indirection."""
    return bool(INDIRECTION.search(texte))


def _action(suite: list[str]) -> str | None:
    """Le sous-verbe de `hermes kanban` dans les mots qui suivent `kanban` (options sautées)."""
    i = 0
    while i < len(suite) and suite[i].startswith("-") and suite[i] != "--":
        option = suite[i]
        i += 1
        if "=" not in option and len(option) > 2 and OPTION_BOARD.startswith(option):
            i += 1  # sa valeur
    if i < len(suite) and suite[i] == "--":
        i += 1
    return suite[i].strip(BORDS) if i < len(suite) else None


def verbe_bati(texte: str) -> bool:
    """Vrai si un `kanban` lancé par hermes (nommé, ou par un programme que le shell bâtit) a
    un sous-verbe que le shell bâtit : il peut devenir `unblock` sans que le texte le dise."""
    nomme_hermes = "hermes" in texte.lower()
    for trouve in KANBAN.finditer(texte):
        avant = texte[: trouve.start()].split()
        programme_bati = bool(avant) and bool(DOUTEUX.search(avant[-1]))
        if not (nomme_hermes or programme_bati):
            continue
        action = _action(texte[trouve.end() :].split())
        if action is not None and BATI.search(action):
            return True
    return False


def vise_les_cartes(texte: str) -> bool:
    """Vrai si ce texte (lu comme le shell) écrit, ou peut écrire, par HTTP sur les cartes :
    la route des cartes lue comme le serveur, ou la racine du Tableau avec une écriture."""
    route = comme_le_serveur(texte).lower()
    if ROUTE_CARTES in route:
        return True
    if RACINE_TABLEAU not in route:
        return False
    return bool(METHODE.search(route) or DONNEES.search(comme_le_serveur(texte)))

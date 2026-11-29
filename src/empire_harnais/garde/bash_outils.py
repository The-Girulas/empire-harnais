"""Outils de l'analyse Bash : le contexte, la lecture des arguments, les commandes inconnues."""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Collection, Mapping

from empire_harnais import chemins
from empire_harnais.garde import zones
from empire_harnais.garde.reglages import Reglages, absolu
from empire_harnais.garde.regles import PREFIXE_INCONNUE, Action

_GLOB = re.compile(r"[*?\[{]")
_VARIABLE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?")
# Un chemin absolu, en ~ ou en $HOME, qui commence en début de mot.
_CHEMIN = re.compile(r"(?<![\w.~/-])(?:~|\$\{?HOME\}?|/)[^\s'\"`;|&<>(){},]*")
_ALIAS = re.compile(r"^exec\s+\S*hermes\s+-p\s+([a-z0-9][a-z0-9_-]*)\s", re.M)
INSTALLEURS = frozenset("install uninstall sync add remove".split())
# Un nom de programme (premier mot, sans dossier) : rien qui ressemble à un texte libre.
_PROGRAMME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._+-]{0,63}$")


def mots(texte: str) -> frozenset[str]:
    return frozenset(texte.split())


def programme(nom: str) -> str:
    """Le nom d'un programme tel quel s'il en a la forme, sinon « ? » (pour le journal)."""
    return nom if _PROGRAMME.match(nom) else "?"


class Contexte:
    """Le dossier courant, les variables connues et le texte entier de la commande."""

    def __init__(self, reg: Reglages, cwd: str, env: dict[str, str], texte: str):
        self.reg, self.cwd, self.env, self.texte = reg, cwd, dict(env), texte
        self.profondeur = 0
        # Le premier mot tel qu'écrit de la commande en cours (`sed` ou `/x/gnubin/sed`, W4b).
        self.mot_programme = ""
        # Posés par `analyse` : juger un texte Bash, ou une commande simple, récursivement.
        self.analyser: Callable[[str, Contexte], list[Action]] | None = None
        self.simple: Callable[[list[str], list[str], Contexte], list[Action]] | None = (
            None
        )

    def sous_shell(self, texte: str) -> list[Action]:
        """Juge un texte Bash lancé dans un autre shell (`sh -c`, script d'un heredoc,
        substitution) : son `cd` et ses variables ne valent pas pour la suite de la commande."""
        if self.analyser is None:
            return []
        cwd, env = self.cwd, dict(self.env)
        try:
            return self.analyser(texte, self)
        finally:
            self.cwd, self.env = cwd, env

    def developper(self, mot: str) -> str | None:
        """Le mot, `~` et variables remplacés ; None s'il reste une variable inconnue."""
        if mot == "~" or mot.startswith("~/"):  # Bash développe ~ avec son $HOME
            mot = self.env.get("HOME", os.path.expanduser("~")) + mot[1:]
        elif mot.startswith("~"):
            mot = os.path.expanduser(mot)
        sortie = _VARIABLE.sub(lambda m: self.env.get(m.group(1), m.group(0)), mot)
        return None if "$" in sortie else sortie

    def cible(self, mot: str, detail: str) -> Action:
        """L'écriture sur un mot de la ligne de commande, résolu depuis le dossier courant."""
        brut = self.developper(mot)
        if brut is None:
            return Action("illisible", detail=f"{detail} : cible variable {mot}")
        m = _GLOB.search(brut)
        if m:  # un motif peut toucher tout ce qui est sous son préfixe fixe
            prefixe = brut[: m.start()]
            brut = (os.path.dirname(prefixe) or "/") if "/" in prefixe else "."
        return Action("ecriture", chemin=absolu(brut, self.cwd), detail=detail)


def redirection_inoffensive(op: str, cible: str) -> bool:
    """Une redirection qui n'écrit aucun fichier : une lecture (`<`), une copie de descripteur
    (`2>&1`, `>&-`), ou un périphérique (`/dev/null`, `/dev/stderr`...)."""
    if ">" not in op:
        return True
    if op.endswith("&") and (cible.isdigit() or cible == "-"):
        return True
    return cible == "/dev/null" or cible.startswith(
        ("/dev/std", "/dev/fd/", "/dev/tty")
    )


def positionnels(args: list[str], valeurs: frozenset[str] = frozenset()) -> list[str]:
    """Les arguments qui ne sont pas des options (valeurs des options connues sautées)."""
    sortie, i = [], 0
    while i < len(args):
        if args[i] == "--":
            return sortie + args[i + 1 :]
        if args[i].startswith("-") and args[i] != "-":
            i += 2 if args[i] in valeurs else 1
            continue
        sortie.append(args[i])
        i += 1
    return sortie


def valeur(args: list[str], *options: str) -> str | None:
    """La valeur de la première option trouvée (`-o x`, `--option=x`)."""
    for i, a in enumerate(args):
        for o in options:
            if a == o and i + 1 < len(args):
                return args[i + 1]
            if o.startswith("--") and a.startswith(o + "="):
                return a.split("=", 1)[1]
    return None


def apres_options(args: list[str], valeurs: frozenset[str]) -> list[str]:
    """Les arguments à partir du premier qui n'est pas une option."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in valeurs else 1
    return args[i:]


def profil_alias(commande: str, reg: Reglages) -> str | None:
    """Un alias de profil : `~/.local/bin/<nom>` qui lance `hermes -p <profil>`.

    Hermes l'écrit ainsi : `exec <hermes> -p <profil> "$@"` (hermes_cli/profiles.py:541-559).
    """
    dossier = os.path.dirname(absolu(commande))
    if "/" in commande and not chemins.meme(dossier, reg.dossier_alias, si_doute=True):
        return None
    fichier = os.path.join(reg.dossier_alias, os.path.basename(commande))
    try:
        if not os.path.isfile(fichier) or os.path.getsize(fichier) > 4096:
            return None
        with open(fichier, encoding="utf-8", errors="replace") as f:
            m = _ALIAS.search(f.read())
    except OSError:
        return None
    return m.group(1) if m else None


def programme_lance(
    mot: str, connus: Collection[str], env: Mapping[str, str], cwd: str
) -> str:
    """Le nom connu du programme que le shell lancerait pour `mot`, sinon son nom tel quel.

    Le shell cherche `HERMES` dans le PATH comme un fichier : sur un volume qui confond les
    casses, c'est `hermes` (même inode). Un nom écrit dans une autre casse que l'un des `connus`
    est donc ce programme si le fichier trouvé est le même (identité, `chemins.meme`) ; s'il
    n'est trouvé nulle part, la règle des dossiers du PATH tranche, et le doute le confond
    (sens du refus : il sera jugé comme le programme connu). Aucune supposition sur le disque.
    """
    nom = os.path.basename(mot)
    if nom in connus:
        return nom
    candidats = sorted(k for k in connus if k.casefold() == nom.casefold())
    if not candidats:
        return nom
    if "/" in mot:
        dossiers = [os.path.dirname(absolu(mot, cwd))]
    else:
        brut = env.get("PATH", os.defpath)
        dossiers = [absolu(d or ".", cwd) for d in brut.split(os.pathsep)]
    return _dans_les_dossiers(nom, candidats, dossiers) or nom


def _dans_les_dossiers(
    nom: str, candidats: list[str], dossiers: list[str]
) -> str | None:
    for d in dossiers:
        lance = os.path.join(d, nom)
        if os.path.isfile(lance):  # le premier trouvé est celui que le shell lance
            meme = (
                k
                for k in candidats
                if chemins.meme(lance, os.path.join(d, k), si_doute=True)
            )
            return next(meme, None)
    if any(chemins.regle(d).casse is not False for d in dossiers):
        return candidats[0]
    return None


def inconnue(
    nom: str, mots_: list[str], documents: list[str], ctx: Contexte
) -> list[Action]:
    """Une commande que le garde ne lit pas : refusée si elle mentionne une zone protégée.

    Le programme lancé (premier mot) peut vivre dans une zone protégée : le lancer est permis.
    """
    actions: list[Action] = []
    detail = f"{PREFIXE_INCONNUE} : {nom}"
    for texte in mots_[1:] + documents:
        morceaux, debut = (
            [],
            0,
        )  # le texte, moins les chemins qui expliquent leurs indices
        for m in _CHEMIN.finditer(texte):
            brut = ctx.developper(m.group())
            if not brut or brut in ("/", "~"):
                continue
            chemin = absolu(brut, ctx.cwd)
            if zones.classer_chemin(chemin, ctx.reg):
                actions.append(Action("ecriture", chemin=chemin, detail=detail))
            if _explique(m.group(), chemin, ctx.reg):
                morceaux.append(texte[debut : m.start()])
                debut = m.end()
        reste = " ".join([*morceaux, texte[debut:]])
        for indice in _indices(ctx.reg):
            if _nomme(indice, reste):
                actions.append(Action("mention", detail=f"{nom} : {indice}"))
    return actions + _installation(mots_, ctx)


def _nomme(indice: str, texte: str) -> bool:
    """L'indice y est un nom entier : sans lettre ni point collé devant, ni lettre après
    (`'/.hermes'`, oui ; la clé `chemins.hermes` ou `crontab_x`, non), sans tenir à la casse.
    Un indice à point de tête (`.hermes`) l'exige ; sans point, il en admet (W4)."""
    nom = indice.lstrip(".")
    tete = re.escape(indice[: len(indice) - len(nom)]) or r"\.*"
    motif = rf"(?<![\w.]){tete}{re.escape(nom)}(?![\w-])"
    return re.search(motif, texte, re.IGNORECASE) is not None


def _indices(reg: Reglages) -> list[str]:
    """Les noms qui désignent une zone protégée sans en écrire le chemin."""
    noms = {os.path.basename(reg.racine_hermes), "crontab"}
    noms |= {os.path.basename(s) for s in reg.services_demarrage}
    return sorted(n for n in noms if n)


def _explique(texte: str, chemin: str, reg: Reglages) -> bool:
    """Vrai si chaque indice que nomme `texte` est expliqué par son chemin résolu : il mène
    sous le lieu protégé qui porte ce nom (racine de Hermes, LaunchAgents...), où les zones
    ont déjà été jugées. `HOME+'/.hermes/x'` donne `/.hermes/x`, hors de la racine : l'indice
    reste dans le texte et la commande est refusée comme mention."""
    lieux = (reg.racine_hermes, *reg.services_demarrage, *reg.crontab_chemins)
    return all(
        any(i in lieu.casefold() and zones.sous(chemin, lieu) for lieu in lieux)
        for i in (n.casefold() for n in _indices(reg))
        if i in texte.casefold()
    )


def _installation(mots_: list[str], ctx: Contexte) -> list[Action]:
    """Lancer un programme d'une zone protégée est permis, pas y installer des paquets."""
    if not mots_ or "/" not in mots_[0] or not INSTALLEURS & set(mots_[1:]):
        return []
    chemin = absolu(ctx.developper(mots_[0]) or mots_[0], ctx.cwd)
    if not zones.classer_chemin(chemin, ctx.reg):
        return []
    dossier = os.path.dirname(chemin)
    return [Action("ecriture", chemin=dossier, detail="installation de paquets")]

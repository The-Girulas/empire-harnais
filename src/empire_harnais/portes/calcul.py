"""Les commandes calculées : du code que le shell fabrique à l'exécution (porte du Tableau).

`eval "$(echo aGVy… | base64 -d)"` décode « hermes kanban complete … » au moment de l'exécution :
ni l'analyseur du garde ni la lecture du texte n'y voient la commande. En séance de worker, la
porte refuse donc toute commande `terminal` où le découpage du garde (A4, `garde.bash.decouper`
et `garde.bash.substitutions`) voit du code calculé :
- `eval`, ou `source` et `.` sans fichier (`source <(…)`) ;
- un programme calculé : son nom garde une substitution ou une variable inconnue (`$X …`,
  `` `…` ``, `"$(printf …)" …`) ;
- un shell qui exécute son entrée (`… | sh`, `sh <(…)`, `bash -s`, `zsh -`), ou dont le script
  `-c`, relu, contient l'un de ces cas (`bash -c "$(…)"`) ;
- un interpréteur dont le code est calculé par le shell (`python3 -c "$(…)"`) ou lu sur son
  entrée (`… | python3`) ;
- `hermes` (ou un alias de profil) dont un argument est calculé, ou lancé par `xargs` ; un
  shell ou un interpréteur lancé par `xargs` dont le code vient des arguments.
Un programme écrit dans une autre casse (`SH`, `PYTHON3`, `HERMES`) est celui que le shell
lancerait : sur le Mac, le PATH le trouve comme `sh` (même inode) ; le nom se juge donc sur le
volume réel (`garde.bash_outils.programme_lance`, V2).
Chaque substitution est remplacée par un jeton `$…` avant le découpage : son rang (programme ou
argument) se lit alors comme celui d'un mot. Une variable connue de la séance
(`$HERMES_KANBAN_TASK`, `$HOME`) est développée, elle n'est pas calculée.

Un script écrit dans un fichier puis lancé (`bash f.sh`, `python3 f.py`) n'est pas un calcul : il
est lu avant de partir et jugé par la porte (`portes.scripts`, W1). Reste permis, limite écrite
dans `portes.tableau` : le calcul fait dans un interpréteur (`python3 -c` qui concatène ses
chaînes, `execute_code`).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from empire_harnais.garde.analyse import (
    MOTS_CLES,
    PREFIXES,
    PREFIXES_VALEURS,
    PROFONDEUR_MAX,
)
from empire_harnais.garde.bash import Simple, decouper, substitutions
from empire_harnais.garde.bash_outils import (
    apres_options,
    mots,
    positionnels,
    programme_lance,
)

JETON = "$EMPIRE_CALCUL"
VARIABLE = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?")
AFFECTATION = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELLS = mots("bash sh zsh dash ksh fish")
SOURCES = mots("source .")
# Les options qui portent le code, par interpréteur (la lettre finit le groupe : `-lc`, `-pe`).
OPTION_CODE = {
    "shell": re.compile(r"^-[a-zA-Z]*c$"),
    "python": re.compile(r"^-[a-zA-Z]*c$"),
    "perl": re.compile(r"^-[a-zA-Z]*[eE]$"),
    "ruby": re.compile(r"^-[a-zA-Z]*e$"),
    "node": re.compile(r"^(-[a-zA-Z]*[ep]|--eval|--print)$"),
    "osascript": re.compile(r"^-e$"),
    "php": re.compile(r"^-[a-zA-Z]*r$"),
}
SCRIPT_SUR_L_ENTREE = re.compile(r"^-[a-zA-Z]*s[a-zA-Z]*$")  # `bash -s`, `sh -es`
# Les options de xargs qui prennent une valeur (le programme lancé vient après).
FIXES = SOURCES | PREFIXES | mots("eval xargs env rtk hermes")
XARGS_VALEURS = mots(
    "-I -n -P -L -d -E -s -a --max-args --max-procs --delimiter --arg-file"
)


def _famille(nom: str) -> str | None:
    if nom in SHELLS:
        return "shell"
    if re.match(r"^python[0-9.]*$", nom):
        return "python"
    if nom in ("nodejs", "node"):
        return "node"
    return nom if nom in OPTION_CODE else None


def _connu(nom: str) -> bool:
    """Un nom que la porte reconnaît : sa casse compte selon le volume (Lecteur.nom)."""
    return nom in FIXES or _famille(nom) is not None


def masquer(texte: str) -> str:
    """Chaque substitution de premier rang `$(…)` ou `` `…` `` remplacée par le jeton."""
    for interne in substitutions(texte):
        for forme in (f"$({interne})", f"`{interne}`", f"$({interne}"):
            if forme in texte:
                texte = texte.replace(forme, JETON, 1)
                break
    return texte


@dataclass(frozen=True)
class Lecteur:
    """Lit une commande Bash de worker et dit ce qu'elle calcule à l'exécution."""

    environ: Mapping[str, str]
    est_hermes: Callable[[str], bool]

    def developper(self, mot: str) -> str:
        """Le mot, variables connues de la séance développées ; le jeton reste."""

        def valeur(m: re.Match) -> str:
            nom = m.group(1)
            garde = nom == JETON[1:] or nom not in self.environ
            return m.group(0) if garde else self.environ[nom]

        return VARIABLE.sub(valeur, mot)

    def nom(self, mot: str) -> str:
        """Le nom du programme que le shell lancerait pour `mot`, dans la casse des tables de
        la porte quand c'est le même fichier (jamais sur un volume qui distingue les casses)."""
        nom = os.path.basename(mot)
        bas = nom.lower()
        if nom == bas or not _connu(bas):
            return nom
        cwd = self.environ.get("PWD") or os.getcwd()
        return programme_lance(mot, {bas}, self.environ, cwd)

    def calcule(self, mot: str) -> bool:
        return "$" in self.developper(mot)

    def calculs(self, texte: str, profondeur: int = 0) -> list[str]:
        """Ce que la commande calcule à l'exécution ; vide si elle se lit telle quelle."""
        if profondeur >= PROFONDEUR_MAX:
            return ["commande imbriquée trop profond pour être lue"]
        manques = [
            m for i in substitutions(texte) for m in self.calculs(i, profondeur + 1)
        ]
        try:
            simples = decouper(masquer(texte))
        except ValueError:
            return manques  # illisible : la lecture du garde en juge
        for s in simples:
            manques += self._simple(s, _programme(s.mots, self.nom), profondeur)
        return manques

    def _simple(self, s: Simple, mots_: list[str], profondeur: int) -> list[str]:
        if not mots_:
            return []
        if self.calcule(mots_[0]):
            return ["programme calculé à l'exécution (substitution ou variable)"]
        tete, args = self.developper(mots_[0]), mots_[1:]
        nom = self.nom(tete)
        if nom == "eval":
            return ["eval exécute un texte calculé"]
        if nom in SOURCES and not positionnels(args):
            return [f"{nom} exécute un texte calculé"]
        if _famille(nom):
            return self._interprete(nom, s, args, profondeur)
        if self.est_hermes(tete) and any(self.calcule(a) for a in args):
            return ["hermes appelé avec un argument calculé"]
        if nom == "xargs":
            return self._xargs(args, profondeur)
        return []

    def _xargs(self, args: list[str], profondeur: int) -> list[str]:
        """`xargs` qui lance hermes, ou un interpréteur dont le code vient des arguments."""
        lance = apres_options(args, XARGS_VALEURS)
        if not lance:
            return []
        tete, reste = lance[0], lance[1:]
        if self.est_hermes(tete):
            return ["xargs fabrique les arguments de hermes"]
        famille = _famille(self.nom(tete))
        if famille is None:
            return []
        for k, a in enumerate(reste):
            if a == "--":
                break
            if OPTION_CODE[famille].match(a):
                if k + 1 >= len(reste) or "{}" in reste[k + 1]:
                    return [f"xargs fabrique le code de {tete}"]
                return self._code(famille, tete, reste[k + 1], profondeur)
        if _lit_son_entree(reste, famille):
            return [f"xargs lance {tete} sans code ni script écrits"]
        return []

    def _interprete(
        self, nom: str, s: Simple, args: list[str], profondeur: int
    ) -> list[str]:
        famille = _famille(nom) or "shell"
        # `sh < <(…)` : le garde lit `<(` comme cible de la redirection.
        if any(c.startswith(("<(", "(")) for op, c in s.redirections if "<" in op):
            return [f"{nom} exécute un <(…) calculé"]
        for i, a in enumerate(args):
            if a == "--":
                break
            if OPTION_CODE[famille].match(a) and i + 1 < len(args):
                return self._code(famille, nom, args[i + 1], profondeur)
        if not _lit_son_entree(args, famille):
            return []  # un fichier de script, écrit d'avance : limite dite
        return self._entree(famille, nom, s, profondeur)

    def _entree(self, famille: str, nom: str, s: Simple, profondeur: int) -> list[str]:
        """L'interpréteur lit son entrée : une chaîne ou un document en ligne se relisent,
        un fichier est un script écrit d'avance ; un tube ou un `<(…)` est calculé."""
        for op, cible in s.redirections:
            if op == "<<<":
                return self._code(famille, nom, cible, profondeur)
            if op == "<":
                return []
        if s.documents:
            return [
                m for d in s.documents for m in self._code(famille, nom, d, profondeur)
            ]
        return [f"{nom} exécute son entrée (tube ou <(…))"]

    def _code(self, famille: str, nom: str, code: str, profondeur: int) -> list[str]:
        """Le code passé à l'interpréteur : relu s'il est en shell, sinon refusé s'il porte
        une substitution ou s'il est entier dans une variable inconnue. Le texte est lu brut :
        dans un document en ligne, Bash développe `$(…)` même entre apostrophes."""
        if famille == "shell":
            return self.calculs(code, profondeur + 1)
        variable = VARIABLE.fullmatch(code.strip()) and self.calcule(code)
        if JETON in code or "$(" in code or "`" in code or variable:
            return [f"{nom} exécute un code calculé par le shell"]
        return []


def _lit_son_entree(args: list[str], famille: str) -> bool:
    """Ni code ni fichier de script : l'interpréteur lit son entrée standard."""
    if famille == "shell":
        for a in args:
            if a == "--" or not a.startswith("-"):
                break
            if SCRIPT_SUR_L_ENTREE.match(a):
                return True
    script = positionnels(args)
    return not script or script[0] == "-" or script[0].startswith(("/dev/", "/proc/"))


def _programme(
    mots_: list[str], lire_nom: Callable[[str], str] = os.path.basename
) -> list[str]:
    """La commande simple sans affectations de tête, mots-clés ni préfixes (sudo, env, nohup)."""
    while mots_:
        nom = lire_nom(mots_[0])
        if AFFECTATION.match(mots_[0]) or nom in MOTS_CLES:
            mots_ = mots_[1:]
        elif nom in PREFIXES:
            mots_ = apres_options(mots_[1:], PREFIXES_VALEURS)
            if nom == "timeout" and mots_:
                mots_ = mots_[1:]
        elif nom == "env":
            mots_ = apres_options(mots_[1:], mots("-u -C -S"))
        elif nom == "rtk":
            mots_ = mots_[2:] if mots_[1:2] == ["proxy"] else mots_[1:]
        else:
            return mots_
    return mots_

"""`make` vu de la porte du Tableau : les recettes du Makefile, rendues en shell (W1, R02).

GNU make lit `GNUmakefile`, `makefile` puis `Makefile` dans le dossier (`-C`), ou le fichier de
`-f`, et ceux de la variable `MAKEFILES` ; il suit `include`. Chaque ligne de recette (qui
commence par une tabulation, ou après `;` sur la ligne de la règle) part dans `/bin/sh`, préfixes
`@`, `-`, `+` ôtés, après le développement des variables de make (GNU make, « Recipe Syntax »,
« How to Use Variables »). `$(shell …)` et `!=` lancent une commande au développement.

La porte rend chaque recette en shell : `$$` devient `$`, `$(NOM)` et `${NOM}` prennent leur
valeur (ligne de commande, fichier, environnement, défauts de make), `$@` et les autres
automatiques un mot neutre, `$(MAKE)` devient `make`. Une fonction ou une variable inconnue
devient un calcul (`$EMPIRE_CALCUL`) : en tête de commande, la lecture du calcul la refuse.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

from empire_harnais.garde.bash_outils import mots

from .calcul import JETON
from .cibles import RIEN, Commande, Trouve

NOMS = ("GNUmakefile", "makefile", "Makefile")
FICHIERS_MAX = 16
PROFONDEUR_MAX = 8
AUTOMATIQUES = frozenset("@ < ^ ? * + | % @D @F <D <F ^D ^F *D *F ?D ?F %D %F".split())
DEFAUTS = {
    "MAKE": "make", "SHELL": "/bin/sh", "CC": "cc", "CXX": "c++", "CPP": "cc -E",
    "RM": "rm -f", "AR": "ar", "AS": "as", "LD": "ld", "LEX": "lex", "YACC": "yacc",
    "ARFLAGS": "rv", "CFLAGS": "", "CXXFLAGS": "", "CPPFLAGS": "", "LDFLAGS": "",
    "LDLIBS": "", "MAKEFLAGS": "",
}  # fmt: skip
DEFINITION = re.compile(
    r"^\s*(?:(?:override|export|private)\s+)*([A-Za-z_][\w.-]*)\s*(::?=|:::=|\?=|\+=|!=|=)\s*(.*)$"
)
INCLUSION = re.compile(r"^\s*-?s?include\s+(.+)$")
REGLE_EN_LIGNE = re.compile(r"^[^\t#=:][^=]*?:(?!=)[^;]*;(.*)$")
VALEURS = mots("-f --file --makefile -C --directory -I --include-dir -o -W -j -l")


def valeur_d_option(
    args: list[str], i: int, courte: str, longues: tuple[str, ...]
) -> tuple[str | None, int]:
    """La valeur de l'option `args[i]` si c'est elle (`-C d`, `-Cd`, `--directory=d`), et le
    nombre de mots qu'elle prend ; (None, 1) sinon."""
    a, suivant = args[i], args[i + 1] if i + 1 < len(args) else ""
    for longue in longues:
        if a == longue:
            return suivant, 2
        if a.startswith(longue + "="):
            return a.split("=", 1)[1], 1
    if a == courte:
        return suivant, 2
    if courte and a.startswith(courte) and not a.startswith("--"):
        return a[len(courte) :], 1
    return None, 1


def _options(args: list[str], cwd: Path) -> tuple[Path, list[Path], dict[str, str]]:
    dossier, fichiers, surcharges = cwd, [], {}
    i = 0
    while i < len(args):
        a = args[i]
        d, pas_d = valeur_d_option(args, i, "-C", ("--directory",))
        f, pas_f = valeur_d_option(args, i, "-f", ("--file", "--makefile"))
        if d is not None:
            dossier, i = dossier / os.path.expanduser(d), i + pas_d
            continue
        if f is not None:
            fichiers.append(Path(os.path.expanduser(f)))
            i += pas_f
            continue
        if "=" in a and not a.startswith("-"):
            nom, v = a.split("=", 1)
            surcharges[nom] = v
        i += 2 if a in VALEURS else 1
    return dossier, fichiers, surcharges


def _fermante(texte: str, debut: int) -> int:
    ouvrante = texte[debut]
    fermante = ")" if ouvrante == "(" else "}"
    profondeur = 0
    for j in range(debut, len(texte)):
        if texte[j] == ouvrante:
            profondeur += 1
        elif texte[j] == fermante:
            profondeur -= 1
            if profondeur == 0:
                return j
    return len(texte) - 1


class _Variables:
    def __init__(
        self, environ: Mapping[str, str], surcharges: dict[str, str], cwd: Path
    ):
        self.valeurs = {
            **DEFAUTS,
            **{k: v for k, v in environ.items()},
            "CURDIR": str(cwd),
        }
        self.surcharges = surcharges
        self.shells: list[str] = []

    def poser(self, nom: str, op: str, valeur: str) -> None:
        if nom in self.surcharges:
            return
        if op == "?=" and nom in self.valeurs and nom not in DEFAUTS:
            return
        if op == "+=":
            self.valeurs[nom] = (self.valeurs.get(nom, "") + " " + valeur).strip()
        elif op == "!=":
            self.shells.append(self.deployer(valeur))
            self.valeurs[nom] = JETON
        else:
            self.valeurs[nom] = valeur

    def _variable(self, corps: str, profondeur: int) -> str:
        if corps.startswith("shell "):
            self.shells.append(self.deployer(corps[6:], profondeur + 1))
            return JETON
        if corps in AUTOMATIQUES:
            return "cible"
        valeur = self.surcharges.get(corps, self.valeurs.get(corps))
        if valeur is None or profondeur >= PROFONDEUR_MAX:
            return JETON  # une fonction de make ou une variable inconnue : un calcul
        return self.deployer(valeur, profondeur + 1)

    def deployer(self, texte: str, profondeur: int = 0) -> str:
        sortie: list[str] = []
        i = 0
        while i < len(texte):
            c = texte[i]
            if c != "$" or i + 1 >= len(texte):
                sortie.append(c)
                i += 1
            elif texte[i + 1] == "$":
                sortie.append("$")
                i += 2
            elif texte[i + 1] in "({":
                fin = _fermante(texte, i + 1)
                sortie.append(self._variable(texte[i + 2 : fin], profondeur))
                i = fin + 1
            else:
                sortie.append(self._variable(texte[i + 1], profondeur))
                i += 2
        return "".join(sortie)


def _lignes(texte: str) -> list[str]:
    return texte.replace("\\\n", " ").splitlines()


def _sans_commentaire(ligne: str) -> str:
    return re.sub(r"(?<!\\)#.*$", "", ligne)


def recettes(textes: list[str], variables: _Variables) -> list[str]:
    """Les recettes des makefiles lus, rendues en shell, dans l'ordre."""
    bruts: list[str] = []
    for texte in textes:
        for ligne in _lignes(texte):
            if ligne.startswith("\t"):
                bruts.append(ligne[1:])
                continue
            ligne = _sans_commentaire(ligne)
            if m := DEFINITION.match(ligne):
                variables.poser(m.group(1), m.group(2), m.group(3).strip())
            elif m := REGLE_EN_LIGNE.match(ligne):
                bruts.append(m.group(1))
    rendues = [variables.deployer(b.lstrip().lstrip("@-+").lstrip()) for b in bruts]
    return rendues + variables.shells


def _inclus(texte: str, dossier: Path) -> list[Path]:
    trouves: list[Path] = []
    for ligne in _lignes(texte):
        if m := INCLUSION.match(_sans_commentaire(ligne)):
            trouves += [dossier / os.path.expanduser(x) for x in m.group(1).split()]
    return trouves


def _makefile(dossier: Path) -> list[Path]:
    """Le makefile que make prend dans `dossier`, sous son nom réel (sur un volume qui confond
    les casses, `makefile` trouve `Makefile` : c'est le même fichier)."""
    try:
        presents = set(os.listdir(dossier))
    except OSError:
        return []
    exacts = [dossier / n for n in NOMS if n in presents]
    return exacts[:1] or [dossier / n for n in NOMS if (dossier / n).is_file()][:1]


def lancer(ctx, args: list[str]) -> Trouve:
    """Ce que `make args` lance : ses recettes, en une commande par makefile lu."""
    dossier, fichiers, surcharges = _options(args, ctx.cwd)
    if not fichiers:
        fichiers = _makefile(dossier)
    fichiers = [f if f.is_absolute() else dossier / f for f in fichiers]
    fichiers += [Path(x) for x in (ctx.environ.get("MAKEFILES") or "").split()]
    textes, manques, vus = [], [], []
    while fichiers and len(vus) < FICHIERS_MAX:
        f = fichiers.pop(0)
        if f in vus or not f.is_file():
            continue
        vus.append(f)
        texte, manque = ctx.lire_texte(f)
        if manque:
            manques.append(f"make : {f.name} {manque}")
            continue
        textes.append(texte or "")
        fichiers += _inclus(texte or "", dossier)
    if not textes:
        return Trouve(manques=tuple(manques)) if manques else RIEN
    variables = _Variables(ctx.environ, surcharges, dossier)
    shell = "\n".join(recettes(textes, variables))
    nom = vus[0].name
    commande = Commande(nom, shell, "\n".join(textes), vus[0], dossier)
    return Trouve(commandes=(commande,), manques=tuple(manques))

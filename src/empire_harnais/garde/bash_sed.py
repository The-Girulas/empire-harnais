"""sed : `-i` lu comme le sed lancé le lit, et ce que son script écrit ou lance (W4b, voie (e)).

- BSD (macOS 14.8.4, /usr/bin/sed, `man sed`) : `sed [-Ealnru] [-e command] [-f command_file]
  [-I extension] [-i extension] [file ...]`. `-i` et `-I` prennent toujours leur valeur, collée
  ou au mot suivant : `sed -i '' …` n'a pas de suffixe. Les options s'arrêtent au premier
  positionnel. Essai du 29 octobre 2026 : `sed -i '' 's/^x$/y/' s1` change s1, sans copie.
- GNU (gsed 4.10, `gsed --help`) : `-i[SUFFIX]`, `--in-place[=SUFFIX]`, suffixe collé
  seulement ; sans `-e` ni `-f`, le premier positionnel est le script. Essai : `gsed -i ''
  's/x/y/' f` lit 's/x/y/' comme un fichier (« can't read s/x/y/ »).
- Le garde lit le sed que le shell lancerait (le PATH de la commande) : /usr/bin/sed sous
  Darwin, BSD ; `gsed` ou un chemin GNU (`gnubin`, `gnu-sed`), GNU ; sinon, les deux
  lectures, et chaque cible de l'une ou de l'autre est jugée.
- Le script écrit par `w fichier`, `W fichier` et le drapeau `s///w fichier` (les deux sed ;
  essai : s5 et s7 écrits) ; GNU lance une commande par `e commande` et le drapeau `s///e`
  (essai : s9 créé par gsed). Ces formes sont jugées dans les deux sed, par prudence.
"""

from __future__ import annotations

import os
import re
import sys

from empire_harnais.garde.bash_lectures import abrege
from empire_harnais.garde.bash_outils import Contexte, inconnue, mots
from empire_harnais.garde.regles import Action

# `w fichier` : le nom va jusqu'à la fin de la ligne (`man sed`, « w file »).
_ECRIT = re.compile(r"(?:^|(?<=[;{}\s\d$/!,gpiImMe]))[wW][ \t]+([^\n]+)")
_LANCE = re.compile(r"(?:^|(?<=[;{}\s\d$/!,]))e[ \t]+([^\n]+)")
_DRAPEAU_E = re.compile(r"/[gpiImM\d]*e[gpiImMw\d]*\s*(?:$|[;}\n])")
_GNU_VALEURS = mots("--expression --file --line-length")


def saveur(mot: str, ctx: Contexte) -> str:
    """« bsd », « gnu » ou « inconnue » : le sed que le shell lancerait pour `mot`."""
    if os.path.basename(mot) == "gsed":
        return "gnu"
    chemin = mot if "/" in mot else _dans_le_path(mot, ctx)
    if chemin is None:
        return "inconnue"
    reel = os.path.realpath(chemin)
    if "gnu" in reel.lower():
        return "gnu"
    if sys.platform == "darwin" and reel == "/usr/bin/sed":
        return "bsd"
    return "inconnue"


def _dans_le_path(nom: str, ctx: Contexte) -> str | None:
    for dossier in ctx.env.get("PATH", os.defpath).split(os.pathsep):
        chemin = os.path.join(dossier or ".", nom)
        if os.path.isfile(chemin):
            return chemin
    return None


def lire_bsd(args: list[str]) -> tuple[list[str], list[str], bool]:
    """(scripts, fichiers, en place), comme getopt de BSD : arrêt au premier positionnel."""
    scripts, en_place, a_script, i = [], False, False, 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        a = args[i]
        if a == "--":
            i += 1
            break
        pris = 0
        for k, lettre in enumerate(a[1:], start=1):
            if lettre in "efiI":
                valeur = a[k + 1 :] or (args[i + 1] if i + 1 < len(args) else "")
                pris = 0 if a[k + 1 :] else 1
                scripts += [valeur] if lettre == "e" else []
                a_script = a_script or lettre in "ef"
                en_place = en_place or lettre in "iI"
                break
        i += 1 + pris
    reste = args[i:]
    if not a_script and reste:
        scripts, reste = [reste[0]], reste[1:]
    return scripts, reste, en_place


def lire_gnu(args: list[str]) -> tuple[list[str], list[str], bool]:
    """(scripts, fichiers, en place), comme GNU : options partout, `-i` à suffixe collé."""
    scripts, pos, en_place, a_script, i = [], [], False, False, 0
    while i < len(args):
        a, suivant = args[i], args[i + 1 : i + 2]
        nom, egal, valeur = a.partition("=")
        pris = 0
        if a == "--":
            pos += args[i + 1 :]
            break
        if a.startswith("--"):
            en_place = en_place or abrege(nom, mots("--in-place"))
            if abrege(nom, _GNU_VALEURS):
                pris = 0 if egal else len(suivant)
                valeur = valeur if egal else "".join(suivant)
                scripts += [valeur] if abrege(nom, mots("--expression")) else []
                a_script = a_script or not abrege(nom, mots("--line-length"))
        elif a.startswith("-") and a != "-":
            for k, lettre in enumerate(a[1:], start=1):
                if lettre == "i":
                    en_place = True
                    break
                if lettre in "efl":
                    valeur = a[k + 1 :] or "".join(suivant)
                    pris = 0 if a[k + 1 :] else len(suivant)
                    scripts += [valeur] if lettre == "e" else []
                    a_script = a_script or lettre in "ef"
                    break
        else:
            pos.append(a)
        i += 1 + pris
    if not a_script and pos:
        scripts, pos = [pos[0]], pos[1:]
    return scripts, pos, en_place


def _script(script: str, ctx: Contexte) -> list[Action]:
    """Ce que le script de sed écrit (`w`, `W`, `s///w`) et lance (`e`, `s///e`)."""
    actions = [ctx.cible(m.group(1).strip(), "sed w") for m in _ECRIT.finditer(script)]
    for m in _LANCE.finditer(script):
        actions += ctx.sous_shell(m.group(1))
    if _DRAPEAU_E.search(script):
        texte = script.replace("\\/", "/")
        actions += inconnue("sed", ["sed", script, texte], [], ctx)
    return actions


def sed(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    genre = saveur(ctx.mot_programme or "sed", ctx)
    lectures = [lire_bsd(args)] if genre == "bsd" else []
    lectures += [lire_gnu(args)] if genre == "gnu" else []
    if genre == "inconnue":
        lectures = [lire_bsd(args), lire_gnu(args)]
    actions: list[Action] = []
    for scripts, fichiers, en_place in lectures:
        actions += [a for s in scripts for a in _script(s, ctx)]
        actions += [ctx.cible(f, "sed -i") for f in fichiers] if en_place else []
    return list(dict.fromkeys(actions))

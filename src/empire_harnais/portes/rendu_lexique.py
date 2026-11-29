"""Le texte d'une commande Bash tel que le shell le lit, sans rien exécuter (porte du Tableau, W1).

Les pièces de `portes.rendu` qui ne lisent que du texte :
- les chaînes `$'…'` d'ANSI-C décodées (bash(1), QUOTING), chaque `$NOM` écrit `${NOM}` pour que
  la fin du nom survive à la perte des guillemets (`"$B"kanban`), la barre inverse suivie d'un
  saut de ligne ôtée ;
- les accolades (bash(1), Brace Expansion : listes, imbrications, suites) ;
- la sortie d'un `printf` ou d'un `echo` dont aucun mot n'est calculé.
Séparées de `portes.rendu` à la seconde reprise de W1b (taille des fichiers, règle 7).
"""

from __future__ import annotations

import itertools
import re

ACCOLADES_MAX = 64
NOM = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SUITE = re.compile(r"^(-?\d+)\.\.(-?\d+)(?:\.\.(-?\d+))?$|^([A-Za-z])\.\.([A-Za-z])$")
ECHAPPES = {
    "a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r",
    "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?",
}  # fmt: skip
HEXA = {"x": 2, "u": 4, "U": 8}


# --- $'…' et $NOM ---


def _lire_ansi(texte: str, i: int) -> tuple[int, str]:
    """Décode `$'…'` à partir de `i` (après `$'`) ; rend l'indice après l'apostrophe finale."""
    sortie: list[str] = []
    while i < len(texte) and texte[i] != "'":
        if texte[i] != "\\" or i + 1 >= len(texte):
            sortie.append(texte[i])
            i += 1
            continue
        c = texte[i + 1]
        if c in HEXA:
            m = re.match(rf"[0-9A-Fa-f]{{1,{HEXA[c]}}}", texte[i + 2 :])
            sortie.append(chr(int(m.group(0), 16)) if m else "\\" + c)
            i += 2 + (len(m.group(0)) if m else 0)
        elif c in "01234567":
            m = re.match(r"[0-7]{1,3}", texte[i + 1 :])
            sortie.append(chr(int(m.group(0), 8) % 256))
            i += 1 + len(m.group(0))
        elif c == "c" and i + 2 < len(texte):
            sortie.append(chr(ord(texte[i + 2]) & 0x1F))
            i += 3
        else:
            sortie.append(ECHAPPES.get(c, "\\" + c))
            i += 2
    return i + 1, "".join(sortie)


def _entre_apostrophes(valeur: str) -> str:
    return "'" + valeur.replace("'", "'\\''") + "'"


def preparer(texte: str) -> str:
    """`$'…'` décodé et remis entre apostrophes ; `$NOM` écrit `${NOM}` ; une barre inverse
    suivie d'un saut de ligne ôtée, comme bash la retire (hors apostrophes, bash(1), QUOTING)."""
    sortie: list[str] = []
    i, etat = 0, ""
    while i < len(texte):
        c = texte[i]
        if etat == "'":
            etat = "" if c == "'" else etat
        elif c == "\\":
            sortie.append("" if texte[i + 1 : i + 2] == "\n" else texte[i : i + 2])
            i += 2
            continue
        elif etat == "" and texte.startswith("$'", i):
            i, valeur = _lire_ansi(texte, i + 2)
            sortie.append(_entre_apostrophes(valeur))
            continue
        elif c == "$" and (m := NOM.match(texte, i + 1)):
            sortie.append("${" + m.group(0) + "}")
            i = m.end()
            continue
        elif c == "'" and etat == "":
            etat = "'"
        elif c == '"':
            etat = "" if etat == '"' else '"'
        sortie.append(c)
        i += 1
    return "".join(sortie)


# --- les accolades ---


def _fermante(mot: str, debut: int) -> tuple[int, list[int]]:
    """La fin de l'accolade ouverte en `debut`, et les virgules de son premier niveau."""
    profondeur, virgules = 0, []
    for j in range(debut, len(mot)):
        if mot[j] == "{" and not (j > 0 and mot[j - 1] == "$"):
            profondeur += 1
        elif mot[j] == "}":
            profondeur -= 1
            if profondeur == 0:
                return j, virgules
        elif mot[j] == "," and profondeur == 1:
            virgules.append(j)
    return -1, []


def _suite(corps: str) -> list[str] | None:
    m = SUITE.match(corps)
    if not m:
        return None
    if m.group(4):
        a, b = ord(m.group(4)), ord(m.group(5))
        pas = 1 if b >= a else -1
        return [chr(x) for x in range(a, b + pas, pas)][:ACCOLADES_MAX]
    a, b = int(m.group(1)), int(m.group(2))
    pas = abs(int(m.group(3) or 1)) or 1
    pas = pas if b >= a else -pas
    suite = range(
        a, b + (1 if pas > 0 else -1), pas
    )  # une suite démesurée n'est pas déployée
    return [str(x) for x in itertools.islice(suite, ACCOLADES_MAX)]


def accolades(mot: str) -> list[str]:
    """Les mots que bash tire des accolades de `mot` ; `${…}` n'en est pas une."""
    for i, c in enumerate(mot):
        if c != "{" or (i > 0 and mot[i - 1] == "$"):
            continue
        fin, virgules = _fermante(mot, i)
        if fin < 0:
            return [mot]
        corps = mot[i + 1 : fin]
        bornes = [i, *virgules, fin]
        choix = (
            [mot[a + 1 : b] for a, b in itertools.pairwise(bornes)]
            if virgules
            else _suite(corps)
        )
        if choix is None:
            continue
        sortie: list[str] = []
        for x in choix:
            sortie += accolades(mot[:i] + x + mot[fin + 1 :])
            if len(sortie) >= ACCOLADES_MAX:
                break
        return sortie[:ACCOLADES_MAX]
    return [mot]


# --- printf et echo ---


def _printf(args: list[str]) -> str | None:
    if not args:
        return None
    formats, valeurs = args[0], list(args[1:])
    sortie, i = [], 0
    while i < len(formats):
        if formats[i] == "%" and i + 1 < len(formats):
            m = re.match(r"%[-+ #0]*\d*(?:\.\d+)?([a-zA-Z%])", formats[i:])
            if m and m.group(1) == "%":
                sortie.append("%")
            elif m:
                sortie.append(valeurs.pop(0) if valeurs else "")
            i += len(m.group(0)) if m else 1
            continue
        if formats[i] == "\\" and i + 1 < len(formats):
            sortie.append(ECHAPPES.get(formats[i + 1], formats[i + 1]))
            i += 2
            continue
        sortie.append(formats[i])
        i += 1
    return "".join(sortie)


def sortie_connue(mots: list[str]) -> str | None:
    """Ce qu'écrit `printf` ou `echo` dont aucun mot n'est calculé ; None sinon."""
    if not mots or any("$" in m for m in mots):
        return None
    if mots[0] == "printf":
        return _printf(mots[1:])
    if mots[0] == "echo":
        reste = mots[1:]
        while reste and reste[0] in ("-n", "-e", "-E", "-ne", "-en"):
            reste = reste[1:]
        return " ".join(reste)
    return None

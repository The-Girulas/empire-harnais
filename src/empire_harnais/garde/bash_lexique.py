"""Lire un texte Bash comme Bash et zsh le lisent (reprise de W4) : guillemets, barres obliques
inverses, commentaires, documents en ligne, substitutions et continuations de ligne.

Relevé le 29 octobre 2026 sur ce Mac (/bin/bash 3.2.57, /opt/homebrew/bin/bash 5.3.9,
/bin/zsh 5.9), sur des scripts qui n'écrivent rien (`[source privée]`) :
- le délimiteur d'un document est le mot entier, guillemets retirés ; une partie entre
  guillemets ou protégée par une barre oblique inverse le rend littéral (manuel de Bash,
  « Here Documents ») ; `$'...'` y est décodé ; `$"..."` vaut le texte pour Bash, `$` et le
  texte pour zsh ;
- le corps commence après la ligne logique (chaîne sur plusieurs lignes, ligne continuée) ;
  un `<<` dans un commentaire ou une arithmétique n'ouvre rien ;
- dans un corps non littéral, `\\` puis saut de ligne joint la ligne suivante avant la
  comparaison au délimiteur ; dans un corps littéral, non ;
- `$(` ouvre un nouveau contexte : Bash 5.3 et zsh y suivent guillemets, commentaires,
  documents, `${ }` et motifs de `case` (`complet`) ; Bash 3.2 guillemets et commentaires.

Chaque `fin_*` rend l'indice du caractère qui ferme la construction ouverte avant `j`, ou
`len(texte)` si elle n'est pas fermée : le reste du texte lui appartient (on juge plus).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Les métacaractères qui finissent un mot (manuel de Bash, « Definitions »).
METACARACTERES = " \t\n;&|()<>"
_ANSI = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n"}
_ANSI |= {"r": "\r", "t": "\t", "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?"}
_ANSI_RE = re.compile(
    r"\\(x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|[0-7]{1,3}|c.|.)", re.S
)


@dataclass(frozen=True)
class Delimiteur:
    """Le mot qui ferme un document : ses lectures possibles (Bash, zsh), littéral ou non,
    `<<-` (tabulations de tête retirées), et l'indice qui suit le mot."""

    candidats: frozenset[str]
    litteral: bool
    tabulations: bool
    fin: int


def _continuation_avant(texte: str, k: int, debut: int) -> bool:
    """Vrai si `texte[k-2:k]` est une barre oblique inverse non protégée puis un saut de ligne."""
    if k - 2 < debut or texte[k - 2 : k] != "\\\n":
        return False
    m = 0
    while k - 2 - m >= debut and texte[k - 2 - m] == "\\":
        m += 1
    return m % 2 == 1


def debut_de_mot(texte: str, j: int, debut: int = 0) -> bool:
    """Le caractère `j` commence un mot : rien avant lui, ou un métacaractère (les
    continuations de ligne, que Bash retire avant de lire, sont sautées)."""
    k = j
    while _continuation_avant(texte, k, debut):
        k -= 2
    return k <= debut or texte[k - 1] in METACARACTERES


def fin_de_ligne(texte: str, j: int) -> int:
    k = texte.find("\n", j)
    return len(texte) if k < 0 else k


def fin_simple(texte: str, j: int) -> int:
    k = texte.find("'", j)
    return len(texte) if k < 0 else k


def _fin_echappee(texte: str, j: int, fermant: str) -> int:
    """Le premier `fermant` non protégé par une barre oblique inverse (`$'...'`, accents)."""
    n = len(texte)
    while j < n:
        if texte[j] == "\\":
            j += 2
        elif texte[j] == fermant:
            return j
        else:
            j += 1
    return n


def fin_ansi(texte: str, j: int) -> int:
    return _fin_echappee(texte, j, "'")


def fin_accent(texte: str, j: int) -> int:
    return _fin_echappee(texte, j, "`")


def fin_doubles(texte: str, j: int, complet: bool = True) -> int:
    """Le `"` qui ferme une chaîne : `$(`, `${` et les accents graves y ouvrent un contexte."""
    n = len(texte)
    while j < n:
        c = texte[j]
        if c == "\\":
            j += 2
        elif c == '"':
            return j
        elif texte.startswith("$(", j):
            j = fin_dollar(texte, j, complet) + 1
        elif complet and texte.startswith("${", j):
            j = fin_accolade(texte, j + 2, simples=False) + 1
        elif c == "`":
            j = fin_accent(texte, j + 1) + 1
        else:
            j += 1
    return n


def fin_accolade(texte: str, j: int, simples: bool = True) -> int:
    """L'accolade qui ferme `${` ; entre guillemets doubles, l'apostrophe y est une lettre."""
    profondeur, n = 1, len(texte)
    while j < n:
        c = texte[j]
        if c == "\\":
            j += 2
            continue
        if c == "'" and simples:
            j = fin_simple(texte, j + 1) + 1
        elif c == '"':
            j = fin_doubles(texte, j + 1) + 1
        elif c == "`":
            j = fin_accent(texte, j + 1) + 1
        elif texte.startswith("$(", j):
            j = fin_dollar(texte, j) + 1
        elif texte.startswith("${", j):
            j = fin_accolade(texte, j + 2, simples) + 1
        else:
            if c == "{":
                profondeur += 1
            elif c == "}":
                profondeur -= 1
                if profondeur == 0:
                    return j
            j += 1
    return n


def fin_arith(texte: str, j: int) -> int:
    """La seconde parenthèse qui ferme `((` ou `$((` : on y compte les parenthèses."""
    profondeur, n = 2, len(texte)
    while j < n:
        c = texte[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            j = fin_simple(texte, j + 1)
        elif c == '"':
            j = fin_doubles(texte, j + 1)
        elif c == "(":
            profondeur += 1
        elif c == ")":
            profondeur -= 1
            if profondeur == 0:
                return j
        j += 1
    return n


def fin_dollar(texte: str, j: int, complet: bool = True) -> int:
    """La parenthèse qui ferme `$(` (ou `$((`) placé à l'indice `j`."""
    if texte.startswith("$((", j):
        return fin_arith(texte, j + 3)
    return fin_substitution(texte, j + 2, complet)


def mot_reserve(texte: str, j: int, debut: int = 0) -> str | None:
    """`case` ou `esac` en mot entier à l'indice `j`."""
    mot = texte[j : j + 4]
    if mot not in ("case", "esac") or not debut_de_mot(texte, j, debut):
        return None
    suite = texte[j + 4 : j + 5]
    return mot if suite == "" or suite in METACARACTERES else None


def est_document(texte: str, j: int) -> bool:
    """`<<` à l'indice `j`, qui n'est ni `<<<` ni la fin d'un `<<<`."""
    return (
        texte.startswith("<<", j)
        and not texte.startswith("<<<", j)
        and texte[j - 1 : j] != "<"
    )


def _saut_commun(texte: str, j: int, debut: int, complet: bool) -> int | None:
    """Ce que Bash 3.2 comme Bash 5.3 et zsh sautent dans une substitution : un caractère
    protégé, une chaîne, des accents graves, un commentaire, une substitution imbriquée."""
    c = texte[j]
    if c == "\\":
        return j + 2
    if c == "'":
        return fin_simple(texte, j + 1) + 1
    if c == '"':
        return fin_doubles(texte, j + 1, complet) + 1
    if c == "`":
        return fin_accent(texte, j + 1) + 1
    if c == "#" and debut_de_mot(texte, j, debut):
        return fin_de_ligne(texte, j)
    if texte.startswith("$(", j):
        return fin_dollar(texte, j, complet) + 1
    return None


def _saut_complet(texte: str, j: int, debut: int) -> int | None:
    """Ce que Bash 5.3 et zsh sautent en plus : `$'...'`, `${...}`, `((...))`."""
    if texte.startswith("$'", j):
        return fin_ansi(texte, j + 2) + 1
    if texte.startswith("${", j):
        return fin_accolade(texte, j + 2) + 1
    if texte.startswith("((", j) and debut_de_mot(texte, j, debut):
        return fin_arith(texte, j + 2) + 1
    return None


def fin_substitution(texte: str, j: int, complet: bool = True) -> int:
    """La `)` qui ferme `$(` ouvert juste avant `j`, dans son nouveau contexte."""
    debut, n = j, len(texte)
    profondeur = 1
    cas: list[int] = []  # la profondeur de chaque `case` ouvert
    attente: list[Delimiteur] = []  # les documents dont le corps suit la ligne
    while j < n:
        saut = _saut_commun(texte, j, debut, complet)
        if saut is None and complet:
            saut = _saut_complet(texte, j, debut)
        if saut is not None:
            j = saut
            continue
        c = texte[j]
        if complet and c == "\n" and attente:
            j, attente = apres_corps(texte, j + 1, attente), []
            continue
        if complet and est_document(texte, j):
            d = lire_delimiteur(texte, j + 2)
            attente = attente + [d] if d else attente
            j = d.fin if d else j + 2
            continue
        mot = mot_reserve(texte, j, debut) if complet else None
        if mot:
            cas = cas + [profondeur] if mot == "case" else cas[:-1]
            j += 4
            continue
        if c == "(":
            profondeur += 1
        elif c == ")" and not (cas and cas[-1] == profondeur):
            # Une `)` à la profondeur d'un `case` ouvert finit un motif, pas la substitution.
            profondeur -= 1
            if profondeur == 0:
                return j
        j += 1
    return n


def apres_corps(texte: str, j: int, attente: list[Delimiteur]) -> int:
    """L'indice qui suit les corps des documents en attente, lus à partir de `j`."""
    for d in attente:
        lu = fin_du_corps(texte, j, d)
        if lu is None:
            return len(texte)
        j = lu[1]
    return j


def _finit_par_continuation(ligne: str) -> bool:
    return (len(ligne) - len(ligne.rstrip("\\"))) % 2 == 1


def fin_du_corps(texte: str, j: int, d: Delimiteur) -> tuple[int, int] | None:
    """(début de la ligne du délimiteur, indice après elle), ou None si aucune ligne ne
    le porte. Dans un corps non littéral, une ligne continuée se joint à la suivante."""
    n = len(texte)
    while j <= n:
        fin = fin_de_ligne(texte, j)
        ligne = texte[j:fin]
        while not d.litteral and _finit_par_continuation(ligne) and fin < n:
            suite = fin_de_ligne(texte, fin + 1)
            ligne, fin = ligne[:-1] + texte[fin + 1 : suite], suite
        if (ligne.lstrip("\t") if d.tabulations else ligne) in d.candidats:
            return j, min(fin + 1, n)
        if fin >= n:
            return None
        j = fin + 1
    return None


def ansi_c(texte: str) -> str:
    """Le texte d'une chaîne `$'...'`, ses échappements décodés comme Bash."""

    def un(m: re.Match[str]) -> str:
        e = m.group(1)
        try:
            if e[0] in "xuU":
                return chr(int(e[1:], 16))
            if e[0] in "01234567":
                return chr(int(e, 8))
        except (ValueError, OverflowError):
            return m.group(0)
        if e[0] == "c" and len(e) == 2:
            return chr(ord(e[1]) & 0x1F)
        return _ANSI.get(e, m.group(0))

    return _ANSI_RE.sub(un, texte)


def _sans_echappements(texte: str) -> str:
    """Le texte entre guillemets doubles : `\\` y protège `$`, l'accent grave, `"`, `\\`."""
    return re.sub(r'\\([$`"\\])|\\\n', lambda m: m.group(1) or "", texte)


def _morceau(texte: str, j: int) -> tuple[tuple[str, str, str], bool, int] | None:
    """Un morceau du mot délimiteur : (lectures Bash, zsh, brute), entre guillemets, suite."""
    c, n = texte[j], len(texte)
    if c == "\\":
        if texte.startswith("\\\n", j):
            return ("", "", ""), False, j + 2
        s = texte[j + 1 : j + 2]
        return (s, s, s), True, j + 2
    if c == "'" or texte.startswith("$'", j):
        o = j + 1 if c == "'" else j + 2
        k = fin_simple(texte, o) if c == "'" else fin_ansi(texte, o)
        if k >= n:
            return None
        brut = texte[o:k]
        lu = brut if c == "'" else ansi_c(brut)
        return (lu, lu, brut), True, k + 1
    if c == '"' or texte.startswith('$"', j):
        o = j + 1 if c == '"' else j + 2
        k = fin_doubles(texte, o)
        if k >= n:
            return None
        s = _sans_echappements(texte[o:k])
        return (s, s if c == '"' else "$" + s, s), True, k + 1
    if c == "`" or texte.startswith(("$(", "${"), j):
        return (
            None  # une substitution dans le délimiteur : pas de document (on juge plus)
        )
    return (c, c, c), False, j + 1


def lire_delimiteur(texte: str, j: int) -> Delimiteur | None:
    """Le délimiteur écrit après `<<` (j : juste après `<<`), ou None s'il est illisible :
    le garde ne détache alors aucun corps, et juge ses lignes comme des commandes."""
    n = len(texte)
    tabulations = texte.startswith("-", j)
    j += tabulations
    while j < n and (texte[j] in " \t" or texte.startswith("\\\n", j)):
        j += 2 if texte[j] == "\\" else 1
    lectures: tuple[list[str], list[str], list[str]] = ([], [], [])
    litteral, debut = False, j
    while j < n and texte[j] not in METACARACTERES:
        lu = _morceau(texte, j)
        if lu is None:
            return None
        morceaux, guillemets, j = lu
        for liste, m in zip(lectures, morceaux):
            liste.append(m)
        litteral = litteral or guillemets
    if j == debut:
        return None
    candidats = frozenset("".join(liste) for liste in lectures)
    return Delimiteur(candidats, litteral, tabulations, j)


def sans_continuations(texte: str) -> str:
    """Le texte sans ses continuations de ligne (`\\` puis saut de ligne, retirés hors
    guillemets simples) ni ses commentaires (un `#` en début de mot, hors guillemets, jusqu'à
    la fin de la ligne) : ce que Bash lit avant de couper les mots."""
    sortie: list[str] = []
    n, j = len(texte), 0
    while j < n:
        c = texte[j]
        if c == "\\":
            if not texte.startswith("\\\n", j):
                sortie.append(texte[j : j + 2])
            j += 2
        elif c == "'" or texte.startswith("$'", j):
            k = fin_simple(texte, j + 1) if c == "'" else fin_ansi(texte, j + 2)
            sortie.append(texte[j : k + 1])
            j = k + 1
        elif c == '"':
            k = fin_doubles(texte, j + 1)
            sortie.append(re.sub(r"(?<!\\)((?:\\\\)*)\\\n", r"\1", texte[j : k + 1]))
            j = k + 1
        elif c == "#" and (not sortie or sortie[-1][-1] in METACARACTERES):
            j = fin_de_ligne(texte, j)
        else:
            sortie.append(c)
            j += 1
    return "".join(sortie)

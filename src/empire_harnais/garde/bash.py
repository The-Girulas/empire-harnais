"""Découper une commande Bash en commandes simples, sans l'exécuter.

Le découpage est volontairement prudent : un séparateur entre guillemets (« ; », « > »)
compte comme un vrai, ce qui ne peut que faire refuser à tort, jamais laisser passer.
Les documents en ligne (`<<EOF`) sont détachés et rattachés à leur commande ; les
substitutions `$(...)` et `` `...` `` sont rendues à part pour être jugées elles aussi.

Un document dont le délimiteur a une partie entre guillemets ou protégée (`<<'EOF'`,
`<<E'O'F`, `<<\\EOF`) est de la donnée : Bash n'y développe rien (manuel de Bash, « Here
Documents » : « If any part of word is quoted [...] the lines in the here-document are not
expanded »). Sans guillemets, Bash y exécute les substitutions, et l'apostrophe y est une
lettre (W4). La lecture des mots, des documents et des substitutions suit Bash et zsh
(`bash_lexique`, reprise de W4).
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field

from empire_harnais.garde.bash_lexique import (
    Delimiteur,
    debut_de_mot,
    est_document,
    fin_accent,
    fin_accolade,
    fin_ansi,
    fin_arith,
    fin_de_ligne,
    fin_dollar,
    fin_du_corps,
    fin_simple,
    lire_delimiteur,
    sans_continuations,
)

PONCTUATION = ";&|<>()\n"
# Le repère qui remplace, pour le découpage, le délimiteur d'un document lu (le caractère
# nul ne peut pas venir de la commande : `decouper` la refuse).
_REPERE = re.compile(r"^\x00(\d+)\x00$")


@dataclass
class Simple:
    """Une commande simple : ses mots, ses redirections, ses documents en ligne.

    `niveau` : les parenthèses ouvertes autour d'elle (`( )`, `$( )`, `<( )`, accents graves),
    chacune un sous-shell ; `isole` : un élément de tuyau ou une commande lancée en fond (`|`,
    `&`), qui tourne aussi dans un sous-shell. Un `cd` n'y vaut pas pour la suite (W4)."""

    mots: list[str] = field(default_factory=list)
    redirections: list[tuple[str, str]] = field(default_factory=list)
    documents: list[str] = field(default_factory=list)
    niveau: int = 0
    isole: bool = False


@dataclass(frozen=True)
class Document:
    """Le corps d'un document en ligne ; `litteral` si son délimiteur est entre guillemets."""

    corps: str
    litteral: bool


@dataclass(frozen=True)
class _Lu:
    """Un `<<` lu : la place de son délimiteur, et son corps (None si sa fin manque)."""

    mot: tuple[int, int]
    litteral: bool
    corps: str | None = None
    retrait: tuple[int, int] | None = None


def _sauter(texte: str, j: int) -> int | None:
    """Hors guillemets : ce qui se saute d'un bloc (protection, chaînes, commentaire,
    arithmétique, `${...}`). Un `$(` hors guillemets ne se saute pas : ses documents
    se lisent comme ceux de la commande."""
    c = texte[j]
    if c == "\\":
        return j + 2
    if c == "'":
        return fin_simple(texte, j + 1) + 1
    if texte.startswith("$'", j):
        return fin_ansi(texte, j + 2) + 1
    if c == "#" and debut_de_mot(texte, j):
        return fin_de_ligne(texte, j)
    if texte.startswith("$((", j):
        return fin_arith(texte, j + 3) + 1
    if texte.startswith("((", j) and debut_de_mot(texte, j):
        return fin_arith(texte, j + 2) + 1
    if texte.startswith("${", j):
        return fin_accolade(texte, j + 2) + 1
    return None


def _dans_doubles(texte: str, j: int) -> tuple[int, bool]:
    """Entre guillemets doubles : (indice suivant, chaîne fermée)."""
    c = texte[j]
    if c == "\\":
        return j + 2, False
    if c == '"':
        return j + 1, True
    if texte.startswith("$(", j):
        return fin_dollar(texte, j) + 1, False
    if texte.startswith("${", j):
        return fin_accolade(texte, j + 2, simples=False) + 1, False
    if c == "`":
        return fin_accent(texte, j + 1) + 1, False
    return j + 1, False


def _corps(
    texte: str, j: int, attente: list[tuple[Delimiteur, int]]
) -> tuple[list[_Lu], int]:
    """Les corps des documents en attente, lus à partir de `j` (début de la ligne qui suit la
    ligne logique). Un corps sans fin trouvée n'est pas détaché, ni ceux qui le suivent : ses
    lignes restent des commandes (prudence)."""
    lus: list[_Lu] = []
    for i, (d, debut_mot) in enumerate(attente):
        fin = fin_du_corps(texte, j, d)
        if fin is None:
            lus += [_Lu((debut_mot, e.fin), e.litteral) for e, debut_mot in attente[i:]]
            return lus, j
        corps = texte[j : fin[0]].removesuffix("\n")
        lus.append(_Lu((debut_mot, d.fin), d.litteral, corps, (j, fin[1])))
        j = fin[1]
    return lus, j


def _lire_documents(texte: str) -> list[_Lu]:
    """Chaque `<<` que Bash lit comme un document, dans l'ordre, avec son corps."""
    lus: list[_Lu] = []
    attente: list[tuple[Delimiteur, int]] = []
    doubles, j, n = False, 0, len(texte)
    while j < n:
        if doubles:
            j, ferme = _dans_doubles(texte, j)
            doubles = not ferme
            continue
        saut = _sauter(texte, j)
        if saut is not None:
            j = saut
        elif texte[j] == '"':
            doubles, j = True, j + 1
        elif texte[j] == "\n" and attente:
            nouveaux, j = _corps(texte, j + 1, attente)
            lus, attente = lus + nouveaux, []
        elif est_document(texte, j):
            d = lire_delimiteur(texte, j + 2)
            attente = attente + [(d, j + 2)] if d else attente
            j = d.fin if d else j + 2
        else:
            j += 1
    return lus + [_Lu((debut, d.fin), d.litteral) for d, debut in attente]


def _recomposer(texte: str, morceaux: list[tuple[int, int, str]]) -> str:
    """Le texte où chaque (début, fin) est remplacé par son texte, dans l'ordre."""
    sortie, curseur = [], 0
    for debut, fin, remplacement in sorted(morceaux):
        sortie += [texte[curseur:debut], remplacement]
        curseur = fin
    return "".join(sortie + [texte[curseur:]])


def documents(texte: str) -> tuple[str, list[Document]]:
    """(texte sans les corps des documents en ligne, documents dans l'ordre d'apparition)."""
    lus = _lire_documents(texte)
    retraits = [(*lu.retrait, "") for lu in lus if lu.retrait]
    trouves = [Document(lu.corps, lu.litteral) for lu in lus if lu.corps is not None]
    return _recomposer(texte, retraits), trouves


def detacher_documents(texte: str) -> tuple[str, list[str]]:
    """(texte sans les corps des documents en ligne, corps dans l'ordre d'apparition)."""
    reste, docs = documents(texte)
    return reste, [d.corps for d in docs]


def _avec_reperes(texte: str) -> tuple[str, list[str]]:
    """Le texte sans corps, chaque délimiteur lu remplacé par un repère numéroté, et le corps
    de chaque repère : un `<<` que Bash ne lit pas comme un document (arithmétique) ne prend
    ainsi jamais le corps d'un autre."""
    lus = _lire_documents(texte)
    morceaux = [(*lu.mot, f"\x00{k}\x00") for k, lu in enumerate(lus)]
    morceaux += [(*lu.retrait, "") for lu in lus if lu.retrait]
    return _recomposer(texte, morceaux), [lu.corps or "" for lu in lus]


def substitutions(texte: str, guillemets: bool = True) -> list[str]:
    """Le contenu des `$(...)` et `` `...` `` que Bash exécuterait, à juger à part.

    Comme Bash : rien ne s'exécute entre guillemets simples ; entre guillemets doubles,
    l'apostrophe est une lettre et les substitutions s'exécutent ; une barre oblique inverse
    hors guillemets simples protège le caractère qui suit. `guillemets=False` lit le corps
    d'un document en ligne sans guillemets, où les guillemets sont des lettres. La fin d'un
    `$(` se lit comme Bash 5.3 et zsh, et aussi comme Bash 3.2 quand il la lit plus tôt : les
    deux lectures sont jugées (reprise de W4).
    """
    vues = _substitutions(texte, guillemets, complet=True)
    return vues + [
        s for s in _substitutions(texte, guillemets, complet=False) if s not in vues
    ]


def _substitutions(texte: str, guillemets: bool, complet: bool) -> list[str]:
    trouvees: list[str] = []
    i, etat, n = 0, "", len(texte)
    while i < n:
        c = texte[i]
        if etat == "'":
            etat = "" if c == "'" else etat
        elif c == "\\":
            i += 1  # le caractère suivant est protégé
        elif guillemets and etat == "" and texte.startswith("$'", i):
            i = fin_ansi(texte, i + 2)
        elif guillemets and c == "'" and etat == "":
            etat = "'"
        elif guillemets and c == '"':
            etat = "" if etat == '"' else '"'
        elif texte.startswith("$(", i):
            fin = fin_dollar(texte, i, complet)
            if fin < n or complet:  # Bash 3.2 n'exécute pas un `$(` qu'il ne ferme pas
                trouvees.append(texte[i + 2 : fin])
            i = fin
        elif c == "`":
            fin = fin_accent(texte, i + 1)
            # Bash retire la barre oblique inverse devant `$`, l'accent grave et `\` avant
            # d'exécuter : des accents graves imbriqués s'écrivent ainsi (manuel de Bash,
            # « Command Substitution »).
            trouvees.append(re.sub(r"\\([$`\\])", r"\1", texte[i + 1 : fin]))
            i = fin
        i += 1
    return trouvees


def _jetons(texte: str) -> list[str]:
    lx = shlex.shlex(texte, posix=True, punctuation_chars=PONCTUATION)
    lx.whitespace = " \t\r"
    lx.whitespace_split = True
    lx.commenters = ""
    return list(lx)


def _operateur(jeton: str) -> bool:
    return bool(jeton) and all(c in PONCTUATION for c in jeton)


def _tuyau(jeton: str) -> bool:
    t = jeton.translate(str.maketrans("", "", "()\n"))
    return "|" in t and "||" not in t


def _en_fond(jeton: str) -> bool:
    t = jeton.translate(str.maketrans("", "", "()\n;"))
    return t == "&"


def _accents_en_parentheses(texte: str) -> str:
    """Les accents graves que Bash exécute ouvrent puis ferment une substitution : `$(` puis
    `)`, comme `$( )` lui-même (le mot `$` marque la place de la substitution : en tête, elle
    produit la commande ; en argument, une cible illisible, W4b). Ceux qui sont entre
    guillemets simples ou protégés restent des lettres."""
    sortie: list[str] = []
    etat, ouvert, i = "", False, 0
    while i < len(texte):
        c = texte[i]
        if etat == "'":
            etat = "" if c == "'" else etat
        elif c == "\\":
            sortie.append(texte[i : i + 2])
            i += 2
            continue
        elif c == "'" and etat == "":
            etat = "'"
        elif c == '"':
            etat = "" if etat == '"' else '"'
        elif c == "`":
            sortie.append(" ) " if ouvert else " $( ")
            ouvert = not ouvert
            i += 1
            continue
        sortie.append(c)
        i += 1
    return "".join(sortie)


def decouper(texte: str) -> list[Simple]:
    """Les commandes simples d'un texte Bash. Lève ValueError s'il est illisible (guillemet
    ouvert, caractère nul)."""
    if "\x00" in texte:
        raise ValueError("caractère nul dans la commande")
    texte, corps = _avec_reperes(texte)
    jetons = _jetons(_accents_en_parentheses(sans_continuations(texte)))
    simples: list[Simple] = []
    courante = Simple()
    niveau = 0
    i = 0
    while i < len(jetons):
        j = jetons[i]
        if not _operateur(j) or "(" in j or ")" in j or not (set(j) & set("<>")):
            if _operateur(j):
                courante.isole = courante.isole or _tuyau(j) or _en_fond(j)
                simples.append(courante)
                niveau = max(0, niveau + j.count("(") - j.count(")"))
                courante = Simple(niveau=niveau, isole=_tuyau(j))
            else:
                courante.mots.append(j)
            i += 1
            continue
        cible = jetons[i + 1] if i + 1 < len(jetons) else ""
        if j.startswith("<<") and not j.startswith("<<<"):
            m = _REPERE.match(cible)
            courante.documents.append(corps[int(m.group(1))] if m else "")
        else:
            courante.redirections.append((j, cible))
        i += 2
    simples.append(courante)
    return [s for s in simples if s.mots or s.redirections]

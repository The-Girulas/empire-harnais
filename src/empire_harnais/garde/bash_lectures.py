"""Des lectures que le garde sait reconnaître (W4) : awk sans redirection ni system, et les
options d'écriture des commandes de lecture (`sort -o`, `uniq in out`, `less -o`...), qui
écrivent comme une redirection, entières ou abrégées. gitleaks se lit dans `bash_gitleaks`.

Le doute refuse toujours : un programme awk que le garde ne lit pas en entier retombe sur la
règle des commandes inconnues (`bash_outils.inconnue` : refusées dès qu'elles nomment une
zone protégée).
"""

from __future__ import annotations

import re

from empire_harnais.garde.bash_outils import Contexte, inconnue, mots, positionnels
from empire_harnais.garde.regles import Action

AWKS = mots("awk gawk mawk nawk")
# Les options d'awk qui ne font que lire (awk de macOS, `man awk` : -F fs, -v var=value,
# -safe, -V, --version). Toute autre (gawk -i inplace, -f, -e, --dump-variables...) : doute.
_AWK_VALEURS = ("-F", "-v")
_AWK_DRAPEAUX = mots("-safe -V --version")
# Avant une barre oblique, ce qui annonce une expression régulière plutôt qu'une division.
_AVANT_REGEX = set("({,;!~&|=+-*%<>?:\n}")
_IDENT = re.compile(r"[A-Za-z_]\w*")
_SYSTEM = re.compile(r"\bsystem\s*\(")


def awk_lit_seulement(args: list[str], ajout: bool = False) -> bool:
    """Vrai si `awk <args>` ne fait que lire : options connues, programme en ligne de commande,
    sans `system`, sans tuyau, sans redirection d'une instruction `print` ou `printf`.

    `ajout` : des mots seront ajoutés à la fin (xargs) ; sans programme dans `args`, le premier
    deviendrait le programme, que le garde ne voit pas (W4b)."""
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            i += 1
            break
        if a in _AWK_VALEURS:
            i += 2
        elif a.startswith(_AWK_VALEURS) or a in _AWK_DRAPEAUX:
            i += 1
        elif a.startswith("-") and a != "-":
            return False
        else:
            break
    if i >= len(args):
        return not ajout  # aucun programme : awk n'exécute rien, sauf s'il le reçoit
    return programme_awk_lit_seulement(args[i])


def programme_awk_lit_seulement(texte: str) -> bool:
    """Le texte d'un programme awk, chaînes et expressions régulières retirées, ne contient ni
    `system(`, ni tuyau (`|`, hors `||`), ni directive de gawk (`@load`), ni redirection d'un
    `print` ou d'un `printf` (un `>` hors parenthèses dans l'instruction : la grammaire d'awk
    y lit une redirection ; ailleurs, c'est une comparaison)."""
    nettoye = _sans_litteraux(texte)
    if nettoye is None or _SYSTEM.search(nettoye) or "@" in nettoye:
        return False
    if "|" in nettoye.replace("||", ""):
        return False
    return not _redirige_un_print(nettoye)


def _sans_litteraux(texte: str) -> str | None:
    """Le programme sans le contenu de ses chaînes et de ses expressions régulières ; None si
    l'une n'est pas fermée sur sa ligne (awk refuserait le programme, le garde doute)."""
    sortie: list[str] = []
    precedent = ""
    i = 0
    while i < len(texte):
        c = texte[i]
        if c == '"' or (c == "/" and (precedent in _AVANT_REGEX or precedent == "")):
            fin = _fin_litteral(texte, i)
            if fin is None:
                return None
            sortie.append(c + c)
            precedent = c
            i = fin + 1
            continue
        sortie.append(c)
        if not c.isspace() or c == "\n":
            precedent = c
        i += 1
    return "".join(sortie)


def _fin_litteral(texte: str, debut: int) -> int | None:
    """L'indice du guillemet ou de la barre qui ferme le littéral ouvert à `debut`."""
    fermant, crochet = texte[debut], False
    j = debut + 1
    while j < len(texte):
        c = texte[j]
        if c == "\n":
            return None
        if c == "\\":
            j += 2
            continue
        if fermant == "/" and c == "[":
            crochet = True
        elif fermant == "/" and c == "]":
            crochet = False
        elif c == fermant and not crochet:
            return j
        j += 1
    return None


def _redirige_un_print(texte: str) -> bool:
    """Vrai si un `>` suit un `print` ou un `printf` dans la même instruction, hors des
    parenthèses ouvertes après lui."""
    profondeur, dans_print, niveau = 0, False, 0
    i = 0
    while i < len(texte):
        m = _IDENT.match(texte, i)
        if m:
            if m.group() in ("print", "printf"):
                dans_print, niveau = True, profondeur
            i = m.end()
            continue
        c = texte[i]
        if c == "(":
            profondeur += 1
        elif c == ")":
            profondeur -= 1
        elif c in ";\n{}":
            dans_print = False
        elif c == ">" and dans_print and profondeur <= niveau:
            return True
        i += 1
    return False


def awk(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    if awk_lit_seulement(args):
        return []
    # `-f -` ou `-f /dev/stdin` : le programme vient de l'entrée standard, donc d'ailleurs
    # dans le texte (W4b ; essai : `echo 'BEGIN{print "x" > "<f>"}' | awk -f -` écrit <f>).
    fichiers = valeurs_option(args, "f", mots("--file"))
    if any(f in ("-", "/dev/stdin") or f.startswith("/dev/fd/") for f in fichiers):
        return inconnue("awk", ["awk", ctx.texte], docs, ctx)
    return inconnue("awk", ["awk"] + args, docs, ctx)


# gitleaks se lit dans `bash_gitleaks` (reprise de W4 : `--log-opts` passe ses mots à
# `git log`, dont `--output` écrit).


# Des commandes de lecture qui savent aussi écrire, relevées le 29 octobre 2026 dans leur
# aide sur ce Mac : `sort -o outfile`, `-T tmpdir`, `--compress-program program` (sort de
# macOS) ; `uniq [input [output]]` ; `xxd [infile [outfile]]` ; `less -o|-O file`,
# `--log-file`, `--LOG-FILE` (`more` est `less`) ; `file -C` (compile la base magique dans le
# dossier courant) ; `tree -o file` ; `rg --pre command` lance un programme par fichier.
# Une option longue se donne aussi par un préfixe non ambigu : sort et file la lisent par
# getopt_long (essai du 29 octobre : `sort --outp=f` et `sort --o=f` écrivent f, `file --comp`
# compile dans le dossier courant) ; less aussi (`man less` : « A long option name may be
# abbreviated as long as the abbreviation is unambiguous », et d'un nom en capitales, seule la
# première lettre doit l'être). rg, non (essai : « unrecognized flag --pr »).
SORTIE_POSITIONNELLE = mots("uniq xxd")  # la sortie est le second positionnel
_XXD_VALEURS = mots("-c -cols -g -groupsize -l -len -o -offset -s -seek -n -name")


def abrege(nom: str, longues: frozenset[str], casse: bool = True) -> bool:
    """`nom` (sans `=valeur`) désigne l'une des `longues` : le nom entier ou l'un de ses
    préfixes. Un préfixe ambigu fait échouer la commande : le prendre pour l'option ne fait
    que juger plus. `casse=False` compare sans tenir à la casse (less)."""
    if not nom.startswith("--") or len(nom) < 3:
        return False
    if casse:
        return any(longue.startswith(nom) for longue in longues)
    return any(longue.lower().startswith(nom.lower()) for longue in longues)


def valeurs_option(
    args: list[str], lettre: str, longues: frozenset[str], casse: bool = True
) -> list[str]:
    """Les valeurs d'une option courte (seule, groupée `-uo f`, collée `-of`) ou longue
    (entière ou abrégée, `--outp=f`, `--outp f`)."""
    trouvees: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            break
        nom, egal, val = a.partition("=")
        if abrege(nom, longues, casse):
            if egal:
                trouvees.append(val)
            elif i + 1 < len(args):
                trouvees.append(args[i + 1])
                i += 1
        elif a.startswith("-") and not a.startswith("--") and lettre in a[1:]:
            j = a.index(lettre, 1)
            if j < len(a) - 1:
                trouvees.append(a[j + 1 :])
            elif i + 1 < len(args):
                trouvees.append(args[i + 1])
                i += 1
        i += 1
    return trouvees


def _une_option(args: list[str], longues: frozenset[str]) -> bool:
    return any(abrege(a.partition("=")[0], longues) for a in args)


def lecture_qui_execute(nom: str, args: list[str]) -> bool:
    """Vrai si l'option lance un autre programme, que le garde ne voit pas."""
    if nom == "sort":
        return _une_option(args, mots("--compress-program"))
    if nom == "rg":
        return any(a == "--pre" or a.startswith("--pre=") for a in args)
    return False


def sorties_de_lecture(nom: str, args: list[str]) -> list[str]:
    """Les fichiers qu'une commande de lecture écrit avec ces options (souvent aucun)."""
    if nom == "sort":
        return valeurs_option(args, "o", mots("--output")) + valeurs_option(
            args, "T", mots("--temporary-directory")
        )
    if nom in ("less", "more"):
        # --log-file (-o) et --LOG-FILE (-O) : le nom long se lit sans tenir à la casse.
        journal = valeurs_option(args, "o", mots("--log-file"), casse=False)
        return journal + valeurs_option(args, "O", frozenset())
    if nom == "tree":
        return valeurs_option(args, "o", frozenset())
    if nom == "uniq":
        return positionnels(args, mots("-f -s"))[1:2]
    if nom == "xxd":
        return positionnels(args, _XXD_VALEURS)[1:2]
    if nom == "file" and (
        _une_option(args, mots("--compile"))
        or any(a.startswith("-") and not a.startswith("--") and "C" in a for a in args)
    ):
        return ["."]
    return []


def lecture(nom: str, args: list[str], docs: list[str], ctx: Contexte) -> list[Action]:
    """Une commande de LECTURE : rien, sauf les fichiers que ses options écrivent."""
    if lecture_qui_execute(nom, args):
        return inconnue(nom, [nom] + args, docs, ctx)
    return [ctx.cible(c, f"{nom} sortie") for c in sorties_de_lecture(nom, args) if c]

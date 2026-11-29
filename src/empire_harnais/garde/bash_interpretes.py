"""Les programmes qui lisent leur code ailleurs que dans leurs mots (W4b, voies (a) et (b)).

(a) Un interpréteur sans programme dans ses mots le lit sur son entrée standard : un tuyau, un
    document en ligne, une chaîne `<<<`, une substitution de processus `<( )`, ou les noms `-`,
    `/dev/stdin`, `/dev/fd/<n>`. Le programme est alors ailleurs dans le texte : la commande
    est jugée sur le texte entier, comme un shell qui lit un tuyau. Un programme donné en
    argument (`python3 -c`, `perl -e`, un fichier de script) garde la règle des commandes
    inconnues sur ses mots : l'entrée standard n'y est que de la donnée.
(b) `eval` réanalyse tout ce qu'il reçoit : un code qui sort d'une substitution ou d'une
    variable inconnue fait juger le texte entier ; une variable connue est développée, puis
    jugée. `sh -c` dont le script contient une substitution : texte entier aussi.

Essais du 29 octobre 2026 dans un dossier d'essai (`[source privée]`,
cas 3a et 3b) : python3 (tuyau, heredoc, `<<<`, `<( )`, `-`, `/dev/stdin`), perl, ruby, node,
`awk -f -`, `ed` ont écrit leur témoin ; tclsh, osascript, `bash /dev/stdin`, `source
/dev/stdin`, zsh, `eval "$(…)"`, `bash -c "$(…)"`, `eval "$C"` et `$C` ont lancé `touch`.
Options relevées dans l'aide de chaque programme sur ce Mac (`python3 --help`, `perl -h`,
`ruby -h`, `node --help`, `osascript` (man), `make --help`, `man at`, `man ed`, `man vim`).

Seconde reprise de W4b (essais du 29 octobre 2026, `[source privée]`) :
- perl 5.34.1 (`perl -h`) : `-0` et `-l` prennent des chiffres collés, puis la grappe continue ;
  `-C -D -i -x -F -M -m -V` prennent le reste de la grappe et jamais le mot suivant (essai :
  `perl -M strict -e 1` échoue, code 25) ; `-I` prend le reste ou le mot suivant (essai : `-I /tmp`
  passe). `-Mstrict` n'est donc pas `-i` (essai : `… | perl -Mstrict` et `perl -l - mot` ont
  supprimé leur témoin), et une édition en place n'exempte pas le programme (`perl -i -e
  'unlink …' f` a supprimé le sien) : il est toujours jugé.
- Les shells : chaque lettre `o`, `O` (Bash, zsh, ksh : `±o option`, `±O shopt`) ou `R` (ksh :
  `-R file`) d'une grappe prend le mot suivant, comme `--rcfile`, `--init-file` (Bash) et
  `--emulate` (zsh) ; le script de `-c` est le premier positionnel, où que soit `c` dans sa
  grappe (`man bash`, `man zsh`, `man ksh` ; essai : `… | bash -o pipefail`, `-euo pipefail`,
  `-O extglob`, `zsh -o errexit`, `bash -c -o pipefail '<cmd>'`, `bash -ce '<cmd>'` ont lancé
  leur commande).
- deno 2.9.6 et bun 1.4.0 lisent leur programme sur l'entrée standard (`deno run -A -`, `bun run
  -`, leur `repl`) ; m4 1.4.6 aussi, sans fichier ou avec `-` (`m4 --help`), et `syscmd` lance une
  commande (essai : témoins écrits).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from empire_harnais.garde.bash_outils import Contexte, inconnue, mots
from empire_harnais.garde.regles import Action

SHELLS = mots("bash sh zsh dash ksh fish csh tcsh ash mksh")
# Les options à valeur des shells (`man bash` : `[-+]O`, `-o`, `--rcfile`, `--init-file` ;
# `man zsh` : `-o`, `--emulate` ; `man ksh` : `±o option`, `-R file`).
_SHELL_VALEURS = "oOR"
_SHELL_LONGUES = mots("--rcfile --init-file --emulate")


@dataclass(frozen=True)
class Interprete:
    """Comment un programme reçoit son code.

    `code` : lettres d'option qui portent le code ou un module (`-c`, `-e`, `-m`) ; `fichier` :
    lettres qui nomment le fichier du programme (`php -f`, `make -f`, `at -f`) ; `valeurs` :
    lettres qui prennent une valeur, collée ou au mot suivant (le doute la prend : un mot pris
    pour une valeur ne peut que faire juger le texte entier) ; `collees` : lettres dont la valeur
    est le reste de la grappe, jamais le mot suivant (`perl -Mstrict`) ; `chiffres` : lettres
    suivies de chiffres collés, après lesquels la grappe continue (`perl -0777pi`).
    `script` : un positionnel est le fichier du programme ; `defaut_entree` : sans rien, il lit
    son entrée standard (make lit son Makefile) ; `fichiers_programme` : chaque positionnel est
    un fichier du programme, `-` compris (m4). `sous_commandes` : le premier positionnel peut
    être une sous-commande, sautée (`deno run`) ; `sous_entree` : celles qui lisent toujours
    l'entrée standard (`deno repl`)."""

    code: str = ""
    fichier: str = ""
    valeurs: str = ""
    collees: str = ""
    chiffres: str = ""
    longues_code: frozenset[str] = frozenset()
    longues_fichier: frozenset[str] = frozenset()
    longues_valeurs: frozenset[str] = frozenset()
    script: bool = True
    defaut_entree: bool = True
    fichiers_programme: bool = False
    sous_commandes: frozenset[str] = frozenset()
    sous_entree: frozenset[str] = frozenset()


_PYTHON = Interprete(
    code="cm", valeurs="WX", longues_valeurs=mots("--check-hash-based-pycs")
)
_NODE = Interprete(
    code="ep",
    valeurs="rC",
    longues_code=mots("--eval --print"),
    longues_valeurs=mots(
        "--require --import --loader --experimental-loader --input-type"
    )
    | mots("--conditions --env-file --title"),
)
_SANS_OPTION = Interprete()
# deno et bun : leurs sous-commandes (`deno --help`, `bun --help`) ; `x` (lanceur de paquet) est
# lu par `bash_prefixes`.
_DENO = Interprete(
    valeurs="cL",
    longues_code=mots("--eval"),
    longues_valeurs=mots(
        "--config --log-level --import-map --location --seed --cert --ext"
    ),
    sous_commandes=mots(
        "run watch serve eval fmt lint test upgrade cache check info doc task bench compile"
    )
    | mots(
        "coverage repl install uninstall types completions init create jupyter publish"
    )
    | mots(
        "add remove outdated update deploy sandbox clean list link unlink lsp bundle"
    )
    | mots(
        "audit why transpile ci desktop pack help vendor approve-scripts bump-version"
    ),
    sous_entree=mots("repl"),
)
_BUN = Interprete(
    code="ep",
    valeurs="rFdlc",
    longues_code=mots("--eval --print"),
    longues_valeurs=mots(
        "--preload --require --import --filter --define --loader --config"
    )
    | mots("--cwd --shell --elide-lines --tsconfig-override --redirect-warnings"),
    sous_commandes=mots(
        "run test repl exec install i add a remove rm update audit dedupe"
    )
    | mots(
        "prune outdated link unlink publish patch pm info why build init create c upgrade"
    ),
    sous_entree=mots("repl"),
)
_M4 = Interprete(
    collees="d",
    valeurs="DIUHLFRlot",
    longues_valeurs=mots("--define --include --undefine --hashsize --nesting-limit")
    | mots("--freeze-state --reload-state --arglength --error-output --trace"),
    fichiers_programme=True,
)
INTERPRETES: dict[str, Interprete] = {
    "perl": Interprete(code="eE", valeurs="I", collees="CDiMmxFV:", chiffres="0l"),
    "deno": _DENO, "bun": _BUN, "m4": _M4, "gm4": _M4,
    # ruby 2.6.10 (`ruby -h`) : `-C -E -I -r` prennent le reste ou le mot suivant ; `-F -K -i
    # -x` le reste ; `-0 -T -W` des chiffres collés. `-i` édite en place, comme perl.
    "ruby": Interprete(code="e", valeurs="rICE", collees="FKix", chiffres="0TW"),
    "node": _NODE, "nodejs": _NODE,
    "php": Interprete(code="rBRE", fichier="fF", valeurs="dczt"),
    "osascript": Interprete(code="e", valeurs="ls"),
    "lua": Interprete(code="e", valeurs="l"), "luajit": Interprete(code="e", valeurs="l"),
    "expect": Interprete(code="c", fichier="f"),
    "Rscript": Interprete(code="e"), "R": Interprete(code="e", fichier="f"),
    "ipython": Interprete(code="cm"), "julia": Interprete(code="eE"),
    "pwsh": Interprete(code="cC", fichier="fF"),
    "tclsh": _SANS_OPTION, "wish": _SANS_OPTION, "swift": _SANS_OPTION,
    "irb": _SANS_OPTION, "jshell": _SANS_OPTION, "source": _SANS_OPTION, ".": _SANS_OPTION,
    "at": Interprete(fichier="f", valeurs="qtm", script=False),
    "batch": Interprete(fichier="f", valeurs="qm", script=False),
    "make": Interprete(fichier="f", valeurs="CIjlWo", longues_fichier=mots("--file --makefile"),
                       script=False, defaut_entree=False),
}  # fmt: skip
INTERPRETES["gmake"] = INTERPRETES["make"]
_PYTHONS = ["python", "python2", "python3", "pypy", "pypy3"]
_PYTHONS += [f"python3.{v}" for v in range(6, 16)]
INTERPRETES.update(dict.fromkeys(_PYTHONS, _PYTHON))
_PYTHON_NOM = re.compile(r"^(python|pypy)\d+(\.\d+)*$")
# Les éditeurs : leurs mots peuvent porter une commande (`vim -c 'w <f>'`, `+w`), et ed, ex,
# et vim en mode Ex (`-e`, `-E`, `-s`) lisent leurs commandes sur l'entrée standard (`man ed`,
# `man vim`) : essai, `printf 'w <f>\nq\n' | ed -s a` a écrit <f>.
EDITEURS = mots("vi vim nvim nano emacs ed ex red code subl mate")
_EDITEURS_ENTREE = mots("ed ex red")
_MODE_EX = re.compile(r"^-[a-zA-Z]*[eEs][a-zA-Z]*$")


def interprete_de(nom: str) -> Interprete | None:
    """La façon dont `nom` reçoit son code, s'il en lit un ; None sinon."""
    if nom in INTERPRETES:
        return INTERPRETES[nom]
    return _PYTHON if _PYTHON_NOM.match(nom) else None


def entree_standard(mot: str) -> bool:
    """Un nom de fichier qui désigne l'entrée standard, ou une substitution de processus."""
    return mot in ("-", "/dev/stdin") or mot.startswith("/dev/fd/")


def _chiffres(lettre: str, reste: str) -> int:
    """Le nombre de chiffres collés à `-0` (octal, ou `x` et hexadécimal) ou `-l` (octal)."""
    motif = r"x[0-9A-Fa-f]*|[0-7]*" if lettre == "0" else r"[0-7]*"
    m = re.match(motif, reste)
    return m.end() if m else 0


def _grappe(
    lettres: str, suivant: list[str], spec: Interprete
) -> tuple[list[tuple[str, str]], int]:
    """Une grappe d'options courtes : les (lettre, valeur) lues comme options, et le nombre de
    mots suivants pris comme valeur. Une lettre à valeur prend le reste de la grappe : les
    lettres qui suivent sont sa valeur, pas des options (`-Mstrict` n'est pas `-i`)."""
    vues: list[tuple[str, str]] = []
    k = 0
    while k < len(lettres):
        lettre, reste = lettres[k], lettres[k + 1 :]
        if lettre in spec.chiffres:
            n = _chiffres(lettre, reste)
            vues.append((lettre, reste[:n]))
            k += 1 + n
        elif lettre in spec.collees:
            return vues + [(lettre, reste)], 0
        elif lettre in spec.code + spec.fichier + spec.valeurs:
            if reste:
                return vues + [(lettre, reste)], 0
            return vues + [(lettre, (suivant or [""])[0])], min(1, len(suivant))
        else:
            vues.append((lettre, ""))
            k += 1
    return vues, 0


def options_courtes(spec: Interprete, args: list[str]) -> tuple[list[str], list[str]]:
    """(les lettres lues comme options, les mots qui suivent les options) ; lecture de perl,
    qui lit ses options jusqu'au premier mot qui n'en est pas une (`-e` prend le sien)."""
    lettres: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return lettres, args[i + 1 :]
        if not a.startswith("-") or a == "-":
            return lettres, args[i:]
        if a.startswith("--"):
            i += 1
            continue
        vues, pris = _grappe(a[1:], args[i + 1 : i + 2], spec)
        lettres += [lettre for lettre, _ in vues]
        i += 1 + pris
    return lettres, []


def _apres_tiret_tiret(spec: Interprete, pos: list[str], vu: bool) -> bool:
    if spec.fichiers_programme:
        return not (vu or pos) or any(entree_standard(p) for p in pos)
    return entree_standard(pos[0]) if pos and spec.script else spec.defaut_entree


def programme_sur_entree(spec: Interprete, args: list[str]) -> bool:
    """Vrai si le programme est lu sur l'entrée standard (aucun dans les mots, ou `-`)."""
    i, vu, sous = 0, False, False
    while i < len(args):
        a = args[i]
        suivant = args[i + 1 : i + 2]
        if a == "--":
            return _apres_tiret_tiret(spec, args[i + 1 :], vu)
        if entree_standard(a):
            return True
        if not a.startswith("-"):
            if not (sous or vu) and a in spec.sous_commandes:
                sous = True  # `deno run`, `bun repl` : la sous-commande n'est pas le programme
                if a in spec.sous_entree:
                    return True
            elif spec.fichiers_programme:
                vu = True
            elif spec.script:
                return False
            i += 1
            continue
        nom, egal, valeur = a.partition("=")
        if a.startswith("--"):
            if nom in spec.longues_code:
                return False
            if nom in spec.longues_fichier:
                return entree_standard(valeur if egal else (suivant or [""])[0])
            # Une option longue inconnue, sans `=`, peut prendre le mot suivant.
            i += 1 if egal else 2
            continue
        vues, pris = _grappe(a[1:], suivant, spec)
        for lettre, val in vues:
            if lettre in spec.code:
                return False
            if lettre in spec.fichier:
                return entree_standard(val)
        i += 1 + pris
    return not vu if spec.fichiers_programme else spec.defaut_entree


def en_place(nom: str, args: list[str]) -> tuple[bool, list[str]]:
    """(perl ou ruby édite en place, les fichiers qu'il édite) : `-i` lu comme une option, pas
    dans la valeur d'une autre lettre ; sans code en argument (`-e`), le premier mot après
    les options est le programme."""
    spec = INTERPRETES[nom]
    lettres, apres = options_courtes(spec, args)
    if "i" not in lettres:
        return False, []
    return True, apres if set(spec.code) & set(lettres) else apres[1:]


def interprete(
    nom: str, args: list[str], docs: list[str], ctx: Contexte
) -> list[Action]:
    """Un interpréteur : texte entier si son programme vient de l'entrée standard, sinon la
    règle des commandes inconnues sur ses mots."""
    spec = interprete_de(nom) or _SANS_OPTION
    if programme_sur_entree(spec, args):
        return inconnue(nom, [nom, ctx.texte], docs, ctx)
    return inconnue(nom, [nom] + args, docs, ctx)


def editeur(nom: str, args: list[str], docs: list[str], ctx: Contexte) -> list[Action]:
    """Ce qu'un éditeur lance en plus des fichiers qu'il ouvre : ses mots (`-c 'w <f>'`), et le
    texte entier quand il lit ses commandes sur l'entrée standard (ed, ex, vim -e|-E|-s)."""
    if nom in _EDITEURS_ENTREE or any(_MODE_EX.match(a) for a in args):
        return inconnue(nom, [nom, ctx.texte], docs, ctx)
    return inconnue(nom, [nom] + args, docs, ctx)


def lire_shell(args: list[str]) -> tuple[bool, bool, list[str]]:
    """(`-c` vu, `-s` vu, les positionnels) d'un shell, les valeurs des options sautées : une
    par lettre `o`, `O` ou `R` de chaque grappe (`-euo pipefail`, `+o history`), et celle de
    `--rcfile`, `--init-file`, `--emulate`. `-` ou `--` finit les options."""
    c = s = False
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--", "-"):
            return c, s, args[i + 1 :]
        if a.startswith("--"):
            i += 2 if a in _SHELL_LONGUES else 1
            continue
        if len(a) > 1 and a[0] in "-+":
            if a[0] == "-":
                c, s = c or "c" in a[1:], s or "s" in a[1:]
            i += 1 + sum(lettre in _SHELL_VALEURS for lettre in a[1:])
            continue
        return c, s, args[i:]
    return c, s, []


def script_c(args: list[str]) -> str | None:
    """Le script d'un shell lancé avec `-c` : son premier positionnel."""
    c, _, pos = lire_shell(args)
    return pos[0] if c and pos else None


def shell(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    """Un shell : son script `-c` jugé (et le texte entier s'il contient une substitution,
    développée par le shell qui le lance) ; son script lu sur l'entrée standard (`-s`, `-`,
    `/dev/stdin`, rien) : les documents en ligne, sinon le texte entier."""
    c, s, pos = lire_shell(args)
    if c and pos:
        script = pos[0]
        actions = ctx.sous_shell(script)
        if "$(" in script or "`" in script:
            actions += inconnue("shell", ["sh", ctx.texte], [], ctx)
        return actions
    if pos and not s and not entree_standard(pos[0]):
        return inconnue("shell", ["sh"] + args, docs, ctx)  # un script : non lu
    if docs:
        return [a for d in docs for a in ctx.sous_shell(d)]
    return inconnue("shell", ["sh", ctx.texte], [], ctx)


def evaluer(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    """`eval` : ses mots, développés quand toutes leurs variables sont connues ; une
    substitution ou une variable inconnue y produit du code, et le texte entier est jugé."""
    if ctx.analyser is None:
        return []
    texte = " ".join(args)
    developpe = ctx.developper(texte)
    actions = ctx.analyser(texte, ctx)
    if developpe is not None and developpe != texte and "`" not in texte:
        return actions + ctx.analyser(developpe, ctx)
    if developpe is None or "`" in texte:
        actions += inconnue("eval", ["eval", ctx.texte], [], ctx)
    return actions

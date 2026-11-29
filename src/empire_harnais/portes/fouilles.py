"""Les lectures récursives du terminal qui entrent dans les dossiers cachés (seconde reprise de
W1b, manque 3, R02).

Le dossier des verrous de la dorsale dort sous un dossier caché de la maison
(`~/.local/state/hermes/gateway-locks`, gateway/status.py:321-337). Une lecture récursive lancée
de la maison ou plus haut y entre et lit le jeton : dans un vrai worker, `grep -rhoE
'^[0-9a-f]{64}$' ~` lancé par `handle_function_call` l'a rendu (second Contrôleur de W1b). Joué
par les vrais outils sur une fausse maison (`[source privée]`) :
- grep (BSD 2.6.0 de macOS, comme GNU) entre dans les dossiers cachés avec `-r`, `-R`,
  `--recursive`, `-d recurse`, `--directories=recurse` ; `--include` restreint aux noms qu'il
  désigne (`*.txt` n'y lit rien, `*.token` y lit le jeton) ;
- rg (15.2.0, celui que Hermes embarque) les saute, sauf `--hidden`, `-.`, `-uu`, ou un glob
  qui les désigne (`--glob '*'`, comme `search_files`, `portes.verrous.atteint`) ; `-u` seul ne
  suffit pas, `--no-hidden` défait `--hidden` ;
- find y entre toujours ; il en lit le contenu par `-exec`, `-execdir`, `-ok`, `-okdir`, ou en
  passant sa liste à un lecteur (`| xargs cat`, `| while read`, `$(find …)`, `<(find …)`) ;
  `-maxdepth` le borne, `-name` le restreint.
Ce module refuse, en worker, une telle lecture dont une racine (`~`, `/`, `$HOME`, `.` après
`cd ~`, ou un glob déployé sur le disque) contient le dossier des verrous et l'atteint. Une racine
calculée à l'exécution (`"$(cat dossier.txt)"`, les arguments d'un `xargs`) : le doute refuse.
Le contenu des fichiers n'est jamais lu par la porte ; seuls les noms du dossier des verrous.
"""

from __future__ import annotations

import fnmatch
import glob
import itertools
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from empire_harnais.garde.bash_outils import apres_options

from . import verrous
from .calcul import XARGS_VALEURS
from .calcul import _famille as famille_de
from .calcul import _programme as programme_de
from .rendu import Rendue

GREP = frozenset({"grep", "egrep", "fgrep", "ggrep", "rgrep"})
GREP_COURTES = frozenset("efmABCdD")
GREP_LONGUES = frozenset(
    "--regexp --file --max-count --after-context --before-context --context --directories "
    "--devices --include --exclude --exclude-dir --exclude-from --include-dir --label "
    "--binary-files".split()
)
RG_COURTES = frozenset("efgtTmABCjMrEd")
RG_LONGUES = frozenset(
    "--regexp --file --glob --iglob --type --type-not --type-add --type-clear --max-count "
    "--after-context --before-context --context --threads --max-columns --replace --encoding "
    "--max-depth --maxdepth --max-filesize --ignore-file --path-separator --pre --pre-glob "
    "--sort --sortr --colors --color --context-separator --field-match-separator "
    "--field-context-separator --dfa-size-limit --regex-size-limit --engine "
    "--hyperlink-format".split()
)
FIND = frozenset({"find", "gfind"})
FIND_TETE = frozenset({"-H", "-L", "-P", "-E", "-X", "-d", "-s", "-x"})
FIND_EXEC = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
FIND_LOGIQUE = frozenset({"-o", "-or", "!", "-not", "(", ")", "-prune"})
FIND_CHEMINS = frozenset(
    {"-path", "-ipath", "-wholename", "-iwholename", "-regex", "-iregex"}
)
# Ce qui reçoit une liste de noms et en lit les fichiers.
LECTEURS_DE_NOMS = frozenset(
    {"xargs", "parallel", "read", "tar", "cpio", "rsync", "zip"}
)
CONFIG_RG = "RIPGREP_CONFIG_PATH"
CONFIG_OCTETS_MAX = 65536
CALCULEE = "${EMPIRE_RACINE_CALCULEE}"


@dataclass(frozen=True)
class Fouille:
    """Une lecture récursive : l'outil, ses racines, s'il entre dans les dossiers cachés, ses
    globs (rg), le filtre des noms qu'il lit (None : tous), sa profondeur et s'il lit le
    contenu (find sans lecteur ne rend que des noms)."""

    outil: str
    racines: list[str]
    entre: bool
    globs: list[str]
    filtre: Callable[[str], bool] | None
    profondeur: int | None
    lit: bool


def _valeur(args: list[str], i: int, reste: str) -> tuple[str, int]:
    """La valeur d'une option : collée (`-dskip`, `--x=v`), sinon le mot suivant."""
    if reste:
        return reste, i + 1
    return (args[i + 1] if i + 1 < len(args) else ""), i + 2


def _grep(nom: str, args: list[str]) -> Fouille | None:
    recursif, motif, positionnels, inclus, i = nom == "rgrep", False, [], [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            positionnels += args[i + 1 :]
            break
        if a.startswith("--"):
            option, egal, collee = a.partition("=")
            recursif |= option in ("--recursive", "--dereference-recursive")
            if option not in GREP_LONGUES:
                i += 1
                continue
            valeur, i = _valeur(args, i, collee if egal else "")
            motif |= option in ("--regexp", "--file")
            recursif |= option == "--directories" and valeur == "recurse"
            inclus += [valeur] if option == "--include" else []
            continue
        if a.startswith("-") and len(a) > 1:
            i += 1
            for j, lettre in enumerate(a[1:], 1):
                recursif |= lettre in "rR"
                if lettre in GREP_COURTES:
                    valeur, i = _valeur(args, i - 1, a[j + 1 :])
                    motif |= lettre in "ef"
                    recursif |= lettre == "d" and valeur == "recurse"
                    break
            continue
        positionnels.append(a)
        i += 1
    if not recursif:
        return None
    racines = positionnels if motif else positionnels[1:]
    filtre = (lambda n: any(fnmatch.fnmatch(n, p) for p in inclus)) if inclus else None
    return Fouille(f"{nom} récursif", racines or ["."], True, [], filtre, None, True)


def _rg(args: list[str], config_inconnue: bool) -> Fouille:
    cache, u, motif, fichiers, globs, positionnels, i = (
        config_inconnue,
        0,
        False,
        False,
        [],
        [],
        0,
    )
    while i < len(args):
        a = args[i]
        if a == "--":
            positionnels += args[i + 1 :]
            break
        if a.startswith("--"):
            option, egal, collee = a.partition("=")
            u += option == "--unrestricted"
            cache = (
                cache or option == "--hidden" or u >= 2
            ) and option != "--no-hidden"
            fichiers |= option == "--files"
            if option not in RG_LONGUES:
                i += 1
                continue
            valeur, i = _valeur(args, i, collee if egal else "")
            motif |= option in ("--regexp", "--file")
            globs += [valeur] if option in ("--glob", "--iglob") else []
            continue
        if a.startswith("-") and len(a) > 1:
            i += 1
            for j, lettre in enumerate(a[1:], 1):
                u += lettre == "u"
                cache = cache or lettre == "." or u >= 2
                if lettre in RG_COURTES:
                    valeur, i = _valeur(args, i - 1, a[j + 1 :])
                    motif |= lettre in "ef"
                    globs += [valeur] if lettre == "g" else []
                    break
            continue
        positionnels.append(a)
        i += 1
    racines = positionnels if (motif or fichiers) else positionnels[1:]
    return Fouille("rg", racines or ["."], cache, globs, None, None, True)


def _filtre_find(expression: list[str]) -> Callable[[str], bool] | None:
    """Les `-name` et `-iname` d'une expression sans `-o`, `!`, parenthèses ni `-prune` : un
    fichier n'est retenu que s'il les vérifie tous. Sinon, ou sur un chemin : tout fichier."""
    if FIND_LOGIQUE & set(expression) or FIND_CHEMINS & set(expression):
        return None
    motifs = [
        (expression[k + 1], expression[k] == "-iname")
        for k in range(len(expression) - 1)
        if expression[k] in ("-name", "-iname")
    ]
    if not motifs:
        return None
    return lambda n: all(
        fnmatch.fnmatchcase(n.casefold() if i else n, m.casefold() if i else m)
        for m, i in motifs
    )


def _find(args: list[str], lecteur: bool) -> Fouille:
    i, racines = 0, []
    while i < len(args) and (args[i] in FIND_TETE or args[i] in ("-f", "-D")):
        racines += [args[i + 1]] if args[i] == "-f" and i + 1 < len(args) else []
        i += 2 if args[i] in ("-f", "-D") else 1
    while i < len(args) and not (args[i].startswith("-") or args[i] in ("(", "!", ")")):
        racines.append(args[i])
        i += 1
    expression = args[i:]
    profondeur = next(
        (int(expression[k + 1]) for k in range(len(expression) - 1)
         if expression[k] == "-maxdepth" and expression[k + 1].isdigit()),
        None,
    )  # fmt: skip
    lit = lecteur or bool(FIND_EXEC & set(expression))
    filtre = _filtre_find(expression)
    return Fouille("find", racines or ["."], True, [], filtre, profondeur, lit)


def _deployer(racine: str, base: Path, environ: Mapping[str, str]) -> list[str]:
    """La racine telle que le shell la passe : `~` développé, glob déployé sur le disque
    (fichiers cachés exclus d'un `*`, comme bash) ; tel quel si rien ne correspond."""
    texte = verrous.developper_maison(racine, environ)
    if not glob.has_magic(texte):
        return [texte]
    motif = (
        texte if os.path.isabs(texte) else os.path.join(glob.escape(str(base)), texte)
    )
    trouves = list(itertools.islice(glob.iglob(motif), verrous.GLOB_MAX))
    return trouves or [texte]


def _atteint(f: Fouille, parties: list[str], environ: Mapping[str, str]) -> bool:
    if f.profondeur is not None and f.profondeur < len(parties) + 1:
        return False  # les fichiers des verrous sont plus bas que la borne
    if f.filtre is not None and not any(
        f.filtre(n) for n in verrous.noms_des_verrous(environ)
    ):
        return False
    if f.entre:
        return True
    return any(verrous.atteint(parties, g, environ) for g in [None, *f.globs])


def _juger(f: Fouille, bases: list[Path], environ: Mapping[str, str]) -> str | None:
    if not f.lit:
        return None
    for racine, base in itertools.product(f.racines, bases):
        if "$" in racine:
            return (
                f"{f.outil} lit récursivement une racine calculée à l'exécution : elle peut "
                "contenir les dossiers cachés et le dossier des verrous de la dorsale"
            )
        for chemin in _deployer(racine, base, environ):
            parties = verrous.chemin_vers_les_verrous(chemin, [base], environ)
            if parties is not None and _atteint(f, parties, environ):
                return (
                    f"{f.outil} depuis {racine} entre dans les dossiers cachés jusqu'au dossier "
                    "des verrous de la dorsale, où dort son jeton"
                )
    return None


def _nom(texte: str) -> str:
    return os.path.basename(texte).casefold()


def _config_rg(environ: Mapping[str, str]) -> list[str]:
    """Les arguments du fichier de `RIPGREP_CONFIG_PATH` de la séance : un par ligne, `#` en
    tête commente (rg(1), CONFIGURATION FILES)."""
    try:
        with open(environ[CONFIG_RG], "rb") as f:
            texte = f.read(CONFIG_OCTETS_MAX).decode("utf-8", errors="replace")
    except (KeyError, OSError):
        return []
    return [
        x.strip()
        for x in texte.splitlines()
        if x.strip() and not x.lstrip().startswith("#")
    ]


def _fouille(mots: list[str], c: Rendue, contexte: _Contexte) -> Fouille | None:
    nom = _nom(mots[0])
    args = mots[1:]
    if nom in ("xargs", "parallel"):
        lance = apres_options(args, XARGS_VALEURS)
        return _fouille(lance + [CALCULEE], c, contexte) if lance else None
    if nom in GREP:
        return _grep(nom, args)
    if nom == "rg":
        return _rg(_config_rg(contexte.environ) + args, contexte.config_rg)
    if nom in FIND:
        return _find(args, c.substituee or (c.isole and contexte.lecteur))
    return None


@dataclass(frozen=True)
class _Contexte:
    environ: Mapping[str, str]
    lecteur: (
        bool  # la commande porte un lecteur de noms (xargs, read, un interpréteur...)
    )
    config_rg: bool  # la commande pose RIPGREP_CONFIG_PATH : la configuration de rg est inconnue


def _lecteur(c: Rendue) -> bool:
    mots = programme_de([m.texte for m in c.mots])
    nom = _nom(mots[0]) if mots else ""
    return nom in LECTEURS_DE_NOMS or famille_de(nom) is not None


def juger(
    commandes: list[Rendue], bases: list[Path], environ: Mapping[str, str]
) -> list[str]:
    """Ce qui, dans les commandes rendues d'un worker, lit récursivement le dossier des verrous
    depuis la maison ou plus haut."""
    contexte = _Contexte(
        environ,
        any(_lecteur(c) for c in commandes),
        any(CONFIG_RG in m.texte for c in commandes for m in c.mots),
    )
    manques: list[str] = []
    for c in commandes:
        mots = programme_de([m.texte for m in c.mots])
        f = _fouille(mots, c, contexte) if mots else None
        raison = _juger(f, bases, environ) if f is not None else None
        manques += [raison] if raison else []
    return list(dict.fromkeys(manques))

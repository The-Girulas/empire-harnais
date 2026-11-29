"""sqlite3 : sa base, et ce qu'il écrit ou lance hors d'elle (W4b, voie (c)).

sqlite3 3.43.2 (`sqlite3 -help`, ce Mac, 29 octobre 2026) lit ses commandes (SQL, et commandes à
point) dans ses arguments après la base, dans `-cmd`, dans `-init <fichier>`, et sur son entrée
standard quand aucun argument n'en porte. Essais du 29 octobre dans un dossier d'essai
(`[source privée]`, cas 3c) : `.output`, `.once`, `.save`, `VACUUM
INTO`, `ATTACH`, `writefile()` ont écrit leur fichier, `.output` même avec `-readonly` ; `.shell`
a lancé sa commande ; `-safe` refuse `.output` et `ATTACH` (le garde ne s'y fie pas).

Le garde lit ce texte : arguments, `-cmd`, documents en ligne, et le texte entier de la
commande quand sqlite3 lit son entrée standard (tuyau, `<<<`). Chaque fichier qu'une commande
écrit est une cible, résolue depuis le dossier courant ; `.output |cmd`, `.shell` et `.system`
lancent une commande, jugée comme telle ; ce que le garde ne lit pas (`.read`, `.import`,
`.load`, `.cd`, `.excel`, `.www`, `.once -x|-e`, `edit()`, `load_extension()`, `writefile()`
sans nom littéral, `-init`) fait juger ce texte par la règle des commandes inconnues ; une
archive (`-A`, `.archive`, `.ar`) écrit aussi dans le dossier courant.

Seconde reprise de W4b (manque 3) : sqlite3 accepte les commandes à point abrégées. Essai du 29
octobre 2026 (`[source privée]`, cas 3) : `.out`, `.outp`, `.o`, `.on`,
`.bac`, `.sav`, `.cl`, `.tr`, `.op`, `.lo` ont écrit leur fichier ; `.sh`, `.syst`, `.sys` ont
lancé leur commande. Tout préfixe d'une commande connue vaut donc cette commande ; un préfixe
qui en désigne plusieurs (`.o` : `.once`, `.open`, `.output`) les vaut toutes.
"""

from __future__ import annotations

import re

from empire_harnais.garde.bash_outils import Contexte, inconnue, mots
from empire_harnais.garde.regles import Action

_VALEURS = mots(
    "-cmd -init -separator -nullvalue -newline -hexkey -key -textkey -vfs -nonce"
)
_VALEURS |= mots("-maxsize")
_DEUX_VALEURS = mots("-lookaside -pagecache")
# Commandes à point qui écrivent les fichiers qu'elles nomment (`.help` de sqlite3 3.43.2).
_POINT_FICHIER = mots("output once save backup clone log trace open")
_POINT_LANCE = mots("shell system")
_POINT_DOUTE = mots("read import load cd excel www archive ar")
_POINTS = _POINT_FICHIER | _POINT_LANCE | _POINT_DOUTE
_POINT = re.compile(r"(?:^|(?<=[\s;'\"]))\.([a-z]+)\b([^\n]*)", re.IGNORECASE)
_SPECIAUX = mots("stdout stderr off on")
_VACUUM = re.compile(r"\bVACUUM\s+(?:\w+\s+)?INTO\s+(\S+)", re.IGNORECASE)
_ATTACH = re.compile(r"\bATTACH\s+(?:DATABASE\s+)?(\S+)", re.IGNORECASE)
_WRITEFILE = re.compile(r"\bwritefile\s*\(\s*(\S*)", re.IGNORECASE)
_SQL_DOUTE = re.compile(r"\b(?:edit|load_extension)\s*\(", re.IGNORECASE)
_GUILLEMETS = "'\"`;)("


def _options(args: list[str]) -> tuple[dict[str, list[str]], list[str], bool]:
    """(valeurs des options, positionnels, archive) ; `--x` vaut `-x` chez sqlite3."""
    valeurs: dict[str, list[str]] = {}
    pos: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return valeurs, pos + args[i + 1 :], False
        o = "-" + a.lstrip("-") if a.startswith("-") and a != "-" else a
        if o in ("-A", "-archive"):
            return valeurs, pos, True
        if o in _VALEURS and i + 1 < len(args):
            valeurs = {**valeurs, o: valeurs.get(o, []) + [args[i + 1]]}
            i += 2
        elif o in _DEUX_VALEURS:
            i += 3
        elif o.startswith("-") and o != "-":
            i += 1
        else:
            pos.append(a)
            i += 1
    return valeurs, pos, False


def _nettoye(mot: str) -> str:
    return mot.strip(_GUILLEMETS)


def _mots_de(reste: str) -> list[str]:
    """Les mots d'une commande à point, guillemets retirés, jusqu'au premier séparateur du
    shell (le texte entier d'une commande peut suivre)."""
    sortie: list[str] = []
    for mot in reste.split():
        if mot[:1] in "|&;" and sortie:
            break
        sortie.append(mot)
    return sortie


def commandes_point(abrege: str) -> frozenset[str]:
    """Les commandes à point qu'un nom, entier ou abrégé, peut désigner."""
    return frozenset(n for n in _POINTS if n.startswith(abrege))


def _points(texte: str, ctx: Contexte) -> tuple[list[Action], bool]:
    """(écritures et commandes lancées des commandes à point, doute). Chaque commande que le
    nom peut désigner est jugée (`.o` : `.once`, `.open` et `.output`)."""
    actions: list[Action] = []
    doute = False
    for m in _POINT.finditer(texte):
        noms, mots_ = commandes_point(m.group(1).lower()), _mots_de(m.group(2))
        if noms & _POINT_LANCE:
            actions += ctx.sous_shell(" ".join(_nettoye(x) for x in mots_))
        if noms & _POINT_DOUTE or ("once" in noms and {"-x", "-e"} & set(mots_)):
            doute = True
            if noms & {"archive", "ar"}:
                actions.append(ctx.cible(".", "sqlite3 archive"))
        if noms & _POINT_FICHIER:
            actions += _fichiers_de_point(noms, [_nettoye(x) for x in mots_], ctx)
    return actions, doute


def _fichiers_de_point(
    noms: frozenset[str], propres: list[str], ctx: Contexte
) -> list[Action]:
    """Les fichiers qu'écrit une commande à point ; `|commande` lance toute la suite de la
    ligne (essai : `.output '|touch a b'` crée a et b, `.o |touch c` crée c)."""
    actions: list[Action] = []
    nom = "/".join(sorted(noms))
    fichiers = [x for x in propres if not x.startswith("-")]
    for f in fichiers[: 2 if noms & {"backup", "save"} else 1]:
        if f.startswith("|"):
            suite = propres[propres.index(f) + 1 :]
            return actions + ctx.sous_shell(" ".join([f[1:], *suite]))
        if f and f.lower() not in _SPECIAUX:
            actions.append(ctx.cible(f, f"sqlite3 .{nom}"))
    return actions


def _sql(texte: str, ctx: Contexte) -> tuple[list[Action], bool]:
    """(fichiers écrits par le SQL : VACUUM INTO, ATTACH, writefile ; doute)."""
    actions = [
        ctx.cible(_nettoye(m.group(1)), "sqlite3 SQL")
        for motif in (_VACUUM, _ATTACH)
        for m in motif.finditer(texte)
        if _nettoye(m.group(1)) and _nettoye(m.group(1)) != ":memory:"
    ]
    doute = bool(_SQL_DOUTE.search(texte))
    for m in _WRITEFILE.finditer(texte):
        nom = m.group(1)
        if nom[:1] in "'\"" and _nettoye(nom.split(",")[0]):
            actions.append(ctx.cible(_nettoye(nom.split(",")[0]), "sqlite3 writefile"))
        else:
            doute = True
    return actions, doute


def sqlite(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    valeurs, pos, archive = _options(args)
    actions: list[Action] = []
    if pos and not _lecture_seule(args, pos[0]):
        base = pos[0].removeprefix("file:").split("?", 1)[0]
        actions.append(ctx.cible(base, "sqlite3 sans -readonly"))
    textes = pos[1:] + valeurs.get("-cmd", []) + docs
    if len(pos) < 2:  # il lit aussi son entrée standard : le texte entier
        textes.append(ctx.texte)
    doute = archive or bool(valeurs.get("-init"))
    for texte in textes:
        ecrits, doute_point = _points(texte, ctx)
        ecrits_sql, doute_sql = _sql(texte, ctx)
        actions += ecrits + ecrits_sql
        doute = doute or doute_point or doute_sql
    if archive:
        actions.append(ctx.cible(".", "sqlite3 archive"))
    if doute:
        actions += inconnue("sqlite3", ["sqlite3", *args, *textes], [], ctx)
    return actions


def _lecture_seule(args: list[str], base: str) -> bool:
    return (
        "-readonly" in args
        or "--readonly" in args
        or "mode=ro" in base
        or "immutable=1" in base
    )

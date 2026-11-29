"""Les lanceurs de tâches vus de la porte du Tableau : ce qu'ils exécutent sans que la commande
le nomme (W1, reprise après contrôle, R02).

- `pytest` (direct, `uv run`, `python3 -m pytest`) importe les `conftest.py` du dossier et de
  ses parents, les fichiers `test_*.py` et `*_test.py` qu'il recueille, et ses greffons `-p`
  (y compris ceux d'`addopts` dans `pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`) ;
  au-delà de `portes.tableau.scripts.fichiers_max` fichiers, refus net ;
- `npm`, `yarn`, `pnpm`, `bun` lancent en shell les `scripts` de `package.json` (`run`, `test`,
  `start`, et ceux d'`install` : tous sont jugés, quelle que soit la sous-commande) ;
- `make` (`portes.lanceur_make`) et `git` (`portes.lanceur_git`) ;
- `watch` passe ses arguments, joints par des blancs, à `sh -c` (`-x` : sans shell) ;
- `awk` lance en shell les chaînes de `system()` et des tubes (`"cmd" | getline`,
  `print | "cmd"`) : chacune de ses chaînes est jugée comme une commande, et une commande qui
  n'est pas une chaîne écrite (`system(c)`, `"bash " f`) est refusée faute de lecture.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from pathlib import Path

from empire_harnais.garde.bash_outils import mots

from . import lanceur_git, lanceur_make
from .cibles import RIEN, Cible, Commande, Trouve

PYTEST = frozenset({"pytest", "py.test"})
JS = frozenset({"npm", "yarn", "pnpm", "bun"})
AWK = frozenset({"awk", "gawk", "mawk", "nawk"})
VALEURS_PYTEST = mots(
    "-k -m -p -c -o -W -n -r --rootdir --confcutdir --basetemp --deselect --ignore "
    "--ignore-glob --junitxml --junit-xml --log-file --tb --maxfail --durations "
    "--import-mode --override-ini --config-file --capture --cov --cov-report --cov-config "
    "--timeout --dist --tx --log-level --log-cli-level"
)
INI_PYTEST = ("pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")
GREFFON = re.compile(r"(?:^|\s)-p\s*([A-Za-z_][\w.]*)")
SAUTES = frozenset(
    {"__pycache__", "node_modules", "venv", "build", "dist", "CVS", "_darcs"}
)
DOSSIERS_MAX = 5000  # dossiers parcourus au plus par pytest avant de refuser
FICHIER_DE_TEST = re.compile(r"^(test_.*|.*_test)\.py$")
VALEURS_WATCH = mots("-n --interval -q --equexit")
VALEURS_AWK = mots(
    "-F -v -f -e -i -l -E --source --include --load --field-separator --assign --file"
)
VALEURS_JS = mots("--prefix -C --dir --cwd")


# --- pytest ---


def _options_pytest(args: list[str], cwd: Path) -> tuple[list[Path], list[str]]:
    cibles: list[Path] = []
    greffons: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-p" or (a.startswith("-p") and not a.startswith("--")):
            nom = a[2:] or (args[i + 1] if i + 1 < len(args) else "")
            greffons += [] if nom.startswith("no:") else [nom]
        elif not a.startswith("-"):
            chemin = cwd / os.path.expanduser(a.split("::")[0])
            cibles += [chemin] if chemin.exists() else []
        i += 2 if a in VALEURS_PYTEST else 1
    return cibles or [cwd], greffons


def _recueillir(dossier: Path, borne: int) -> tuple[list[Path], bool]:
    """Les conftest.py et fichiers de test sous `dossier`, dossiers cachés et lourds sautés
    (comme `norecursedirs` par défaut de pytest) ; au plus `borne + 1`. Vrai en second si le
    parcours dépasse `DOSSIERS_MAX` dossiers (un pytest lancé depuis la maison ou `/`)."""
    trouves: list[Path] = []
    for n, (racine, dossiers, fichiers) in enumerate(os.walk(dossier)):
        if n >= DOSSIERS_MAX:
            return trouves, True
        dossiers[:] = sorted(
            d
            for d in dossiers
            if not d.startswith(".") and d not in SAUTES and not d.endswith(".egg")
        )
        for f in sorted(fichiers):
            if f == "conftest.py" or FICHIER_DE_TEST.match(f):
                trouves.append(Path(racine) / f)
                if len(trouves) > borne:
                    return trouves, False
    return trouves, False


def _conftests_parents(chemin: Path) -> list[Path]:
    depart = chemin if chemin.is_dir() else chemin.parent
    return [
        d / "conftest.py"
        for d in [depart, *depart.parents]
        if (d / "conftest.py").is_file()
    ]


def _greffons_ini(ctx) -> list[str]:
    greffons: list[str] = []
    for d in [ctx.cwd, *ctx.cwd.parents]:
        for nom in INI_PYTEST:
            if (d / nom).is_file():
                texte, _ = ctx.lire_texte(d / nom)
                greffons += GREFFON.findall(texte or "")
    return greffons


def pytest(ctx, args: list[str]) -> Trouve:
    cibles, greffons = _options_pytest(args, ctx.cwd)
    borne = ctx.fichiers_max
    fichiers: list[Path] = []
    for c in cibles:
        fichiers += _conftests_parents(c)
        recueillis, trop = _recueillir(c, borne) if c.is_dir() else ([c], False)
        if trop:
            return Trouve(
                manques=(
                    f"pytest : trop de dossiers à parcourir avant qu'il parte (plus de {DOSSIERS_MAX})",
                )
            )
        fichiers += recueillis
    for nom in greffons + _greffons_ini(ctx):
        module = ctx.module_local(nom)
        fichiers += [module] if module else []
    fichiers = list(dict.fromkeys(f.resolve() for f in fichiers))
    if len(fichiers) > borne:
        return Trouve(
            manques=(
                f"pytest : trop de fichiers à lire avant qu'il parte (plus de {borne})",
            )
        )
    return Trouve(cibles=tuple(Cible(_nom(f, ctx.cwd), "python") for f in fichiers))


def _nom(chemin: Path, cwd: Path) -> str:
    try:
        return str(chemin.relative_to(cwd.resolve()))
    except ValueError:
        return str(chemin)


# --- npm, yarn, pnpm, bun ---


def paquets_js(ctx, args: list[str]) -> Trouve:
    dossier, i = ctx.cwd, 0
    while i < len(args):
        if args[i] in VALEURS_JS and i + 1 < len(args):
            dossier = dossier / os.path.expanduser(args[i + 1])
        elif "=" in args[i] and args[i].split("=", 1)[0] in VALEURS_JS:
            dossier = dossier / os.path.expanduser(args[i].split("=", 1)[1])
        i += 1
    paquet = dossier / "package.json"
    if not paquet.is_file():
        return RIEN
    texte, manque = ctx.lire_texte(paquet)
    if manque:
        return Trouve(manques=(f"package.json {manque}",))
    try:
        scripts = (json.loads(texte or "{}") or {}).get("scripts") or {}
    except (ValueError, AttributeError):
        return RIEN  # illisible : npm refuse aussi de le lire
    commandes = (
        tuple(
            Commande(f"package.json ({nom})", str(cmd), str(cmd), paquet, dossier)
            for nom, cmd in scripts.items()
            if isinstance(cmd, str)
        )
        if isinstance(scripts, dict)
        else ()
    )
    return Trouve(commandes=commandes)


# --- watch ---


def watch(args: list[str], simple: Callable[[list[str]], Trouve]) -> Trouve:
    """`watch` lance `sh -c "<arguments joints>"` ; avec `-x`, ses arguments tels quels."""
    executer, i = False, 0
    while i < len(args) and args[i].startswith("-") and args[i] != "--":
        executer = (
            executer
            or args[i] in ("-x", "--exec")
            or bool(re.match(r"^-[a-wyz]*x", args[i]))
        )
        i += 2 if args[i] in VALEURS_WATCH else 1
    reste = args[i + 1 :] if i < len(args) and args[i] == "--" else args[i:]
    if not reste:
        return RIEN
    if executer:
        return simple(reste)
    texte = " ".join(reste)
    return Trouve(commandes=(Commande("watch", texte, texte),))


# --- awk ---

CHAINE_AWK = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
REGEX_AWK = re.compile(r"(^|[\s(,{;!~&|])/(?:[^/\\\n]|\\.)+/")


def _programme_awk(ctx, args: list[str]) -> tuple[list[str], list[str]]:
    """Les textes de programme d'awk (`-f` lus, `-e`/`--source`, sinon le premier argument)."""
    textes, manques, i, positionnel = [], [], 0, True
    while i < len(args) and args[i].startswith("-") and args[i] != "--":
        a, v = args[i], args[i + 1] if i + 1 < len(args) else ""
        if a in ("-f", "--file", "-E"):
            texte, manque = ctx.lire_texte(ctx.cwd / os.path.expanduser(v))
            textes += [texte or ""]
            manques += [f"awk -f {v} {manque}"] if manque else []
            positionnel = False
        elif a in ("-e", "--source"):
            textes.append(v)
            positionnel = False
        i += 2 if a in VALEURS_AWK else 1
    reste = args[i + 1 :] if i < len(args) and args[i] == "--" else args[i:]
    if positionnel and reste:
        textes.append(reste[0])
    return textes, manques


def commandes_awk(programme: str) -> tuple[list[str], bool]:
    """Les chaînes d'un programme awk qui lance des commandes, et vrai si une commande lancée
    n'est pas une chaîne écrite (calculée à l'exécution)."""
    chaines: list[str] = []

    def placer(m: re.Match) -> str:  # chaque chaîne devient une place numérotée
        chaines.append(m.group(1).replace('\\"', '"').replace("\\\\", "\\"))
        return f"\x00{len(chaines) - 1}\x00"

    # Les chaînes d'abord (un `|` ou un `/` écrit dedans ne compte pas), puis les regex.
    masque = REGEX_AWK.sub(r"\1R", CHAINE_AWK.sub(placer, programme))
    lance = re.search(r"\bsystem\s*\(|\bgetline\b|(?<!\|)\|(?!\|)", masque)
    if not lance:
        return [], False
    calcule = any(
        not re.match(r"\s*\x00\d+\x00\s*\)", masque[m.end() :])
        for m in re.finditer(r"\bsystem\s*\(", masque)
    )
    for m in re.finditer(r"(?<!\|)\|&?(?!\|)", masque):
        avant, apres = masque[: m.start()], masque[m.end() :]
        if re.match(r"\s*getline\b", apres):
            calcule = calcule or not re.search(r"\x00\d+\x00\s*$", avant)
        else:
            calcule = calcule or not re.match(r"\s*\x00\d+\x00", apres)
    return chaines, calcule


def awk(ctx, args: list[str]) -> Trouve:
    textes, manques = _programme_awk(ctx, args)
    commandes: list[Commande] = []
    for programme in textes:
        chaines, calcule = commandes_awk(programme)
        commandes += [Commande("awk", c, programme) for c in chaines]
        if calcule:
            manques.append(
                "awk lance une commande calculée à l'exécution (system ou tube) : illisible"
            )
    return Trouve(commandes=tuple(commandes), manques=tuple(manques))


# --- curl et wget : l'URL écrite dans un fichier ---


def fichiers_d_option(args: list[str], courte: str, longue: str) -> list[str]:
    fichiers = []
    for i, a in enumerate(args):
        if a in (courte, longue) and i + 1 < len(args):
            fichiers.append(args[i + 1])
        elif a.startswith(longue + "="):
            fichiers.append(a.split("=", 1)[1])
        elif a.startswith(courte) and len(a) > len(courte) and not a.startswith("--"):
            fichiers.append(a[len(courte) :])
    return fichiers


def _curlrc(ctx) -> list[str]:
    """Le `.curlrc` que curl lit sans `-q` : CURL_HOME, puis XDG_CONFIG_HOME, puis HOME
    (curl(1), `-K, --config`)."""
    maison = ctx.environ.get("HOME") or os.path.expanduser("~")
    for dossier in (
        ctx.environ.get("CURL_HOME"),
        ctx.environ.get("XDG_CONFIG_HOME"),
        maison,
    ):
        if dossier and (Path(dossier) / ".curlrc").is_file():
            return [str(Path(dossier) / ".curlrc")]
    return []


def clients_http(ctx, args: list[str], nom: str) -> Trouve:
    """`curl -K f`, le `.curlrc`, `wget -i f` : leur fichier porte l'URL, il est lu comme un
    texte (chemin de l'API, port, jeton). Lu sur l'entrée (`-K -`, `-i -`), il ne se lit pas."""
    if nom == "curl":
        fichiers = fichiers_d_option(args, "-K", "--config")
        fichiers += [] if args[:1] in (["-q"], ["--disable"]) else _curlrc(ctx)
    else:
        fichiers = fichiers_d_option(args, "-i", "--input-file")
    if "-" in fichiers:
        return Trouve(
            manques=(
                f"{nom} lit sa configuration ou ses adresses sur son entrée : illisible",
            )
        )
    return Trouve(cibles=tuple(Cible(f, "texte") for f in fichiers))


# --- la répartition ---


def lanceur(nom: str) -> Callable | None:
    """La fonction qui lit ce que lance le programme `nom`, ou None."""
    if nom in PYTEST:
        return pytest
    if nom in JS:
        return paquets_js
    if nom in AWK:
        return awk
    if nom in ("curl", "wget"):
        return lambda ctx, args: clients_http(ctx, args, nom)
    if nom in ("make", "gmake"):
        return lanceur_make.lancer
    if nom == "git":
        return lanceur_git.lancer
    return None

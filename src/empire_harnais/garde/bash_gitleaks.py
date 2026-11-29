"""gitleaks et les options de git qui écrivent, lus comme eux les lisent (reprise de W4).

gitleaks 8.30.1 (`gitleaks --help`, `gitleaks git|dir|detect|protect --help`, relevés le
29 octobre 2026) lit ce qu'il scanne. Il écrit son rapport (`-r/--report-path`, sauf « - »),
ses diagnostics (`--diagnostics` hors « http », dans `--diagnostics-dir`, sinon le dossier
courant), et il passe `--log-opts` à `git log` (« git log options »), coupé aux espaces :
essai du 29 octobre sur une copie d'un dépôt, la valeur « -1 --output=<d>/a b » a écrit
`<d>/a`, puis git a refusé « b ». Or `git log --output=<fichier>` écrit ce fichier (`man
git-log`), relatif au dépôt scanné (essai : 82,5 Ko écrits dans la copie). Avec `--log-opts`,
la commande retombe donc sur la règle des commandes inconnues, et chaque `--output` est jugé
comme une écriture.

Les options se lisent comme pflag les lit : `--x=v`, `--x v`, et les grappes courtes `-v`,
`-rX`, `-r=X`, `-vr X`. Une option répétée garde sa dernière valeur ; le garde juge chacune.
"""

from __future__ import annotations

import os
import shlex

from empire_harnais.garde.bash_outils import Contexte, inconnue, mots
from empire_harnais.garde.regles import Action

GITLEAKS_SOUS = mots(
    "git dir file directory detect protect stdin version help completion"
)
GITLEAKS_VALEURS = mots(
    "--baseline-path --config --diagnostics --diagnostics-dir --enable-rule --exit-code"
) | mots(
    "--gitleaks-ignore-path --log-level --max-archive-depth --max-decode-depth "
    "--max-target-megabytes --report-format --report-path --report-template --timeout "
    "--log-opts --platform --source"
)
GITLEAKS_DRAPEAUX = mots(
    "--help --ignore-gitleaks-allow --no-banner --no-color --verbose --version "
    "--follow-symlinks --pre-commit --staged --no-git --pipe --redact"
)
_COURTES = {"b": "--baseline-path", "c": "--config", "i": "--gitleaks-ignore-path"}
_COURTES |= {"l": "--log-level", "f": "--report-format", "r": "--report-path"}
_COURTES |= {"s": "--source"}
_COURTS_DRAPEAUX = "hv"


def sorties_git(mots_: list[str]) -> list[str]:
    """Les fichiers qu'écrit `--output` dans des options de `git log`, `show` ou `diff`
    (`--output=f` ou `--output f`) ; git n'y prend pas d'abréviation (essai du 29 octobre :
    « unrecognized argument: --outp=… »)."""
    trouvees: list[str] = []
    for i, m in enumerate(mots_):
        if m == "--":
            break
        if m.startswith("--output="):
            trouvees.append(m.split("=", 1)[1])
        elif m == "--output" and i + 1 < len(mots_):
            trouvees.append(mots_[i + 1])
    return trouvees


def sous_le_depot(depot: str, chemin: str) -> str:
    """Un chemin relatif donné à `git -C <dépôt>` se lit depuis le dépôt."""
    if chemin.startswith(("/", "~", "$")):
        return chemin
    return os.path.join(depot, chemin)


def _coupes(valeur: str) -> list[list[str]]:
    """Les mots que `git log` reçoit de `--log-opts` : coupés aux espaces, comme gitleaks, et,
    par prudence, comme un shell les couperait."""
    coupes = [[m for m in valeur.split(" ") if m]]
    try:
        coupes.append(shlex.split(valeur))
    except ValueError:
        pass
    return coupes


def _grappe(lettres: str, suivant: list[str]) -> tuple[str | None, str, int] | None:
    """Une grappe d'options courtes de pflag : (option longue à valeur, valeur, mots suivants
    pris) ; None si une lettre est inconnue ou si la valeur manque."""
    for k, lettre in enumerate(lettres):
        if lettre in _COURTS_DRAPEAUX:
            continue
        if lettre not in _COURTES:
            return None
        reste = lettres[k + 1 :]
        if reste:
            return _COURTES[lettre], reste.removeprefix("="), 0
        if not suivant:
            return None
        return _COURTES[lettre], suivant[0], 1
    return None, "", 0


def _longue(a: str, suivant: list[str]) -> tuple[str | None, str, int] | None:
    nom, egal, val = a.partition("=")
    if nom in GITLEAKS_DRAPEAUX:
        return None, "", 0
    if nom not in GITLEAKS_VALEURS:
        return None
    if egal:
        return nom, val, 0
    return (nom, suivant[0], 1) if suivant else None


def options_gitleaks(args: list[str]) -> tuple[dict[str, list[str]], list[str]] | None:
    """(chaque valeur de chaque option, positionnels) ; None si une option est inconnue ou
    sa valeur manque."""
    options: dict[str, list[str]] = {}
    pos: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return options, pos + args[i + 1 :]
        if not a.startswith("-") or a == "-":
            pos.append(a)
            i += 1
            continue
        suivant = args[i + 1 : i + 2]
        lu = _longue(a, suivant) if a.startswith("--") else _grappe(a[1:], suivant)
        if lu is None:
            return None
        nom, val, pris = lu
        if nom:
            options = {**options, nom: options.get(nom, []) + [val]}
        i += 1 + pris
    return options, pos


def gitleaks(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    """gitleaks lit ce qu'il scanne ; il écrit son rapport, ses diagnostics, et ce que
    `git log` écrit avec `--log-opts`."""
    lu = options_gitleaks(args)
    if lu is None or (lu[1] and lu[1][0] not in GITLEAKS_SOUS):
        return inconnue("gitleaks", ["gitleaks"] + args, docs, ctx)
    options, pos = lu
    actions = [
        ctx.cible(r, "gitleaks rapport")
        for r in options.get("--report-path", [])
        if r != "-"
    ]
    if any(d != "http" for d in options.get("--diagnostics", [])):
        dossiers = options.get("--diagnostics-dir") or ["."]
        actions += [ctx.cible(d or ".", "gitleaks diagnostics") for d in dossiers]
    log_opts = options.get("--log-opts", [])
    if log_opts:
        depots = pos[1:] + options.get("--source", []) or ["."]
        actions += [
            ctx.cible(sous_le_depot(d, s), "gitleaks --log-opts --output")
            for v in log_opts
            for coupe in _coupes(v)
            for s in sorties_git(coupe)
            for d in depots
        ]
        actions += inconnue("gitleaks", ["gitleaks"] + args, docs, ctx)
    return actions

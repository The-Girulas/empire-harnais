"""Les commandes Bash connues : celles qui lisent, celles qui écrivent, et où elles écrivent.

git, sqlite3, sed, les shells, `eval`, les interpréteurs et patch se lisent dans leurs modules
(`bash_git`, `bash_sqlite`, `bash_sed`, `bash_interpretes`, `bash_patch`, W4b).
"""

from __future__ import annotations

import os
from collections.abc import Callable

from empire_harnais.garde.bash import decouper, substitutions
from empire_harnais.garde.bash_git import git
from empire_harnais.garde.bash_gitleaks import gitleaks
from empire_harnais.garde.bash_interpretes import (
    INTERPRETES,
    SHELLS,
    en_place,
    evaluer,
    interprete,
    script_c,
    shell,
)
from empire_harnais.garde.bash_lectures import (
    AWKS,
    SORTIE_POSITIONNELLE,
    awk,
    awk_lit_seulement,
    lecture_qui_execute,
    sorties_de_lecture,
)
from empire_harnais.garde.bash_outils import (
    Contexte,
    apres_options,
    inconnue,
    mots,
    positionnels,
    programme,
    redirection_inoffensive,
    valeur,
)
from empire_harnais.garde.bash_patch import patch
from empire_harnais.garde.bash_sed import sed
from empire_harnais.garde.bash_sqlite import sqlite
from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.reglages import absolu
from empire_harnais.garde.regles import Action

LECTURE = mots(
    "cat less more head tail grep egrep fgrep rg ag ls stat wc file diff cmp"
)
LECTURE |= mots(
    "jq du df readlink realpath basename dirname test [ [[ md5 md5sum shasum"
)
LECTURE |= mots(
    "sha256sum cksum echo printf true false pwd which type whereis id whoami"
)
LECTURE |= mots("date sort uniq cut tr column xxd od strings hexdump tree printenv ps")
LECTURE |= mots(
    "pgrep lsof sleep export set unset local read wait exit return : mdls nl"
)
LECTURE |= mots(
    "mdfind fold fmt paste join comm rev tac zcat gzcat bzcat xzcat seq uname"
)
LECTURE |= mots("sw_vers hostname tput clear for case esac fi done alias")
# Toutes les cibles sont dans les arguments (une option prise pour une cible ne fait que refuser).
TOUS_ARGS = mots("rm rmdir unlink touch mkdir mv shred mkfifo truncate trash srm tee")
TOUS_ARGS |= mots("vi vim nvim nano emacs ed ex red code subl mate sudoedit")
# La cible est la destination : le dernier argument, ou `-t <dossier>`.
DESTINATION = mots("cp ln install rsync ditto scp gcp")
LAUNCHCTL_LECTURE = mots(
    "list print print-cache print-disabled blame dumpstate procinfo"
)
LAUNCHCTL_LECTURE |= mots("hostinfo resolveport examine version help managername error")
# Les sous-commandes que le journal nomme ; toute autre devient « ? » (un mot libre).
# `launchctl help` (macOS 14.8.4), relevé le 28 octobre 2026.
LAUNCHCTL_MOTS = LAUNCHCTL_LECTURE | mots(
    "bootstrap bootout enable disable kickstart attach debug kill plist limit config"
)
LAUNCHCTL_MOTS |= mots("dumpjpcategory reboot bootshell load unload remove start stop")
LAUNCHCTL_MOTS |= mots("setenv unsetenv getenv bsexec asuser submit managerpid")
LAUNCHCTL_MOTS |= mots("manageruid variant")
FIND_ECRIT = mots("-delete -fprint -fprint0 -fprintf -fls")
FIND_EXEC = mots("-exec -execdir -ok -okdir")
UV_VALEURS = mots("--project --directory --with --python --package --env-file --extra")
UV_VALEURS |= mots("--group --index -p")
XARGS_VALEURS = mots("-I -n -P -L -s -E -d -J -R")
MOTS_CLES = mots("if then else elif do while until ! { } ( )")
_PROFONDEUR_LECTURE = 8
# Le mot que xargs ou `find -exec … +` ajoute à la fin : une option d'écriture laissée sans
# valeur le reçoit (W4b, manque 1 ; essai : `echo f | xargs sort -o` ramène f à 0 octet).
_AJOUT = "\x00ajout"

Traitement = Callable[[list[str], Contexte, list[str]], list[Action]]


def lit_seulement(mots_: list[str], ctx: Contexte, profondeur: int = 0) -> bool:
    """Vrai si la commande ne fait que lire, même avec des arguments ajoutés à la fin
    (xargs, `find -exec`) : une lecture connue sans option d'écriture, même quand le mot
    ajouté lui donne sa valeur, awk qui ne fait que lire et a son programme, ou un shell dont
    le script `-c` ne fait que lire. Tout autre cas : non."""
    if not mots_ or profondeur > _PROFONDEUR_LECTURE:
        return False
    nom, args = os.path.basename(mots_[0]), mots_[1:]
    if nom in LECTURE:
        avec_ajout = args + [_AJOUT]
        return (
            nom not in SORTIE_POSITIONNELLE
            and not lecture_qui_execute(nom, avec_ajout)
            and not sorties_de_lecture(nom, avec_ajout)
        )
    if nom in AWKS:
        return awk_lit_seulement(args, ajout=True)
    script = script_c(args) if nom in SHELLS else None
    if script is not None:
        return script_lit_seulement(script, ctx, profondeur + 1)
    return False


def script_lit_seulement(script: str, ctx: Contexte, profondeur: int = 0) -> bool:
    """Vrai si chaque commande du script ne fait que lire, sans redirection qui écrit, et si
    chacune de ses substitutions aussi (lues avec et sans guillemets : le plus strict)."""
    if profondeur > _PROFONDEUR_LECTURE:
        return False
    try:
        simples = decouper(script)
    except ValueError:
        return False
    internes = substitutions(script) + substitutions(script, guillemets=False)
    if not all(script_lit_seulement(i, ctx, profondeur + 1) for i in internes):
        return False
    for s in simples:
        if not all(redirection_inoffensive(op, c) for op, c in s.redirections):
            return False
        reste = list(s.mots)
        while reste and reste[0] in MOTS_CLES:
            reste = reste[1:]
        if reste and not lit_seulement(reste, ctx, profondeur + 1):
            return False
    return True


def destination(nom: str, args: list[str], ctx: Contexte) -> list[Action]:
    cible = valeur(args, "-t", "--target-directory")
    pos = positionnels(args, mots("-t -e --rsh -f --exclude --include -S --suffix"))
    if cible is None and pos:
        cible = pos[-1]
    if cible is None or (":" in cible and not cible.startswith(("/", "~", "."))):
        return []  # rien à écrire ici, ou destination distante (scp, rsync)
    return [ctx.cible(cible, nom)]


def _cd(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    cible = positionnels(args)
    brut = ctx.developper(cible[0] if cible else "~")
    if brut and brut != "-":
        ctx.cwd = absolu(brut, ctx.cwd)
    return []


def _hermes(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    return actions_hermes(args, ctx.reg, ctx.cwd)


def _crontab(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    if "-l" in args and not ({"-e", "-r"} & set(args)) and not positionnels(args):
        return []
    return [Action("crontab", detail="crontab")]


def _launchctl(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    sous = positionnels(args)
    if sous and sous[0] in LAUNCHCTL_LECTURE:
        return []
    mot = (sous[0] if sous[0] in LAUNCHCTL_MOTS else "?") if sous else ""
    return [Action("service", detail=f"launchctl {mot}".strip())]


def _find(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    racines = []
    for a in args:
        if a.startswith(("-", "(", "!")):
            break
        racines.append(a)
    ecrit = bool(FIND_ECRIT & set(args))
    lancees: list[Action] = []
    for i, a in enumerate(args):
        if a in FIND_EXEC and i + 1 < len(args):
            fin = next(
                (j for j in range(i + 1, len(args)) if args[j] in (";", "+")), len(args)
            )
            commande = args[i + 1 : fin]
            if not lit_seulement(commande, ctx):
                # Ses cibles viennent des racines, et de ses propres mots (reprise de W4 :
                # `-exec sort --outp=<zone> {} ;` écrit hors des racines).
                ecrit = True
                lancees += ctx.simple(commande, docs, ctx) if ctx.simple else []
    racines_ecrites = (
        [ctx.cible(r, "find") for r in (racines or ["."])] if ecrit else []
    )
    return racines_ecrites + lancees


def _edition(nom: str) -> Traitement:
    """perl, ruby : leur programme est toujours jugé (ses mots, ou le texte entier s'il est lu
    sur l'entrée standard), et `-i`, lu comme une option et non dans la valeur d'une autre
    lettre (`-Mstrict`), écrit en place les fichiers qu'ils lisent (seconde reprise de W4b,
    manque 1)."""

    def juger(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
        actions = interprete(nom, args, docs, ctx)
        edite, fichiers = en_place(nom, args)
        return actions + [ctx.cible(f, f"{nom} -i") for f in fichiers if edite]

    return juger


def _dd(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    return [ctx.cible(a[3:], "dd") for a in args if a.startswith("of=")]


def _tar(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    mode = args[0].lstrip("-") if args else ""
    if "x" in mode or "--extract" in args or "-x" in args:
        return [ctx.cible(valeur(args, "-C", "--directory") or ".", "tar x")]
    if any(c in mode for c in "cru") or {"--create", "-c"} & set(args):
        archive = valeur(args, "-f", "--file")
        archive = archive or next((a for a in args[1:] if not a.startswith("-")), None)
        return [ctx.cible(archive, "tar c")] if archive else []
    return []


def _unzip(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    if {"-l", "-t", "-p", "-Z"} & set(args):
        return []
    return [ctx.cible(valeur(args, "-d") or ".", "unzip")]


def _xargs(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    reste = apres_options(args, XARGS_VALEURS)
    if not reste or lit_seulement(reste, ctx):
        return []
    # Les cibles arrivent par l'entrée standard : on juge le texte entier de la commande.
    return inconnue(
        "xargs " + programme(os.path.basename(reste[0])), ["xargs", ctx.texte], [], ctx
    )


def _chmod(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    return [ctx.cible(a, "chmod/chown") for a in positionnels(args)[1:]]


def _uv(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    if args[:1] != ["run"]:
        return inconnue("uv", ["uv"] + args, docs, ctx)
    reste = apres_options(args[1:], UV_VALEURS)
    return ctx.simple(reste, docs, ctx) if reste and ctx.simple else []


def _interprete(nom: str) -> Traitement:
    def juger(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
        return interprete(nom, args, docs, ctx)

    return juger


TRAITEMENTS: dict[str, Traitement] = {
    "cd": _cd, "pushd": _cd, "eval": evaluer, "hermes": _hermes, "crontab": _crontab,
    "launchctl": _launchctl, "git": git, "sqlite3": sqlite, "find": _find, "sed": sed,
    "gsed": sed, "dd": _dd, "tar": _tar, "unzip": _unzip, "xargs": _xargs,
    "chmod": _chmod, "chown": _chmod, "chgrp": _chmod, "chflags": _chmod, "uv": _uv,
    "gitleaks": gitleaks, "patch": patch,
}  # fmt: skip
TRAITEMENTS.update({nom: _interprete(nom) for nom in INTERPRETES})
TRAITEMENTS.update({nom: _edition(nom) for nom in ("perl", "ruby")})
TRAITEMENTS.update(dict.fromkeys(SHELLS, shell))
TRAITEMENTS.update(dict.fromkeys(AWKS, awk))

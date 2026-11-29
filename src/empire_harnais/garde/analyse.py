"""Juger une commande Bash entière : `analyser_bash(commande, cwd, reg) -> list[Action]`.

Ce que le garde sait lire est décrit dans `bash_ecrivains.py` ; ce qu'il ne sait pas lire
est refusé dès que la commande mentionne une zone protégée (`bash_outils.inconnue`).
Une commande illisible (guillemet ouvert) est refusée si son texte mentionne une zone protégée.
Depuis W4b : les affectations de tête sont jugées (`bash_affectations`), les préfixes lus
(`bash_prefixes`), et une commande produite par une substitution ou une variable est jugée sur
ce qu'elle devient, ou sur le texte entier.
"""

from __future__ import annotations

import os
from dataclasses import replace

from empire_harnais.garde.bash import decouper, documents, substitutions
from empire_harnais.garde.bash_affectations import (
    AFFECTATION,
    a_juger,
    commandes_jugees,
)
from empire_harnais.garde.bash_ecrivains import (
    DESTINATION,
    LECTURE,
    MOTS_CLES,
    TOUS_ARGS,
    TRAITEMENTS,
    destination,
)
from empire_harnais.garde.bash_git import lieux_git
from empire_harnais.garde.bash_interpretes import (
    EDITEURS,
    editeur,
    interprete,
    interprete_de,
)
from empire_harnais.garde.bash_lectures import lecture
from empire_harnais.garde.bash_outils import (
    Contexte,
    inconnue,
    mots,
    positionnels,
    profil_alias,
    programme,
    programme_lance,
    redirection_inoffensive,
)
from empire_harnais.garde.bash_prefixes import (
    LANCEURS,
    PREFIXES,
    PREFIXES_VALEURS,
    sans_prefixes,
)
from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.reglages import Reglages
from empire_harnais.garde.regles import Action

# PREFIXES, PREFIXES_VALEURS et MOTS_CLES sont lus aussi par portes.calcul depuis ce module.
__all__ = [
    "MOTS_CLES",
    "PREFIXES",
    "PREFIXES_VALEURS",
    "PROFONDEUR_MAX",
    "analyser_bash",
]
PROFONDEUR_MAX = 8
DECLARATIONS = mots("export declare typeset local readonly")
# Les programmes qu'un nom écrit dans une autre casse peut désigner (bash_outils.programme_lance) :
# ceux qui écrivent ou lancent. `cd` et `pushd` n'y sont pas : `CD` trouve /usr/bin/cd, qui ne
# change pas le dossier du shell. Les lectures non plus : jugées en inconnues, elles refusent plus.
LANCES = (
    (frozenset(TRAITEMENTS) - {"cd", "pushd"})
    | TOUS_ARGS
    | DESTINATION
    | PREFIXES
    | LANCEURS
    | {"env", "rtk"}
)


def analyser_bash(
    commande: str, cwd: str, reg: Reglages, env: dict[str, str] | None = None
) -> list[Action]:
    """Les actions d'écriture d'une commande Bash, jugée depuis le dossier `cwd`."""
    ctx = Contexte(reg, cwd, dict(os.environ if env is None else env), commande)
    ctx.analyser, ctx.simple = analyser_texte, actions_mots
    return analyser_texte(commande, ctx)


def analyser_texte(texte: str, ctx: Contexte) -> list[Action]:
    if ctx.profondeur >= PROFONDEUR_MAX:
        return [Action("illisible", detail="imbrication trop profonde")]
    ctx.profondeur += 1
    try:
        try:
            simples = decouper(texte)
        except ValueError as e:
            mentions = inconnue("illisible", ["?", texte], [], ctx)
            return [Action("illisible", detail=str(e))] if mentions else []
        actions: list[Action] = []
        dossiers = [ctx.cwd]
        # L'état à rendre en sortant de chaque `( )` : un sous-shell.
        pile: list[tuple[str, dict[str, str]]] = []
        for s in simples:
            while len(pile) < s.niveau:
                pile.append((ctx.cwd, dict(ctx.env)))
            while len(pile) > s.niveau:
                ctx.cwd, ctx.env = pile.pop()
            avant = (ctx.cwd, dict(ctx.env))
            actions += [
                a for a in (_redirection(op, c, ctx) for op, c in s.redirections) if a
            ]
            actions += actions_mots(s.mots, s.documents, ctx)
            if ctx.cwd not in dossiers:
                dossiers.append(ctx.cwd)
            if s.isole:  # élément de tuyau ou commande en fond : un sous-shell
                ctx.cwd, ctx.env = avant
        while pile:
            ctx.cwd, ctx.env = pile.pop()
        # Une substitution s'exécute là où le shell en est : jugée depuis chaque dossier où
        # la commande passe (`cd x && echo $(rm y)`), dans un shell à part.
        fin = ctx.cwd
        for interne in _substitutions_executees(texte):
            for dossier in dossiers:
                ctx.cwd = dossier
                actions += ctx.sous_shell(interne)
        ctx.cwd = fin
        return actions
    finally:
        ctx.profondeur -= 1


def _substitutions_executees(texte: str) -> list[str]:
    """Les substitutions que Bash exécuterait : celles de la commande, et celles des documents
    en ligne sans guillemets (lus sans guillemets). Un document entre guillemets est de la
    donnée : ses accents graves ne sont pas des commandes (W4)."""
    commande, docs = documents(texte)
    trouvees = substitutions(commande)
    for d in docs:
        if not d.litteral:
            trouvees += substitutions(d.corps, guillemets=False)
    return trouvees


def actions_mots(mots_: list[str], docs: list[str], ctx: Contexte) -> list[Action]:
    """Les écritures d'une commande simple (sans ses redirections), chacune avec les mots de
    la commande qui l'écrit (`Action.argv`, que lit une autorisation qui nomme sa commande).
    Ses affectations, de tête ou d'`env`, sont jugées (W4b)."""
    tete, declarees, par_env, mots_ = _debut(mots_, ctx)
    actions = commandes_jugees(declarees, ctx)
    if not mots_:
        return actions
    argv = tuple(mots_)
    if "$" in mots_[0]:
        actions += _produite(mots_, docs, ctx)
    else:
        actions += _actions_de(mots_, docs, ctx)
    jugees = a_juger(tete + par_env, ctx)
    if jugees:
        actions += _affectations(jugees, mots_, docs, ctx)
    return [a if a.argv is not None else replace(a, argv=argv) for a in actions]


def _debut(
    mots_: list[str], ctx: Contexte
) -> tuple[list[str], list[str], list[str], list[str]]:
    """(affectations de tête, déclarées seules, posées par `env`, la commande lancée). Une
    affectation peut suivre un mot-clé ou `time` (`do X=1 cmd`, `then`, `{`, `!`) : on retire
    affectations et préfixes tant que la tête change."""
    tete: list[str] = []
    declarees: list[str] = []
    par_env: list[str] = []
    while True:
        t, d, reste = _sans_affectations(mots_, ctx)
        reste, e = sans_prefixes(reste, lambda m: _nom(m, ctx))
        tete, declarees, par_env = tete + t, declarees + d, par_env + e
        if not reste or reste == mots_:
            return tete, declarees, par_env, reste
        mots_ = reste


def _actions_de(mots_: list[str], docs: list[str], ctx: Contexte) -> list[Action]:
    nom, args = _nom(mots_[0], ctx), mots_[1:]
    ctx.mot_programme = mots_[0]
    if nom in TRAITEMENTS:
        return TRAITEMENTS[nom](args, ctx, docs)
    if nom in LECTURE:
        return lecture(nom, args, docs, ctx)
    if nom in TOUS_ARGS:
        cibles = [ctx.cible(a, nom) for a in positionnels(args)]
        return cibles + (editeur(nom, args, docs, ctx) if nom in EDITEURS else [])
    if nom in DESTINATION:
        return destination(nom, args, ctx)
    profil = profil_alias(mots_[0], ctx.reg)
    if profil:
        return actions_hermes(args, ctx.reg, ctx.cwd, profil_alias=profil)
    if interprete_de(nom):
        return interprete(nom, args, docs, ctx)
    return inconnue(programme(nom), mots_, docs, ctx)


def _produite(mots_: list[str], docs: list[str], ctx: Contexte) -> list[Action]:
    """La commande sort d'une substitution (`$(…) args`, accents graves : le mot `$`) ou
    d'une variable (`$C args`, W4b). Une variable connue est développée, coupée comme Bash
    la coupe, puis jugée ; sinon la commande est inconnue : le texte entier est jugé."""
    developpe = None if mots_[0] == "$" else ctx.developper(mots_[0])
    nouveaux = developpe.split() if developpe else []
    if nouveaux and "$" not in nouveaux[0]:
        return actions_mots(nouveaux + mots_[1:], docs, ctx)
    return inconnue("commande produite", ["$", ctx.texte], docs, ctx)


def _affectations(
    jugees: list[str], mots_: list[str], docs: list[str], ctx: Contexte
) -> list[Action]:
    """Une commande lancée avec des affectations qui ne sont pas inoffensives : leurs
    commandes jugées, la commande et ses affectations jugées comme une commande inconnue, et
    le dépôt de git jugé comme écrit (comme pour `git -c`)."""
    nom = _nom(mots_[0], ctx)
    actions = commandes_jugees(jugees, ctx)
    actions += inconnue(programme(nom), [mots_[0], *jugees, *mots_[1:]], docs, ctx)
    if nom == "git":
        actions += [
            Action("ecriture", chemin=d, detail="git lance (variable)")
            for d in lieux_git(mots_[1:], ctx)
        ]
    return actions


def _redirection(op: str, cible: str, ctx: Contexte) -> Action | None:
    """Une redirection écrit sa cible ; elle n'est jamais « la commande » d'une autorisation."""
    if redirection_inoffensive(op, cible):
        return None
    return ctx.cible(cible, f"redirection {op}")


def _sans_affectations(
    mots_: list[str], ctx: Contexte
) -> tuple[list[str], list[str], list[str]]:
    """(affectations qui valent pour la commande, affectations déclarées seules, la suite).

    `X=1 cmd` ne vaut que pour cmd : Bash développe $X avant, avec l'ancienne valeur. Seules
    (`X=1`, `export X=1`), elles sont retenues pour la suite de la commande."""
    i = 0
    while i < len(mots_) and AFFECTATION.match(mots_[i]):
        i += 1
    seules = i == len(mots_) or os.path.basename(mots_[i]) in DECLARATIONS
    if not seules:
        return mots_[:i], [], mots_[i:]
    declarees = mots_[:i] + [m for m in mots_[i + 1 :] if AFFECTATION.match(m)]
    for mot in declarees:
        nom, val = mot.split("=", 1)
        ctx.env[nom] = ctx.developper(val) or val
    return [], declarees, mots_[i:]


def _nom(mot: str, ctx: Contexte) -> str:
    """Le nom du programme lancé, dans la casse des tables du garde quand c'est le même."""
    return programme_lance(mot, LANCES, ctx.env, ctx.cwd)

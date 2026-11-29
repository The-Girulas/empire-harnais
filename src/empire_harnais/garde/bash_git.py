"""git : ses lectures, ses écritures, et ce qu'il écrit hors du dépôt (W4, puis W4b, voie (d)).

Lectures : `git log|show|diff…` ; `--output` y écrit (relatif au dépôt de `-C`), et un réglage
`-c`/`--config-env`, ou `grep -O`, peut lancer un programme : le dépôt est alors jugé comme
écrit, et le texte comme une commande inconnue (W4, reprise de W4).

Écritures hors du dépôt (W4b, git 2.39.5 ; essais du 29 octobre 2026, `[source privée]
preuves-w4b.txt`, cas 3d) : `format-patch -o <dossier>` (`--output-directory`), `archive -o
<fichier>` (`--output`), `config -f <fichier>` (`--file`), `bundle create <fichier>`,
`worktree add <chemin>`, `init [<dossier>]` et `--separate-git-dir`, chacun relatif au dépôt de
`-C`. Les options longues abrégées ne sont pas toutes reçues par git (essai : `config --fil`
oui, `format-patch --output-d` et `archive --outp` non) : le garde les prend toutes, au pire
il refuse une commande qui aurait échoué. `checkout-index --prefix=<chemin>` écrit sous ce
préfixe.

Écritures qui lancent (W4b, voisins de `-c`) : un réglage `-c` devant une écriture (un alias
`!commande`, `core.pager`), `archive --exec`, et les sous-commandes qui lancent une commande
donnée en argument (`difftool -x`, `rebase -x`, `bisect run`, `submodule foreach`,
`filter-branch --tree-filter`, `mergetool`) : leur texte suit la règle des commandes inconnues.
Un message de commit qui nomme une zone reste permis (`git commit -m`).

Seconde reprise de W4b (manque 6) : `--work-tree=X` et `--git-dir=X` se lisent comme `--work-tree
X` et `--git-dir X` ; une écriture de git écrit aussi dans son dossier git (`--git-dir`).
"""

from __future__ import annotations

import os

from empire_harnais.garde.bash_gitleaks import sorties_git, sous_le_depot
from empire_harnais.garde.bash_lectures import abrege, valeurs_option
from empire_harnais.garde.bash_outils import Contexte, inconnue, mots, positionnels
from empire_harnais.garde.reglages import absolu
from empire_harnais.garde.regles import Action

GIT_LECTURE = mots(
    "status log diff show ls-files ls-tree rev-parse describe blame grep"
)
GIT_LECTURE |= mots("shortlog cat-file rev-list reflog count-objects check-ignore help")
GIT_LECTURE |= mots("name-rev for-each-ref version merge-base whatchanged")
GIT_VALEURS = mots("-C -c --git-dir --work-tree --namespace")
# Les sous-commandes que le journal nomme ; toute autre devient « ? » (un mot libre).
# `git --list-cmds=list-mainporcelain` et `list-ancillarymanipulators` (git 2.39.5), relevés
# le 28 octobre 2026.
GIT_MOTS = mots("add am archive bisect branch bundle checkout cherry-pick citool clean")
GIT_MOTS |= mots("clone commit describe diff fetch format-patch gc grep gui init log")
GIT_MOTS |= mots("maintenance merge mv notes pull push range-diff rebase reset restore")
GIT_MOTS |= mots(
    "revert rm shortlog show sparse-checkout stash status submodule switch"
)
GIT_MOTS |= mots(
    "tag worktree gitk scalar config fast-export fast-import filter-branch"
)
GIT_MOTS |= mots("mergetool pack-refs prune reflog remote repack replace")
# Les écritures qui lancent une commande donnée en argument (`git help <sous-commande>` :
# `difftool -x|--extcmd`, `mergetool --tool`, `rebase -x|--exec`, `bisect run`,
# `submodule foreach`, `filter-branch --*-filter`), W4b.
GIT_LANCE = mots("difftool mergetool rebase bisect submodule filter-branch")


def _options_de_tete(args: list[str]) -> list[tuple[str, str]]:
    """Les options de git avant sa sous-commande, avec leur valeur : `--work-tree X` comme
    `--work-tree=X` (seconde reprise de W4b, manque 6 : git 2.39.5 lit les deux, et
    n'abrège pas ses options de tête)."""
    vues: list[tuple[str, str]] = []
    i = 0
    while i < len(args) and args[i].startswith("-"):
        nom, egal, val = args[i].partition("=")
        if egal and nom in GIT_VALEURS:
            vues.append((nom, val))
        elif args[i] in GIT_VALEURS:
            vues.append((args[i], "".join(args[i + 1 : i + 2])))
            i += 1
        else:
            vues.append((args[i], ""))
        i += 1
    return vues


def depot_git(args: list[str], ctx: Contexte) -> str:
    """Le dépôt où git travaille : le dossier courant, déplacé par `-C` et `--work-tree`."""
    depot = ctx.cwd
    for nom, val in _options_de_tete(args):
        if nom in ("-C", "--work-tree") and val:
            depot = absolu(ctx.developper(val) or val, depot)
    return depot


def lieux_git(args: list[str], ctx: Contexte) -> list[str]:
    """Où une écriture de git écrit : son arbre de travail, et son dossier git (`--git-dir`),
    lu depuis le dossier de `-C` (essai : `git --git-dir=<d>/.git --work-tree=<w> checkout --
    .` a écrit dans <w> ; `[source privée]`, cas 6)."""
    dossier, gits = ctx.cwd, []
    for nom, val in _options_de_tete(args):
        if nom == "-C" and val:
            dossier = absolu(ctx.developper(val) or val, dossier)
        elif nom == "--git-dir" and val:
            gits.append(absolu(ctx.developper(val) or val, dossier))
    return [depot_git(args, ctx)] + gits[-1:]


def git(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    depot, i, reglage = depot_git(args, ctx), 0, False
    lieux = lieux_git(args, ctx)
    while i < len(args) and args[i].startswith("-"):
        reglage = reglage or args[i] == "-c" or args[i].startswith("--config-env")
        i += 2 if args[i] in GIT_VALEURS else 1
    sous, reste = (args[i], args[i + 1 :]) if i < len(args) else (None, [])
    if sous is None or sous in GIT_LECTURE or _git_lecture(sous, reste):
        if reglage or _git_lance(sous, reste):
            # Un réglage `-c` (diff.external, core.fsmonitor...) ou `grep -O` lance un
            # programme : le dépôt est jugé comme écrit, et le texte comme une inconnue.
            ecrit = [
                Action("ecriture", chemin=d, detail=f"git {sous or ''} lance")
                for d in lieux
            ]
            return ecrit + inconnue("git", ["git"] + args, docs, ctx)
        return [
            ctx.cible(sous_le_depot(depot, s), "git --output")
            for s in sorties_git(reste)
        ]
    if sous == "clone":
        pos = positionnels(reste, mots("-b --branch --depth -o --origin"))
        dossier = pos[1] if len(pos) > 1 else _nom_depot(pos[0]) if pos else "."
        return [Action("ecriture", chemin=absolu(dossier, depot), detail="git clone")]
    mot = sous if sous in GIT_MOTS else "?"
    actions = [Action("ecriture", chemin=d, detail=f"git {mot}") for d in lieux]
    actions += [
        ctx.cible(sous_le_depot(depot, s), f"git {mot}")
        for s in sorties_hors_du_depot(sous, reste)
    ]
    exec_archive = sous == "archive" and any(
        abrege(a.partition("=")[0], mots("--exec")) for a in reste
    )
    if reglage or sous in GIT_LANCE or exec_archive:
        # Un réglage `-c` devant une écriture (un alias `!`, `core.pager`), ou une commande
        # donnée en argument (`rebase -x`, `bisect run`...) : texte jugé comme une inconnue.
        actions += inconnue("git", ["git"] + args, docs, ctx)
    return actions


def sorties_hors_du_depot(sous: str, reste: list[str]) -> list[str]:
    """Les chemins qu'une sous-commande d'écriture écrit hors du dépôt (W4b)."""
    if sous == "format-patch":
        return valeurs_option(reste, "o", mots("--output-directory"))
    if sous == "archive":
        return valeurs_option(reste, "o", mots("--output"))
    if sous == "config":
        return valeurs_option(reste, "f", mots("--file"))
    if sous == "checkout-index":
        return valeurs_option(reste, "\x00", mots("--prefix"))
    if sous == "init":
        dossier = positionnels(reste, mots("--template -b --initial-branch"))[:1]
        separe = valeurs_option(reste, "\x00", mots("--separate-git-dir"))
        return dossier + separe
    pos = positionnels(reste, mots("-b -B --reason"))
    if sous in ("bundle", "worktree") and len(pos) > 1 and pos[0] in ("create", "add"):
        return pos[1:2]
    return []


def _nom_depot(url: str) -> str:
    return os.path.basename(url.rstrip("/")).removesuffix(".git")


def _git_lance(sous: str | None, reste: list[str]) -> bool:
    """`git grep -O[<pager>]` ouvre les fichiers trouvés avec un programme (`git help grep` :
    « -O[<pager>], --open-files-in-pager[=<pager>] ») ; git y accepte les abréviations."""
    if sous != "grep":
        return False
    return any(
        abrege(a.partition("=")[0], mots("--open-files-in-pager"))
        or (a.startswith("-") and not a.startswith("--") and "O" in a)
        for a in reste
    )


def _git_lecture(sous: str, reste: list[str]) -> bool:
    pos = positionnels(reste)
    if sous in ("branch", "tag", "remote", "worktree"):
        return not pos or pos[0] in ("list", "show")
    if sous == "stash":
        return bool(pos) and pos[0] in ("list", "show")
    if sous == "config":
        return bool({"--get", "--list", "-l", "--get-all", "--get-regexp"} & set(reste))
    return False

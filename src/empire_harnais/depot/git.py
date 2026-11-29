"""git, toujours appelé avec son dossier git, son arbre et son index nommés.

Aucune variable git héritée ne passe (un crochet d'un autre dépôt, un GIT_DIR resté posé) :
chaque commande vise exactement le dépôt voulu. Les opérations de ce module n'écrivent que
dans le dossier git (index, objets, réglages) et dans des dossiers temporaires ; jamais dans
l'arbre de travail.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

# Variables qui déplaceraient git ailleurs que le dépôt nommé (git(1), « ENVIRONMENT VARIABLES »).
VARIABLES_DE_LIEU = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES",
    "GIT_DISCOVERY_ACROSS_FILESYSTEM", "GIT_CONFIG", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS",
)  # fmt: skip
GITLINK = "160000"


class GitEnPanne(RuntimeError):
    """Une commande git a échoué ; le message porte sa sortie d'erreur, jamais un contenu."""


class EmplacementRefuse(ValueError):
    """Le dossier git tomberait sous la racine de Hermes alors que le mode ne le veut pas."""


def resoudre(chemin: Path) -> Path:
    """Le chemin réel, liens suivis, même si sa fin n'existe pas encore."""
    chemin = Path(os.path.abspath(os.path.expanduser(str(chemin))))
    reste: list[str] = []
    while not chemin.exists() and chemin != chemin.parent:
        reste.insert(0, chemin.name)
        chemin = chemin.parent
    return chemin.resolve().joinpath(*reste)


def sous(chemin: Path, racine: Path) -> bool:
    """`chemin` est-il `racine` ou dessous, liens suivis ?"""
    c, r = resoudre(chemin), resoudre(racine)
    return c == r or r in c.parents


def verifier_emplacement(git_dir: Path, hermes: Path) -> None:
    """Mode ensemble : le dossier git ne vit ni sous la racine de Hermes, ni au-dessus d'elle."""
    if sous(git_dir, hermes):
        raise EmplacementRefuse(
            f"le dossier git {git_dir} serait sous {hermes} : une écriture en production, "
            "que le mode ensemble ne veut pas (depot.git_dir hors de chemins.hermes)"
        )
    if sous(hermes, git_dir):
        raise EmplacementRefuse(f"{hermes} serait sous le dossier git {git_dir}")


@dataclass(frozen=True)
class Git:
    git_dir: Path
    work_tree: Path
    index: Path | None = None
    delai_s: int = 600

    def avec_index(self, index: Path | None) -> Git:
        return Git(self.git_dir, self.work_tree, index, self.delai_s)

    def env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in VARIABLES_DE_LIEU}
        env |= {"GIT_DIR": str(self.git_dir), "GIT_WORK_TREE": str(self.work_tree)}
        if self.index is not None:
            env["GIT_INDEX_FILE"] = str(self.index)
        return env

    def run(self, *args: str, check: bool = True, entree: str | None = None):
        argv = [
            "git",
            f"--git-dir={self.git_dir}",
            f"--work-tree={self.work_tree}",
            *args,
        ]
        try:
            fini = subprocess.run(
                argv, capture_output=True, text=True, env=self.env(), cwd=self.work_tree,
                input=entree, timeout=self.delai_s, check=False,
            )  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitEnPanne(f"git {args[0]} : {type(exc).__name__}") from exc
        if check and fini.returncode != 0:
            raise GitEnPanne(f"git {args[0]} : {fini.stderr.strip()[:500]}")
        return fini

    def a_une_tete(self) -> bool:
        return (
            self.run("rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0
        )

    def entrees(self) -> list[tuple[str, str]]:
        """(mode, chemin) de chaque entrée de l'index."""
        sortie = self.run("ls-files", "-s", "-z").stdout
        entrees = []
        for bloc in filter(None, sortie.split("\0")):
            meta, chemin = bloc.split("\t", 1)
            entrees.append((meta.split()[0], chemin))
        return entrees

    def changes(self) -> list[str]:
        """Les chemins de l'index qui diffèrent du dernier commit (tous, avant le premier)."""
        if not self.a_une_tete():
            return [c for m, c in self.entrees() if m != GITLINK]
        sortie = self.run(
            "diff",
            "--cached",
            "--name-only",
            "--no-renames",
            "--diff-filter=d",
            "-z",
            "HEAD",
        ).stdout
        return [c for c in sortie.split("\0") if c]

    def exporter(self, chemins: list[str], dossier: Path) -> None:
        """Copie de l'index (pas de l'arbre) vers `dossier` : ce qui sera commis, octet pour octet."""
        if chemins:
            self.run("checkout-index", "-f", f"--prefix={dossier}/", "-z", "--stdin",
                     entree="\0".join(chemins))  # fmt: skip


def initialiser(git_dir: Path, branche: str, delai_s: int = 600) -> None:
    """`git init --bare` du dossier git seul : rien n'est écrit ailleurs (pas de .git posé dans
    l'arbre, contrairement à `git init --separate-git-dir`)."""
    git_dir.parent.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in VARIABLES_DE_LIEU}
    argv = ["git", "init", "-q", "--bare", "-b", branche, str(git_dir)]
    try:
        fini = subprocess.run(
            argv, capture_output=True, text=True, env=env, cwd=git_dir.parent,
            timeout=delai_s, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitEnPanne(f"git init : {type(exc).__name__}") from exc
    if fini.returncode != 0:
        raise GitEnPanne(f"git init : {fini.stderr.strip()[:500]}")

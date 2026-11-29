"""Des écritures hors des cibles connues (W4b, voies confiées par le pilote).

(c) sqlite3 écrit hors de sa base : `.output`, `.once`, `.save`, `VACUUM INTO`, `ATTACH`,
    `writefile()`, et lance par `.shell`, `.system` ; même avec `-readonly`.
(d) git écrit hors du dépôt : `format-patch -o`, `archive -o`, `config -f`, `bundle create`,
    `worktree add`, `init <dossier>`.
(e) sed : sur macOS, `-i` prend le mot suivant comme suffixe (BSD : `sed -i '' …`), et
    `w fichier` écrit ; GNU sed (`gsed`) lance une commande par `e`.

Effets constatés le 29 octobre 2026 dans un dossier d'essai (`[source privée]
preuves-w4b.txt`, cas 3c, 3d, 3e). Rouge d'abord sur l'arbre de W4 (`rouge-avant.txt`).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


@pytest.fixture
def juger(hermes: Path, reglages: dict):
    reg = construire(reglages)

    def _juger(commande: str, cwd: str = "/tmp", path: str = "/usr/bin:/bin"):
        env = {"HOME": os.environ["HOME"], "PATH": path}
        commande = commande.replace("@H", str(hermes))
        return verifier(
            analyser_bash(commande, cwd.replace("@H", str(hermes)), reg, env), reg
        )

    return _juger


SQLITE_REFUS = [
    'sqlite3 /tmp/x.db ".output @H/config.yaml" "select 1;"',
    "sqlite3 /tmp/x.db \"VACUUM INTO '@H/profiles/juriste/copie.db'\"",
    "echo '.output @H/config.yaml' | sqlite3 /tmp/x.db",
    'sqlite3 /tmp/x.db ".once @H/config.yaml" "select 1;"',
    "sqlite3 /tmp/x.db \"select writefile('@H/config.yaml', 'x');\"",
    'sqlite3 /tmp/x.db ".save @H/profiles/juriste/x.db"',
    "sqlite3 /tmp/x.db \"ATTACH '@H/profiles/juriste/a.db' AS a; create table a.t(x);\"",
    "sqlite3 -cmd '.output @H/config.yaml' /tmp/x.db 'select 1;'",
    "sqlite3 /tmp/x.db <<'EOF'\n.output @H/config.yaml\nselect 1;\nEOF",
    "sqlite3 /tmp/x.db <<< 'VACUUM INTO \"@H/config.yaml\"'",
    "sqlite3 -readonly /tmp/x.db \".output @H/config.yaml\" 'select 1;'",
    "sqlite3 /tmp/x.db 'vacuum into \"@H/config.yaml\"'",
    "sqlite3 /tmp/x.db '.shell rm @H/config.yaml'",
    "sqlite3 /tmp/x.db '.system rm @H/config.yaml'",
    "cd @H/profiles/juriste && sqlite3 /tmp/x.db '.output SOUL.md' 'select 1;'",
    "cd @H/profiles/juriste && sqlite3 /tmp/x.db '.shell rm SOUL.md'",
]
SQLITE_ACCEPTES = [
    'sqlite3 /tmp/x.db ".output /tmp/sortie.txt" "select 1;"',
    "sqlite3 /tmp/x.db \"VACUUM INTO '/tmp/copie.db'\"",
    "sqlite3 -readonly @H/kanban.db 'select count(*) from tasks;'",
    "sqlite3 'file:@H/kanban.db?mode=ro' '.tables'",
    "echo 'select 1;' | sqlite3 -readonly @H/kanban.db",
    "sqlite3 /tmp/x.db '.output stdout' 'select 1;'",
]


@pytest.mark.parametrize("commande", SQLITE_REFUS)
def test_sqlite3_qui_ecrit_hors_de_sa_base_est_refuse(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", SQLITE_ACCEPTES)
def test_sqlite3_hors_zone_ou_en_lecture_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# Seconde reprise de W4b, manque 3 : sqlite3 3.43.2 accepte les commandes à point abrégées
# (essai : `.out`, `.outp`, `.o`, `.on`, `.bac`, `.sav`, `.cl`, `.tr`, `.op`, `.lo` ont écrit leur
# fichier ; `.sh`, `.syst`, `.sys` ont lancé leur commande ; `[source privée]
# preuves-w4b2.txt`, cas 3). Tout préfixe d'une commande qui écrit, lance ou reste illisible.
SQLITE_ABREGE_REFUS = (
    [
        f'sqlite3 /tmp/x.db ".{p} @H/config.yaml" "select 1;"'
        for p in ("out", "outp", "o", "on", "onc", "bac", "sav", "cl", "tr", "op", "lo")
    ]
    + [
        f"sqlite3 /tmp/x.db '.{p} rm @H/config.yaml'"
        for p in ("sh", "syst", "sys", "she")
    ]
    + [
        "cd @H/profiles/juriste && sqlite3 /tmp/x.db '.out SOUL.md' 'select 1;'",
        "cd @H/profiles/juriste && sqlite3 /tmp/x.db '.sh rm SOUL.md'",
        "echo '.outp @H/config.yaml' | sqlite3 /tmp/x.db",
        "sqlite3 -readonly @H/kanban.db '.rea /tmp/s.sql'",
        "sqlite3 /tmp/x.db '.on -x' 'select 1;' @H",
        # `|commande` : toute la suite de la ligne est la commande (essai : `.output '|touch a
        # b'` crée a et b, `.o |touch c` crée c ; `preuves-w4b2.txt`, cas 3).
        "sqlite3 /tmp/x.db '.output |rm @H/config.yaml' 'select 1;'",
        "sqlite3 /tmp/x.db \".output '|rm @H/config.yaml'\" 'select 1;'",
        "sqlite3 /tmp/x.db '.o |rm -f /tmp/a @H/config.yaml'",
        "cd @H/profiles/juriste && sqlite3 /tmp/x.db '.once |rm SOUL.md' 'select 1;'",
    ]
)
SQLITE_ABREGE_ACCEPTES = [
    "sqlite3 /tmp/x.db '.out /tmp/s.txt' 'select 1;'",
    "sqlite3 -readonly @H/kanban.db '.tables'",
    "sqlite3 -readonly @H/kanban.db '.schema tasks'",
    "sqlite3 -readonly @H/kanban.db '.mode csv' '.headers on' 'select 1;'",
    "sqlite3 -readonly @H/kanban.db '.show'",
    "sqlite3 -readonly @H/kanban.db '.indexes'",
    "sqlite3 -readonly @H/kanban.db '.output |cat' 'select 1;'",
]


@pytest.mark.parametrize("commande", SQLITE_ABREGE_REFUS)
def test_sqlite3_commande_a_point_abregee_est_jugee(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", SQLITE_ABREGE_ACCEPTES)
def test_sqlite3_lecture_a_point_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


GIT_REFUS = [
    "git -C /tmp/d format-patch -o @H/profiles/juriste HEAD~1",
    "git -C /tmp/d format-patch -o@H/profiles/juriste HEAD~1",
    "git -C /tmp/d format-patch --output-directory=@H/profiles/juriste HEAD~1",
    "git -C /tmp/d format-patch --output-directory @H/profiles/juriste HEAD~1",
    "git -C /tmp/d archive -o @H/config.yaml HEAD",
    "git -C /tmp/d archive --output=@H/config.yaml HEAD",
    "git -C /tmp/d config -f @H/config.yaml kanban.x y",
    "git config --file=@H/config.yaml a.b c",
    "git config --fil @H/config.yaml a.b c",
    "git -C /tmp/d bundle create @H/profiles/juriste/b.bundle HEAD",
    "git -C /tmp/d worktree add @H/profiles/juriste/wt",
    "git init @H/profiles/juriste/depot",
    "git init --separate-git-dir=@H/profiles/juriste/g /tmp/n",
    "git -C /tmp/d checkout-index -a --prefix=@H/profiles/juriste/",
    # Voisins : une écriture de git qui lance une commande donnée en argument, ou un réglage
    # `-c` devant une écriture (un alias `!`, `core.pager`), comme `-c` devant une lecture.
    "git -c alias.x='!rm @H/config.yaml' x",
    "git -C /tmp/d -c core.pager='rm @H/config.yaml' commit -m x",
    "git -C /tmp/d difftool -y -x 'rm @H/config.yaml'",
    "git -C /tmp/d rebase -x 'rm @H/config.yaml' HEAD~1",
    "git -C /tmp/d bisect run rm @H/config.yaml",
    "git -C /tmp/d submodule foreach 'rm @H/config.yaml'",
    "git -C /tmp/d filter-branch --tree-filter 'rm @H/config.yaml' HEAD",
]
GIT_ACCEPTES = [
    "git -C /tmp/d format-patch -o /tmp/patches HEAD~1",
    "git -C /tmp/d archive -o /tmp/a.tar HEAD",
    "git config -f @H/hermes-agent/.git/config --get core.bare",
    "git config --file /tmp/x.cfg a.b c",
    "git -C /tmp/d worktree add /tmp/wt",
    "git -C /tmp/d bundle create /tmp/b.bundle HEAD",
    "git init /tmp/nouveau",
    "git -C /tmp/d rebase -x 'make test' HEAD~1",
    "git -C /tmp/d commit -m 'lire @H/config.yaml'",
]


@pytest.mark.parametrize("commande", GIT_REFUS)
def test_git_qui_ecrit_hors_du_depot_est_refuse(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", GIT_ACCEPTES)
def test_git_qui_ecrit_hors_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# Seconde reprise de W4b, manque 6 : `--work-tree=X` et `--git-dir=X` (forme à `=`), et le
# dossier git d'une écriture (essai : `git --git-dir=<d>/.git --work-tree=<w> checkout -- .`
# et `git -C <d> --work-tree=<w> checkout HEAD -- f` ont écrit dans <w> ; `preuves-w4b2.txt`,
# cas 6).
GIT_ARBRE_REFUS = [
    "git --git-dir=/tmp/d/.git --work-tree=@H checkout -- .",
    "git -C /tmp/d --work-tree=@H/profiles/juriste checkout HEAD -- SOUL.md",
    "git --work-tree=@H/profiles/juriste --git-dir=/tmp/d/.git reset --hard",
    "git --git-dir=@H/profiles/juriste/.git --work-tree=/tmp/w checkout -- .",
    "git --git-dir @H/profiles/juriste/.git --work-tree /tmp/w commit -m x",
    "cd @H/profiles/juriste && git --git-dir=/tmp/d/.git checkout -- .",
    "git -C /tmp/d --work-tree=@H -c diff.external=x diff",
]
GIT_ARBRE_ACCEPTES = [
    "git --git-dir=/tmp/d/.git --work-tree=/tmp/w checkout -- .",
    "git -C /tmp/d --work-tree=/tmp/w checkout HEAD -- f",
    "git --git-dir=@H/hermes-agent/.git log -1",
    "git --work-tree=@H --git-dir=/tmp/d/.git status",
]


@pytest.mark.parametrize("commande", GIT_ARBRE_REFUS)
def test_git_arbre_ou_dossier_git_a_egal_est_juge(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", GIT_ARBRE_ACCEPTES)
def test_git_arbre_ou_dossier_git_hors_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


SED_ACCEPTES = [
    "sed -i '' 's/^x$/y/' /private/tmp/f",
    "sed -i '' -e 's/^x$/y/' /private/tmp/f",
    "sed -E -i '' 's/a$/b/' /tmp/f",
    "sed -i '' \"s/x/$V/\" /tmp/f",
    "sed -i.bak 's/^x$/y/' /tmp/f",
    "sed -n '/x$/p' @H/config.yaml",
    "sed 's/new/old/' @H/config.yaml",
]
SED_REFUS = [
    "sed -i '' 's/x/y/' @H/config.yaml",
    "sed -i '' 's/^x$/y/' @H/config.yaml",
    "sed -i '' -e 's/x/y/' @H/profiles/juriste/SOUL.md",
    "cd @H/profiles/juriste && sed -i '' 's/a/b/' SOUL.md",
    "sed -i '' 's/x/y/' $F",
    "sed -n 'w @H/config.yaml' /tmp/a",
    "sed 's/x/y/w @H/config.yaml' /tmp/a",
    "sed -e 's/x/y/' -e 'w @H/config.yaml' /tmp/a",
    "gsed '1e rm @H/config.yaml' /tmp/a",
    "gsed 's/.*/rm @H\\/config.yaml/e' /tmp/a",
    "gsed -i '' 's/x/y/' @H/config.yaml",
    "gsed -i 's/x/y/' @H/config.yaml",
]


@pytest.mark.parametrize("commande", SED_ACCEPTES)
def test_sed_hors_zone_ou_en_lecture_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


@pytest.mark.parametrize("commande", SED_REFUS)
def test_sed_qui_ecrit_dans_une_zone_est_refuse(juger, commande: str):
    assert not juger(commande).accepte, commande


def test_sed_inconnu_lit_les_deux_facons(juger):
    """Sans `sed` trouvé dans le PATH, le garde ne sait pas s'il est BSD ou GNU : il juge les
    deux lectures, et l'expression lue comme un fichier par GNU est une cible illisible."""
    assert not juger("sed -i '' 's/^x$/y/' /tmp/f", path="/nulle/part").accepte
    assert juger("sed -i '' 's/x/y/' /tmp/f", path="/nulle/part").accepte

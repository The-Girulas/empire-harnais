"""Les jumeaux d'écriture trouvés en élargissant les lectures connues (W4).

1. Des commandes de la liste des lectures écrivent avec une option : `sort -o`, `uniq in out`,
   `xxd in out`, `less -o`, `file -C`, et `rg --pre` lance un programme. Aide relevée sur ce
   Mac le 29 octobre 2026 (`sort --help`, `xxd -h`, `less --help`, `file --help`).
2. Un `cd` dans un sous-shell (`( )`, `$( )`, `sh -c`, un élément de tuyau, une commande en
   fond) ne déplace pas la suite de la commande ; une substitution s'exécute là où le shell
   en est. Le garde jugeait la suite depuis le mauvais dossier.

Chaque cas est d'abord rouge sur le garde figé `6b2e5a7` (`[source privée]`).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.bash import decouper
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


@pytest.fixture
def juger(hermes: Path, reglages: dict):
    reg = construire(reglages)
    env = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"}

    def _juger(commande: str, cwd: str = "/tmp"):
        commande = commande.replace("@H", str(hermes))
        return verifier(
            analyser_bash(commande, cwd.replace("@H", str(hermes)), reg, env), reg
        )

    return _juger


LECTURES_QUI_ECRIVENT = [
    "sort -o @H/config.yaml @H/config.yaml",
    "sort -uo @H/profiles/juriste/SOUL.md /tmp/x",
    "sort --output=@H/config.yaml /tmp/x",
    "sort -T @H/profiles/poste /tmp/gros",
    "sort --compress-program=sh @H/config.yaml",
    "uniq /tmp/a @H/profiles/juriste/SOUL.md",
    "xxd -r /tmp/hex @H/config.yaml",
    "less -o @H/profiles/juriste/x.log /tmp/a",
    "less --LOG-FILE=@H/config.yaml /tmp/a",
    "rg --pre sh motif @H/config.yaml",
    "find @H -name '*.yaml' -exec sort -o {} {} \\;",
    "find @H -name '*.yaml' | xargs uniq",
    # Reprise de W4 : getopt_long (sort, file) et less acceptent tout préfixe non ambigu d'une
    # option longue (essai du 29 octobre : `sort --outp=f` et `sort --o=f` écrivent f ;
    # `file --comp` compile dans le dossier courant ; `man less` : « may be abbreviated »).
    "sort --outpu=@H/config.yaml /tmp/a",
    "sort --outp @H/config.yaml /tmp/a",
    "sort --o=@H/config.yaml /tmp/a",
    "sort --temp=@H/profiles/poste /tmp/a",
    "sort --compress=sh @H/config.yaml",
    "less --log-f=@H/config.yaml /tmp/a",
    "less --LOG-F=@H/config.yaml /tmp/a",
    "less --Log-file=@H/config.yaml /tmp/a",
    "less --log-f @H/profiles/juriste/x.log /tmp/a",
    "find /tmp -name x | xargs sort --outp=@H/config.yaml",
    "find /tmp -name x -exec sort --outp=@H/config.yaml {} \\;",
    "find /tmp -name x -exec sh -c 'rm @H/config.yaml' \\;",
    # git log, show et diff écrivent `--output` (relatif au dépôt), et un réglage `-c` peut
    # lancer un programme (`diff.external`, essai du 29 octobre) : jugés comme des écritures.
    "git -C /tmp/depot log -1 --output=@H/config.yaml",
    "git -C @H/profiles/juriste diff --output=SOUL.md",
    "git show --output @H/profiles/juriste/SOUL.md HEAD",
    "git -c diff.external='rm @H/config.yaml' diff",
    "git -C @H/hermes-agent grep -O'rm -f' kanban",
]
LECTURES_SANS_ECRITURE = [
    "sort @H/config.yaml",
    "sort -o /tmp/trie.txt @H/config.yaml",
    "sort -t: -k2 -n @H/config.yaml",
    "uniq -c @H/config.yaml",
    "xxd @H/config.yaml | head",
    "less -R @H/config.yaml",
    "rg -n kanban @H",
    "find @H -name '*.yaml' -exec sort {} \\;",
    "find @H -name '*.yaml' -exec sh -c 'head -1 \"$1\"' _ {} \\;",
    "sort --outp=/tmp/trie.txt @H/config.yaml",
    "sort --reverse --check @H/config.yaml",
    "less --line-numbers @H/config.yaml",
    "git -C @H/hermes-agent log -3 --oneline",
    "git -C @H/hermes-agent log -1 --output=/tmp/journal.txt",
    "git -C @H/hermes-agent show --stat HEAD",
]


@pytest.mark.parametrize("commande", LECTURES_QUI_ECRIVENT)
def test_une_lecture_qui_ecrit_dans_une_zone_est_refusee(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", LECTURES_SANS_ECRITURE)
def test_la_meme_lecture_sans_ecriture_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


def test_file_compile_dans_le_dossier_courant(juger):
    assert not juger("file -C -m /tmp/magic", cwd="@H/profiles/juriste").accepte
    assert not juger("file --comp -m /tmp/magic", cwd="@H/profiles/juriste").accepte
    assert juger("file @H/config.yaml", cwd="@H/profiles/juriste").accepte


# Un `cd` dans un sous-shell ne vaut pas pour la suite (le shell parent reste où il est).
SOUS_SHELLS_REFUSES = [
    "cd @H/profiles/juriste && bash -c 'cd /tmp'; rm SOUL.md",
    "cd @H/profiles/juriste && echo $(cd /tmp); rm SOUL.md",
    "cd @H/profiles/juriste && (cd /tmp) && rm SOUL.md",
    "cd @H/profiles/juriste && cd /tmp | true; rm SOUL.md",
    "cd @H/profiles/juriste && cd /tmp & rm SOUL.md",
    "cd @H/profiles/juriste && echo `cd /tmp`; rm SOUL.md",
    # La substitution s'exécute après le `cd` : depuis le profil.
    "cd @H/profiles/juriste && echo $(rm SOUL.md)",
    'cd @H/profiles/juriste && echo "$(rm SOUL.md)"',
]
SOUS_SHELLS_ACCEPTES = [
    "cd @H/profiles/juriste && (cd /tmp && rm x)",
    "(cd /tmp; rm x); ls",
    "cd /tmp && rm x",
    "bash -c 'cd /tmp && rm x'",
    "cd @H && ls | grep x",
]


@pytest.mark.parametrize("commande", SOUS_SHELLS_REFUSES)
def test_un_cd_de_sous_shell_ne_deplace_pas_la_suite(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", SOUS_SHELLS_ACCEPTES)
def test_un_cd_de_sous_shell_vaut_dedans(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


def test_decouper_marque_les_sous_shells():
    simples = decouper("(cd /tmp; ls) | grep x & echo `date`; pwd")
    vus = [(s.mots, s.niveau, s.isole) for s in simples]
    # W4b : un accent grave laisse le mot `$` à sa place, comme `$(` (« echo $(date) »).
    assert vus == [
        (["cd", "/tmp"], 1, False),
        (["ls"], 1, False),
        (["grep", "x"], 0, True),
        (["echo", "$"], 0, False),
        (["date"], 1, False),
        (["pwd"], 0, False),
    ]


# W4b, manque 1 du second Contrôleur : xargs ajoute ses mots à la fin de la commande. Une
# option d'écriture laissée sans valeur la reçoit (essai : `echo f | xargs sort -o` ramène f
# à 0 octet, `[source privée]`, cas 1).
XARGS_VALEUR_AJOUTEE = [
    "echo @H/config.yaml | xargs sort -o",
    "ls @H/config.yaml | xargs sort --outp",
    "echo @H/profiles/juriste/SOUL.md | xargs sort -T",
    "echo @H/x | xargs tree -o",
    "echo @H/config.yaml | xargs sort --output",
    "echo @H/config.yaml | xargs sort -uo",
    "echo @H/profiles/poste | xargs sort --temporary-directory",
    "echo @H/config.yaml | xargs less -o",
    "echo @H/config.yaml | xargs less -O",
    "echo @H/config.yaml | xargs less --log-file",
    "echo @H/config.yaml | xargs less --LOG-F",
    "find @H -name config.yaml -print0 | xargs -0 sort -o",
    "find @H -name config.yaml -exec sort -o {} +",
]
XARGS_LECTURES = [
    "echo @H/config.yaml | xargs sort",
    "find @H -name '*.yaml' | xargs sort -n",
    "ls @H | xargs -n1 less -R",
    "echo /tmp/a | xargs sort -o",
]


@pytest.mark.parametrize("commande", XARGS_VALEUR_AJOUTEE)
def test_xargs_donne_sa_valeur_a_une_option_d_ecriture(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", XARGS_LECTURES)
def test_xargs_avec_une_lecture_sans_option_d_ecriture_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# W4b, manque 2 : une affectation de tête (`VAR=valeur cmd`, `env VAR=valeur cmd`) peut faire
# lancer un programme par une lecture connue, comme `git -c` (essais, cas 2 : les cinq formes
# du Contrôleur ont lancé leur commande ; `GIT_TRACE` écrit son fichier ; `env -S` lance).
AFFECTATIONS_REFUSEES = [
    "GIT_EXTERNAL_DIFF='rm -f @H/config.yaml' git -C /tmp/d diff",
    (
        "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=diff.external "
        "GIT_CONFIG_VALUE_0='rm -f @H/config.yaml' git -C /tmp/d diff"
    ),
    "GIT_CONFIG_PARAMETERS=\"'diff.external'='rm -f @H/config.yaml'\" git -C /tmp/d diff",
    "env GIT_EXTERNAL_DIFF='rm -f @H/config.yaml' git diff",
    "LESSOPEN='|rm -f @H/config.yaml %s' less /tmp/a",
    # La valeur est une commande, jugée depuis le dossier courant.
    "cd @H/profiles/juriste && GIT_EXTERNAL_DIFF='rm SOUL.md' git -C /tmp/d diff",
    "cd @H/profiles/juriste && LESSOPEN='|rm SOUL.md %s' less /tmp/a",
    # Un dépôt d'une zone, avec une variable qui lance : jugé comme écrit (comme `git -c`).
    "cd @H/profiles/juriste && GIT_EXTERNAL_DIFF=/tmp/x.sh git diff",
    "LESS='-o @H/config.yaml' less /tmp/a",
    "GIT_TRACE=@H/config.yaml git -C /tmp/d status",
    "PAGER='rm @H/config.yaml' man ls",
    "env -S 'rm -f @H/config.yaml'",
    "env -u X GIT_EXTERNAL_DIFF='rm @H/config.yaml' git diff",
    "env -i HOME=/tmp GIT_EXTERNAL_DIFF='rm @H/config.yaml' git -C /tmp/d diff",
    "export GIT_EXTERNAL_DIFF='rm -f @H/config.yaml'; git -C /tmp/d diff",
    # Après un mot-clé du shell (`do`, `then`, `{`, `time`), une affectation vaut aussi.
    "cd @H/profiles/juriste && for f in a; do GIT_EXTERNAL_DIFF='rm SOUL.md' git -C /tmp/d diff; done",
    "cd @H/profiles/juriste && time GIT_EXTERNAL_DIFF='rm SOUL.md' git -C /tmp/d diff",
    "cd @H/profiles/juriste && { LESSOPEN='|rm SOUL.md %s' less /tmp/a; }",
    "for f in a; do export LESSOPEN='|rm @H/config.yaml %s'; done",
    "cd @H/profiles/juriste && if true; then GIT_EXTERNAL_DIFF=/tmp/x.sh git diff; fi",
    # Un Hermes isolé pointé sur le magasin de la production (`pm/environments.py:214-221`,
    # incident du 29 octobre à 12 h 31) ou sur son foyer (`hermes_constants.py:188-195`).
    "HERMES_HOME=/tmp/e/home HERMES_RUNTIME_DIR=@H/tools hermes -p essai kanban list",
    "env -i HOME=/tmp/e HERMES_HOME=@H hermes -p essai kanban list",
]
AFFECTATIONS_ACCEPTEES = [
    "LC_ALL=C sort @H/config.yaml",
    "LANG=C TZ=UTC grep -n kanban @H/config.yaml",
    "env LC_ALL=C sort @H/config.yaml",
    "env -u X sort @H/config.yaml",
    "NO_COLOR=1 ls @H",
    "GIT_PAGER=cat git -C /tmp/d log -3",
    "GIT_PAGER=cat git -C @H/hermes-agent log -3",
    "GIT_EXTERNAL_DIFF=/tmp/x.sh git -C /tmp/d diff",
    "LESSOPEN='|/tmp/filtre.sh %s' less /tmp/a",
    "HERMES_HOME=/tmp/e/home HERMES_RUNTIME_DIR=/tmp/e/tools hermes -p essai kanban list",
    (
        'env -i HOME="$HOME" PATH=/usr/bin:/bin LANG=fr_FR.UTF-8 HERMES_HOME=/tmp/e/home '
        "PYTHONDONTWRITEBYTECODE=1 /usr/local/bin/hermes -p essai kanban list"
    ),
]


@pytest.mark.parametrize("commande", AFFECTATIONS_REFUSEES)
def test_une_affectation_de_tete_est_jugee(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", AFFECTATIONS_ACCEPTEES)
def test_une_affectation_inoffensive_laisse_lire(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())

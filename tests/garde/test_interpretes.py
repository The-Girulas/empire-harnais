"""Le code qui n'est pas dans les mots de la commande (W4b, voies confiées par le pilote).

(a) Un interpréteur qui lit son programme sur l'entrée standard (tuyau, heredoc, chaîne `<<<`,
    `<( )`, `-`, `/dev/stdin`) : le programme est ailleurs dans le texte, la commande est jugée
    sur le texte entier, comme un shell qui lit un tuyau.
(b) `eval` et `sh -c` dont le code sort d'une substitution ou d'une variable : jugés sur le
    texte entier ; une variable connue est développée, puis jugée.

Effets constatés le 29 octobre 2026 dans un dossier d'essai (`[source privée]
preuves-w4b.txt`, cas 3a et 3b) : chaque forme a écrit son témoin. Rouge d'abord sur l'arbre
de W4 (`[source privée]`).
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
    env = {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"}

    def _juger(commande: str, cwd: str = "/tmp"):
        commande = commande.replace("@H", str(hermes))
        return verifier(
            analyser_bash(commande, cwd.replace("@H", str(hermes)), reg, env), reg
        )

    return _juger


PY = "import os; os.remove('@H/config.yaml')"
ENTREE_REFUS = [
    f'echo "{PY}" | python3',
    f"cat <<'EOF' | python3\n{PY}\nEOF",
    f'python3 <<< "{PY}"',
    f'python3 <(echo "{PY}")',
    f'echo "{PY}" | python3 -',
    f'echo "{PY}" | python3 /dev/stdin',
    f'echo "{PY}" | python3 -u',
    f'echo "{PY}" | /usr/bin/python3.9 -B',
    f'echo "{PY}" | python3 -W ignore',
    "echo \"unlink '@H/config.yaml'\" | perl",
    "echo \"unlink '@H/config.yaml'\" | perl -MEncode",
    "echo \"File.delete('@H/config.yaml')\" | ruby",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | node",
    "echo 'exec rm @H/config.yaml' | tclsh",
    "echo 'do shell script \"rm @H/config.yaml\"' | osascript",
    'echo \'BEGIN { print "x" > "@H/config.yaml" }\' | awk -f -',
    'echo \'BEGIN { print "x" > "@H/config.yaml" }\' | awk -f /dev/stdin',
    "echo 'rm @H/config.yaml' | bash /dev/stdin",
    "echo 'rm @H/config.yaml' | source /dev/stdin",
    "echo 'rm @H/config.yaml' | . /dev/fd/0",
    "printf 'w @H/config.yaml\\nq\\n' | ed -s /tmp/a",
    "echo 'rm @H/config.yaml' | fish",
    "echo 'rm @H/config.yaml' | at now",
    "printf 'all:\\n\\trm @H/config.yaml\\n' | make -f -",
    "echo 'rm @H/config.yaml' | sudo -s",
    "sudo -e @H/config.yaml",
    "vim -c 'w @H/config.yaml' /tmp/a",
    # Les lanceurs : env -S, uv run, arch, xcrun.
    f"echo \"{PY}\" | env -S 'python3 -u'",
    f'echo "{PY}" | uv run python3',
    f'echo "{PY}" | arch -arm64 python3',
    f'echo "{PY}" | xcrun python3',
    f'echo "{PY}" | ipython',
    "echo 'rm(\"@H/config.yaml\")' | julia",
    "echo 'Remove-Item @H/config.yaml' | pwsh -",
    f'echo "{PY}" | PYTHON3',
]
ENTREE_ACCEPTES = [
    "python3 -c 'print(1)'",
    "echo 'print(1)' | python3",
    "cat @H/config.yaml | python3 -m json.tool",
    "cat /tmp/x.json | python3 -c 'import json,sys; print(json.load(sys.stdin))'",
    "python3 /tmp/script.py < @H/config.yaml",
    "echo x | perl -ne 'print'",
    "printf 'p\\n' | ed -s /tmp/a",
    "echo hi | node -e 'process.stdin.pipe(process.stdout)'",
    "awk -F: '{print $1}' @H/config.yaml",
]


@pytest.mark.parametrize("commande", ENTREE_REFUS)
def test_un_programme_lu_sur_l_entree_standard_est_juge(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", ENTREE_ACCEPTES)
def test_un_programme_donne_en_argument_garde_sa_lecture(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


PRODUIT_REFUS = [
    "eval \"$(printf 'rm %s' @H/config.yaml)\"",
    'bash -c "$(echo rm @H/config.yaml)"',
    "eval `echo rm @H/config.yaml`",
    'sh -c "`echo rm @H/config.yaml`"',
    "C='rm @H/config.yaml'; eval \"$C\"",
    "C='rm @H/config.yaml'; $C",
    "C='rm @H/config.yaml'; bash -c \"$C\"",
    'eval "$X @H/config.yaml"',
    "cd @H/profiles/juriste && C='rm SOUL.md' && eval \"$C\"",
    # Une variable inconnue dans un argument : eval la réanalyse (« cat ; rm … »).
    'eval "cat $X @H/config.yaml"',
    # Une substitution en tête produit la commande, hors de tout eval.
    "$(echo rm) @H/config.yaml",
    "`echo rm` @H/config.yaml",
    "cd @H/profiles/juriste && $(echo rm) SOUL.md",
]
PRODUIT_ACCEPTES = [
    'eval "$(/opt/homebrew/bin/brew shellenv)"',
    'bash -c "$(cat /tmp/script.sh)"',
    "C='ls /tmp'; eval \"$C\"",
    "C=ls; $C @H",
    "eval 'ls @H'",
]


@pytest.mark.parametrize("commande", PRODUIT_REFUS)
def test_un_code_produit_a_l_execution_est_juge(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", PRODUIT_ACCEPTES)
def test_un_code_produit_sans_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# Seconde reprise de W4b (Contrôleur de W4b). Effets constatés le 29 octobre 2026 dans un
# dossier d'essai (`[source privée]`, cas 1, 2, 4 et 5).
# Manque 1 : perl. Une lettre à valeur (`-M`, `-m`, `-I`, `-x`, `-0`, `-C`, `-d`, `-D`, `-l`,
# `-F`) n'est pas `-i` : `-Mstrict` n'est pas une édition en place. Et une édition en place
# n'exempte pas le programme d'être jugé (`perl -i -e 'unlink …' f` a supprimé son témoin).
PERL_REFUS = [
    "echo 'unlink \"@H/config.yaml\"' | perl -Mstrict",
    "echo 'unlink \"@H/config.yaml\"' | perl -Mwarnings",
    "echo 'unlink \"@H/config.yaml\"' | perl -MFile::Find",
    "perl -Mstrict -e 'unlink \"@H/config.yaml\"'",
    "echo 'unlink \"@H/config.yaml\"' | perl -l - mot",
    "echo 'unlink \"@H/config.yaml\"' | perl -0 - mot",
    "perl -i -e 'unlink \"@H/config.yaml\"' /tmp/f",
    "cd @H/profiles/juriste && perl -lpi -e 's/a/b/' SOUL.md",
    "cd @H/profiles/juriste && perl -0777 -pi -e 's/a/b/' SOUL.md",
    "cd @H/profiles/juriste && perl -Mstrict -pi -e 's/a/b/' SOUL.md",
    # Le voisin : ruby a le même `-i` (`ruby -h`), ses fichiers sont des écritures.
    "cd @H/profiles/juriste && ruby -pi -e '$_.upcase!' SOUL.md",
    "cd @H/profiles/juriste && ruby -i.bak -ne 'print' SOUL.md",
]
PERL_ACCEPTES = [
    "perl -Mstrict -e 'print 1'",
    "echo x | perl -Mstrict -ne 'print'",
    "perl -pi -e 's/a/b/' /tmp/f",
    "perl -lpi -e 's/a/b/' /tmp/f",
    "cat @H/config.yaml | perl -MJSON::PP -ne 'print'",
    "ruby -pi -e '$_.upcase!' /tmp/f",
    "echo x | ruby -W0 -ne 'print'",
]


@pytest.mark.parametrize("commande", PERL_REFUS)
def test_perl_lettre_a_valeur_n_est_pas_en_place(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", PERL_ACCEPTES)
def test_perl_lecture_ou_hors_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# Manque 2 : les options à valeur des shells (`-o`, `+o`, `-O`, `+O`, `--rcfile`,
# `--init-file`, `--emulate` de zsh, `-R` de ksh). `pipefail` n'est pas un fichier de script.
SHELL_REFUS = [
    "echo 'rm @H/config.yaml' | bash -o pipefail",
    "echo 'rm @H/config.yaml' | bash -euo pipefail",
    "echo 'rm @H/config.yaml' | bash -O extglob",
    "echo 'rm @H/config.yaml' | zsh -o errexit",
    "echo 'rm @H/config.yaml' | bash +o history",
    "echo 'rm @H/config.yaml' | bash --rcfile /dev/null",
    "echo 'rm @H/config.yaml' | ksh -o errexit",
    "echo 'rm @H/config.yaml' | zsh --emulate sh",
    "cd @H/profiles/juriste && echo 'rm SOUL.md' | bash -o pipefail",
    # `-c` n'a pas à être le dernier mot avant le script : le script est le premier positionnel.
    "bash -c -o pipefail 'rm @H/config.yaml'",
    "cd @H/profiles/juriste && bash -ce 'rm SOUL.md'",
    "cd @H/profiles/juriste && bash -c -e 'rm SOUL.md'",
]
SHELL_ACCEPTES = [
    "bash -o pipefail /tmp/script.sh",
    "cat @H/config.yaml | bash -o pipefail /tmp/lire.sh",
    "bash -euo pipefail -c 'ls /tmp'",
    "bash -c -o pipefail 'ls /tmp'",
    "bash -ce 'cat @H/config.yaml'",
]


@pytest.mark.parametrize("commande", SHELL_REFUS)
def test_shell_option_a_valeur_n_est_pas_un_script(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", SHELL_ACCEPTES)
def test_shell_option_a_valeur_hors_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


# Manques 4 et 5 : patch lit son diff (ses cibles) sur l'entrée standard sans `-i` ni fichier
# de diff ; deno, bun et m4 lisent leur programme sur l'entrée standard ; uvx, npx et bunx
# lancent l'interpréteur qu'on leur nomme.
PATCH = "printf -- '--- @H/config.yaml\\n+++ @H/config.yaml\\n@@ -1 +1 @@\\n-a\\n+b\\n'"
PATCH_REL = "printf -- '--- SOUL.md\\n+++ SOUL.md\\n@@ -1 +1 @@\\n-a\\n+b\\n'"
STDIN_REFUS = [
    f"{PATCH} | patch -p0",
    f"{PATCH} | patch -p0 -",
    f"{PATCH} | patch -p0 -i -",
    f"{PATCH} | patch --strip 0 /tmp/a",
    f"cd @H/profiles/juriste && {PATCH_REL} | patch -p0",
    "patch -p1 -d @H/profiles/juriste < /tmp/x.diff",
    "patch -p0 --dir=@H/profiles/juriste < /tmp/x.diff",
    "echo \"Deno.removeSync('@H/config.yaml')\" | deno run -A -",
    "echo \"Deno.removeSync('@H/config.yaml')\" | deno",
    "echo \"Deno.removeSync('@H/config.yaml')\" | deno repl",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | bun run -",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | bun repl",
    "echo 'syscmd(rm @H/config.yaml)' | m4",
    "echo 'syscmd(rm @H/config.yaml)' | m4 /tmp/a.m4 -",
    f'echo "{PY}" | uvx python',
    f'echo "{PY}" | uvx --offline python@3.12',
    f'echo "{PY}" | uvx --from x python3',
    "echo \"require('fs').rmSync('@H/config.yaml')\" | npx node",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | npx --offline node@20",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | bunx node",
    "echo \"require('fs').rmSync('@H/config.yaml')\" | bun x node",
    "cd @H/profiles/juriste && npx -c 'rm SOUL.md'",
]
STDIN_ACCEPTES = [
    "patch -p1 < /tmp/x.diff",
    "patch -p1 -i /tmp/x.diff",
    "patch --dry-run -p1 -i /tmp/x.diff",
    "printf -- '--- /tmp/a\\n+++ /tmp/a\\n@@ -1 +1 @@\\n-a\\n+b\\n' | patch -p0",
    "git -C /tmp/d diff | patch -p1 -d /tmp/w",
    "deno run -A /tmp/script.ts",
    "deno eval 'console.log(1)'",
    "cat @H/config.yaml | deno run -A /tmp/lire.ts",
    "bun run /tmp/x.ts",
    "m4 /tmp/x.m4",
    "uvx ruff check /tmp/x.py",
    "npx prettier --check /tmp/x.js",
    "echo 'print(1)' | uvx python",
]


@pytest.mark.parametrize("commande", STDIN_REFUS)
def test_cibles_ou_programme_sur_l_entree_standard_juges(juger, commande: str):
    assert not juger(commande).accepte, commande


@pytest.mark.parametrize("commande", STDIN_ACCEPTES)
def test_cibles_ou_programme_hors_zone_passent(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


def test_patch_ecrit_dans_son_dossier(juger):
    """Un diff à chemins relatifs écrit dans le dossier de patch : depuis une zone, sans que le
    texte la nomme, il est refusé (essai : `cd <d> && printf … | patch -p0` a modifié <d>/r.txt)."""
    zone = "@H/profiles/juriste"
    assert not juger(f"{PATCH_REL} | patch -p0", cwd=zone).accepte
    assert not juger("patch -p1 < /tmp/x.diff", cwd=zone).accepte
    assert not juger("patch -p1 -i /tmp/x.diff", cwd=zone).accepte
    assert juger("patch -p1 -i /tmp/x.diff", cwd="/tmp").accepte

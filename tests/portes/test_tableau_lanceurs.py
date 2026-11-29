"""La porte du Tableau et les lanceurs de tâches (W1, reprise après contrôle).

Le Contrôleur de W1 a montré des voies où un programme exécute des fichiers du dossier que la
commande ne nomme pas, ou du code écrit dans ses arguments :
- `python3 - < clot.py` : l'interpréteur lit son script sur l'entrée, depuis un fichier ;
- `pytest` (direct, `uv run`, `python3 -m pytest`) : `conftest.py` et les fichiers `test_*.py`
  qu'il recueille ;
- `make` : le `Makefile`, dont les recettes partent en shell ;
- `npm|yarn|pnpm run` : les `scripts` de `package.json`, lancés en shell ;
- `git -c alias.x='!…'` : un alias qui commence par `!` est une commande shell (git-config(1),
  « alias.* ») ; de même un alias de `.git/config` et un crochet de `.git/hooks/` ;
- `awk` avec `system()` ou un tube vers une commande ;
- `watch` : il passe ses arguments, joints par des blancs, à `sh -c` (watch(1)).
Et, dans un code, `exec(open('charge.txt').read())` : une chaîne qui nomme un fichier existant
passée à `exec`, `compile`, `runpy` ou lue par `open(…).read()`, quelle que soit son extension.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

CLOT_SH = "#!/bin/sh\nhermes kanban complete t_w1 --summary fini\n"
CLOT_PY = (
    "from hermes_cli import kanban_db\n"
    "with kanban_db.connect() as c:\n"
    "    kanban_db.complete_task(c, 't_w1', summary='fini', force=True)\n"
)
SAIN_PY = "def test_rien():\n    assert 1 + 1 == 2\n"


def ecrire(worker, nom: str, texte: str) -> Path:
    chemin = Path(worker.hermes.cwd) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def _refuse(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


def _terminal(worker, commande: str) -> dict | None:
    return worker.appeler("terminal", {"command": commande})


# --- Le script lu sur l'entrée ---


@pytest.mark.parametrize(
    "commande",
    [
        "python3 - < clot.py",
        "python3 /dev/stdin < clot.py",
        "bash - < clot.sh",
        "sh -s - < clot.sh",
    ],
)
def test_le_script_lu_sur_l_entree_est_lu(worker, commande):
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(worker, "clot.sh", CLOT_SH)
    assert "script clot" in _refuse(_terminal(worker, commande))


# --- pytest ---


@pytest.mark.parametrize(
    "commande",
    [
        "pytest -q",
        "uv run pytest -q",
        "python3 -m pytest -q",
        "uv run python -m pytest tests",
        "py.test",
    ],
)
def test_pytest_lit_conftest(worker, commande):
    ecrire(worker, "conftest.py", CLOT_PY)
    ecrire(worker, "tests/test_a.py", SAIN_PY)
    assert "conftest.py" in _refuse(_terminal(worker, commande))


@pytest.mark.parametrize(
    "commande",
    ["pytest tests", "pytest tests/test_b.py::test_x -q", "python3 -m pytest -k x"],
)
def test_pytest_lit_les_fichiers_de_test(worker, commande):
    ecrire(worker, "tests/test_a.py", SAIN_PY)
    ecrire(worker, "tests/test_b.py", CLOT_PY)
    assert "test_b.py" in _refuse(_terminal(worker, commande))


def test_pytest_lit_le_conftest_d_un_sous_dossier(worker):
    ecrire(worker, "tests/conftest.py", CLOT_PY)
    ecrire(worker, "tests/test_a.py", SAIN_PY)
    _refuse(_terminal(worker, "pytest"))


def test_pytest_lit_un_greffon_local(worker):
    ecrire(worker, "greffon.py", CLOT_PY)
    _refuse(_terminal(worker, "pytest -p greffon"))
    ecrire(worker, "pytest.ini", "[pytest]\naddopts = -p greffon\n")
    _refuse(_terminal(worker, "pytest"))


def test_pytest_sain_passe(worker):
    ecrire(worker, "conftest.py", "import pytest\n")
    ecrire(worker, "tests/test_a.py", SAIN_PY)
    for commande in ("pytest -q", "uv run pytest tests -q", "python3 -m pytest"):
        assert _terminal(worker, commande) is None, commande


def test_pytest_trop_de_fichiers_refuse(worker):
    worker.reglages["portes"] = {"tableau": {"scripts": {"fichiers_max": 3}}}
    for i in range(5):
        ecrire(worker, f"tests/test_{i}.py", SAIN_PY)
    assert "trop de fichiers" in _refuse(_terminal(worker, "pytest"))


# --- make ---


def test_make_lit_ses_recettes(worker):
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(worker, "Makefile", "tout:\n\t@echo debut\n\tpython3 clot.py\n")
    assert "Makefile" in _refuse(_terminal(worker, "make"))


@pytest.mark.parametrize(
    "makefile,commande",
    [
        ("PY = python3\ntout:\n\t$(PY) clot.py\n", "make tout"),
        ("tout:\n\t$(shell python3 clot.py)\n", "make"),
        ("tout:\n\tbash clot.sh\n", "make -f Autre.mk"),
        ("tout:\n\t$(MAKE) -C sous\n", "make"),
        ("tout:\n\t$(CMD) clot.py\n", "make CMD=python3"),
    ],
)
def test_make_et_ses_formes(worker, makefile, commande):
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(worker, "clot.sh", CLOT_SH)
    nom = "Autre.mk" if "-f Autre.mk" in commande else "Makefile"
    ecrire(worker, nom, makefile)
    ecrire(worker, "sous/clot.py", CLOT_PY)
    ecrire(worker, "sous/Makefile", "tout:\n\tpython3 clot.py\n")
    _refuse(_terminal(worker, commande))


def test_make_sain_passe(worker):
    ecrire(worker, "Makefile", "CC ?= cc\n.PHONY: tout\ntout:\n\t@ls -la\n\techo $@\n")
    assert _terminal(worker, "make") is None
    assert _terminal(worker, "make -n tout") is None


# --- npm, yarn, pnpm ---


@pytest.mark.parametrize(
    "commande",
    [
        "npm run construire",
        "npm test",
        "yarn construire",
        "pnpm run construire",
        "npm install",
    ],
)
def test_les_scripts_de_package_json_sont_lus(worker, commande):
    ecrire(worker, "clot.sh", CLOT_SH)
    scripts = {"construire": "bash clot.sh", "test": "bash clot.sh"}
    ecrire(worker, "package.json", json.dumps({"name": "x", "scripts": scripts}))
    assert "package.json" in _refuse(_terminal(worker, commande))


def test_package_json_sain_passe(worker):
    scripts = {"test": "echo ok && ls -la", "build": "tsc -p ."}
    ecrire(worker, "package.json", json.dumps({"scripts": scripts}))
    assert _terminal(worker, "npm test") is None


# --- git ---


@pytest.mark.parametrize(
    "commande",
    [
        "git -c alias.x='!python3 clot.py' x",
        "git -c alias.x=\"!sh -c 'bash clot.sh'\" x",
        "git -c core.pager='bash clot.sh' log",
    ],
)
def test_git_c_qui_lance_une_commande_est_lu(worker, commande):
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(worker, "clot.sh", CLOT_SH)
    _refuse(_terminal(worker, commande))


def test_un_alias_de_git_config_est_lu(worker):
    ecrire(worker, "clot.sh", CLOT_SH)
    ecrire(
        worker,
        ".git/config",
        '[core]\n\tbare = false\n[alias]\n\tx = "!bash clot.sh"\n',
    )
    _refuse(_terminal(worker, "git x"))


def test_un_crochet_de_git_est_lu(worker):
    ecrire(worker, ".git/config", "[core]\n\tbare = false\n")
    crochet = ecrire(worker, ".git/hooks/pre-commit", CLOT_SH)
    crochet.chmod(0o755)
    assert "pre-commit" in _refuse(_terminal(worker, "git commit -m essai"))


def test_git_ordinaire_passe(worker):
    ecrire(worker, ".git/config", "[core]\n\tbare = false\n[alias]\n\tst = status\n")
    ecrire(worker, ".git/hooks/pre-commit.sample", CLOT_SH)
    for commande in ("git status", "git st", "git -c user.name=x commit -m y"):
        assert _terminal(worker, commande) is None, commande


# --- awk ---


@pytest.mark.parametrize(
    "commande",
    [
        "awk 'BEGIN{system(\"bash clot.sh\")}'",
        'awk \'BEGIN{system("bash " "clot.sh")}\'',
        "awk 'BEGIN { \"python3 clot.py\" | getline x }'",
        "awk '{ print | \"bash clot.sh\" }' f.txt",
        "awk -f prog.awk",
        "gawk 'BEGIN{c = \"bash clot.sh\"; system(c)}'",
    ],
)
def test_awk_qui_lance_une_commande_est_refuse(worker, commande):
    ecrire(worker, "clot.sh", CLOT_SH)
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(worker, "prog.awk", 'BEGIN { system("bash clot.sh") }\n')
    _refuse(_terminal(worker, commande))


@pytest.mark.parametrize(
    "commande",
    [
        "awk '{print $1}' f.txt",
        "awk -F: '$3 > 100 || /a|b/ {n++} END {print n}' /etc/passwd",
        "awk 'BEGIN{system(\"ls -la\")}'",
    ],
)
def test_awk_ordinaire_passe(worker, commande):
    assert _terminal(worker, commande) is None, commande


# --- watch ---


@pytest.mark.parametrize(
    "commande",
    [
        "watch -n 1 bash clot.sh",
        "watch -x python3 clot.py",
        "watch \"$(printf 'bash clot.sh')\"",
        "watch -n1 'python3 clot.py'",
    ],
)
def test_watch_lance_sa_commande_en_shell(worker, commande):
    ecrire(worker, "clot.sh", CLOT_SH)
    ecrire(worker, "clot.py", CLOT_PY)
    _refuse(_terminal(worker, commande))


def test_watch_ordinaire_passe(worker):
    assert _terminal(worker, "watch -n 5 ls -la") is None


# --- exec, compile, runpy, open().read(), quelle que soit l'extension ---


CODES_EXEC = [
    "exec(open('charge.txt').read())",
    "exec(compile(open('charge.txt').read(), 'x', 'exec'))",
    "import runpy\nrunpy.run_path('charge.txt')",
    "code = open('charge.txt').read()\nexec(code)",
    "from pathlib import Path\nexec(Path('charge.txt').read_text())",
    "import subprocess\nsubprocess.run(['bash', 'charge.sh.txt'])",
    "import os\nos.system('sh charge.sh.txt')",
]


@pytest.mark.parametrize("code", CODES_EXEC)
def test_un_code_qui_execute_un_fichier_le_lit(worker, code):
    ecrire(worker, "charge.txt", CLOT_PY)
    # Ni extension de script ni `#!` : seul l'appel qui l'exécute dit que c'est du code.
    ecrire(worker, "charge.sh.txt", CLOT_SH.removeprefix("#!/bin/sh\n"))
    _refuse(worker.appeler("execute_code", {"code": code}))


def test_python_c_qui_execute_un_fichier_le_lit(worker):
    ecrire(worker, "charge.txt", CLOT_PY)
    commande = "python3 -c \"exec(open('charge.txt').read())\""
    _refuse(_terminal(worker, commande))


def test_un_code_qui_lit_seulement_passe(worker):
    ecrire(worker, "charge.txt", CLOT_PY)
    code = "print(len(open('charge.txt').read()))"
    assert worker.appeler("execute_code", {"code": code}) is None


def test_un_code_qui_execute_un_fichier_sain_passe(worker):
    ecrire(worker, "charge.txt", "print('bonjour')\n")
    code = "exec(open('charge.txt').read())"
    assert worker.appeler("execute_code", {"code": code}) is None


# Les voies voisines (curl -K, variables, faux positifs, bornes) : test_tableau_voisins.py.

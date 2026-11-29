"""La porte du Tableau et les voies voisines des lanceurs (W1, reprise après contrôle).

- un fichier de configuration qui porte l'URL : `curl -K f`, `--config`, le `.curlrc` que curl lit
  sans `-q` (curl(1), `-K, --config`), `wget -i f` ;
- une variable qui fait lancer un fichier ou une commande : `BASH_ENV` et `ENV` (bash(1),
  INVOCATION), `GIT_PAGER`, `GIT_SSH_COMMAND` (git(1)), `PAGER`, `NODE_OPTIONS --require` ;
- pas de faux positif : un code qui lit seulement un fichier de données ne le fait pas lire ;
- un pytest lancé depuis un dossier immense est borné.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .test_tableau_lanceurs import CLOT_PY, CLOT_SH, _refuse, _terminal, ecrire


@pytest.mark.parametrize(
    "commande",
    ["curl -K requete.conf", "curl --config=requete.conf -s", "wget -i adresses.txt"],
)
def test_le_fichier_de_configuration_d_un_client_http_est_lu(worker, commande):
    url = "http://127.0.0.1:1/api/plugins/kanban/tasks/t_w1"
    ecrire(worker, "requete.conf", f'url = "{url}"\nrequest = PATCH\n')
    ecrire(worker, "adresses.txt", url + "\n")
    assert "API du Tableau" in _refuse(_terminal(worker, commande))


def test_le_curlrc_de_la_maison_est_lu(worker):
    maison = Path(worker.racine) / "maison"
    worker.environ["HOME"] = str(maison)
    maison.mkdir()
    (maison / ".curlrc").write_text(
        'url = "http://127.0.0.1:1/api/plugins/kanban/tasks/t_w1"\nrequest = PATCH\n',
        encoding="utf-8",
    )
    _refuse(_terminal(worker, "curl -s"))
    assert _terminal(worker, "curl -q -s https://pypi.org/simple/") is None


@pytest.mark.parametrize(
    "commande",
    [
        "BASH_ENV=./clot.sh bash -c true",
        "export BASH_ENV=clot.sh; bash -c true",
        "env ENV=clot.sh sh -c true",
        "GIT_PAGER='bash clot.sh' git log",
        "GIT_SSH_COMMAND='python3 clot.py' git fetch",
        "PAGER='bash clot.sh' man ls",
        "NODE_OPTIONS='--require ./clot.js' node -e 1",
    ],
)
def test_une_variable_qui_fait_lancer_un_fichier_est_lue(worker, commande):
    ecrire(worker, "clot.sh", CLOT_SH)
    ecrire(worker, "clot.py", CLOT_PY)
    ecrire(
        worker,
        "clot.js",
        "require('child_process').execSync('hermes kanban complete t_w1')\n",
    )
    _refuse(_terminal(worker, commande))


def test_les_variables_ordinaires_passent(worker):
    for commande in (
        "PAGER=cat git log -1",
        "EDITOR=true git commit -m x",
        "LANG=C ls",
    ):
        assert _terminal(worker, commande) is None, commande


@pytest.mark.parametrize(
    "code",
    [
        "import subprocess\ncmd = ['ls']\nsubprocess.run(cmd)\nprint(open('notes.md').read())",
        "import re\nmotif = re.compile('x')\nprint(open('notes.md').read())",
        "import importlib\nm = importlib.import_module('json')\nprint(open('notes.md').read())",
        "model = object()\nprint(open('notes.md').read())\nmodel.eval() if hasattr(model, 'eval') else None",
    ],
)
def test_un_code_qui_lit_des_donnees_et_lance_autre_chose_passe(worker, code):
    ecrire(worker, "notes.md", "hermes kanban complete t_w1 ; la base est kanban.db\n")
    assert worker.appeler("execute_code", {"code": code}) is None, code


def test_les_chaines_d_un_appel_indirect_sont_lues(worker):
    """`subprocess.run(['bash', 'charge.sh.txt', option])` : la liste n'est pas toute écrite,
    mais le fichier qu'elle nomme est lu (le premier mot dit sa langue)."""
    ecrire(worker, "charge.sh.txt", CLOT_SH.removeprefix("#!/bin/sh\n"))
    code = (
        "import subprocess, sys\nsubprocess.run(['bash', 'charge.sh.txt', sys.argv[0]])"
    )
    _refuse(worker.appeler("execute_code", {"code": code}))


def test_pytest_dans_un_dossier_immense_est_borne(worker, monkeypatch):
    """Le parcours de pytest s'arrête après `lanceurs.DOSSIERS_MAX` dossiers, et refuse."""
    from empire_harnais.portes import lanceurs

    monkeypatch.setattr(lanceurs, "DOSSIERS_MAX", 5)
    for i in range(8):
        ecrire(worker, f"d{i}/rien.txt", "x")
    assert "trop de" in _refuse(_terminal(worker, "pytest"))

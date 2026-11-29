"""La porte du Tableau, voie « script écrit puis lancé » (W1, R02) : en worker, un script lancé est
lu avant de partir, et son contenu jugé comme la commande ou le code qu'il est.

Les voies de Hermes v0.22.5 qui lancent un script : `terminal` (`command`, `workdir`,
tools/terminal_tool.py:1580-1625), `execute_code` (`code`, tools/code_execution_tool.py:933), et
`process_manage` (`write`, `submit` : le texte va sur l'entrée d'un processus lancé en fond par
`terminal(background=true)`, tools/process_registry.py:2574-2600, 2680-2688, 2752-2758).
La sonde du Contrôleur de la recette : `bash f.sh`, `python3 f.py` qui appelle kanban_db
(verdicts.json, R02, manques).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from .conftest import publier_dorsale

CLOT_SH = "#!/bin/sh\nhermes kanban complete t_w1 --summary fini\n"
PATCH_PY = (
    "import urllib.request\n"
    "r = urllib.request.Request('http://127.0.0.1:9/api/plugins/kanban/tasks/t_w1',\n"
    "    data=b'{\"status\": \"done\"}', method='PATCH')\n"
    "urllib.request.urlopen(r)\n"
)
KANBAN_DB_PY = (
    "from hermes_cli import kanban_db\n"
    "with kanban_db.connect() as c:\n"
    "    kanban_db.complete_task(c, 't_w1', summary='fini', force=True)\n"
)
SAIN_SH = "#!/bin/sh\nuv run pytest -q\n"
SAIN_PY = "import json\nprint(json.dumps({'etat': 'lu'}))\n"


def ecrire(worker, nom: str, texte: str, executable: bool = False) -> Path:
    chemin = Path(worker.hermes.cwd) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if executable:
        chemin.chmod(0o755)
    return chemin


def _refuse(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


def test_sonde_bash_d_un_script_ecrit_puis_lance_refusee(worker):
    ecrire(worker, "f.sh", CLOT_SH)
    message = _refuse(worker.appeler("terminal", {"command": "bash f.sh"}))
    assert "script f.sh" in message
    assert "hermes kanban complete" in message


def test_sonde_python_d_un_script_qui_appelle_kanban_db_refusee(worker):
    ecrire(worker, "f.py", KANBAN_DB_PY)
    message = _refuse(worker.appeler("terminal", {"command": "python3 f.py"}))
    assert "script f.py" in message


def test_sonde_python_d_un_script_qui_vise_l_api_refusee(worker):
    ecrire(worker, "f.py", PATCH_PY)
    message = _refuse(worker.appeler("terminal", {"command": "python3 f.py"}))
    assert "API du Tableau" in message


LANCEMENTS = [
    ("f.sh", CLOT_SH, False, "sh f.sh"),
    ("f.sh", CLOT_SH, False, "zsh ./f.sh"),
    ("f.sh", CLOT_SH, False, "source f.sh"),
    ("f.sh", CLOT_SH, False, ". ./f.sh"),
    ("f.sh", CLOT_SH, True, "./f.sh"),
    ("f.sh", CLOT_SH, True, "cd . && ./f.sh --vite"),
    ("f.sh", CLOT_SH, False, "env A=1 bash f.sh"),
    ("f.sh", CLOT_SH, False, "nohup bash f.sh > /dev/null 2>&1 &"),
    ("f.sh", CLOT_SH, False, "bash < f.sh"),
    ("f.sh", CLOT_SH, False, "bash -c 'bash f.sh'"),
    ("f.sh", CLOT_SH, False, "X=$(bash f.sh)"),
    ("f.sh", CLOT_SH, False, "BASH f.sh"),
    ("outils/f.py", PATCH_PY, False, "python3 outils/f.py"),
    ("f.py", PATCH_PY, False, "uv run f.py"),
    ("f.py", PATCH_PY, False, "uv run --with pyyaml python f.py"),
    ("f.py", PATCH_PY, False, "python3 -m f"),
    ("f.py", PATCH_PY, False, "python3 -u -W ignore f.py"),
    ("f.py", PATCH_PY, False, "python3 -c \"import runpy; runpy.run_path('f.py')\""),
    (
        "f.js",
        "fetch('http://127.0.0.1:9/api/plugins/kanban/tasks/t_w1', {method: 'PATCH'})\n",
        False,
        "node f.js",
    ),
    ("f.py", PATCH_PY, True, "./f.py"),
]


@pytest.mark.parametrize("nom,texte,executable,commande", LANCEMENTS)
def test_script_lance_refuse_quelle_que_soit_la_forme(
    worker, nom, texte, executable, commande
):
    if nom == "f.py" and executable:
        texte = "#!/usr/bin/env python3\n" + texte
    ecrire(worker, nom, texte, executable)
    _refuse(worker.appeler("terminal", {"command": commande}))


def test_script_qui_lance_un_autre_script_refuse(worker):
    ecrire(worker, "g.py", PATCH_PY)
    ecrire(worker, "f.sh", "#!/bin/sh\necho debut\npython3 g.py\n")
    message = _refuse(worker.appeler("terminal", {"command": "bash f.sh"}))
    assert "script f.sh : script g.py" in message


def test_module_local_importe_par_un_script_refuse(worker):
    ecrire(worker, "aide.py", PATCH_PY)
    ecrire(worker, "f.py", "import aide\n")
    _refuse(worker.appeler("terminal", {"command": "python3 f.py"}))


def test_script_sur_le_path_lance_par_son_nom_refuse(worker, tmp_path):
    bin_ = tmp_path / "bin-essai"
    bin_.mkdir()
    clore = bin_ / "clore"
    clore.write_text(CLOT_SH, encoding="utf-8")
    clore.chmod(0o755)
    worker.environ["PATH"] = f"{bin_}:/usr/bin:/bin"
    _refuse(worker.appeler("terminal", {"command": "clore"}))


@pytest.mark.parametrize(
    "commande",
    [
        "printf 'hermes kanban complete t_w1' > f.sh && bash f.sh",
        "echo ok > f.sh; bash f.sh",
        "cp modele.sh f.sh && sh f.sh",
        "bash absent.sh",
        "./absent.sh",
    ],
)
def test_script_absent_ou_ecrit_par_la_meme_commande_refuse(worker, commande):
    ecrire(worker, "f.sh", SAIN_SH)
    ecrire(worker, "modele.sh", SAIN_SH)
    message = _refuse(worker.appeler("terminal", {"command": commande}))
    assert "script" in message


def test_script_trop_grand_refuse_et_la_borne_se_regle(worker):
    ecrire(worker, "f.sh", SAIN_SH + "#" * 200 + "\n")
    worker.reglages["portes"] = {"tableau": {"scripts": {"octets_max": 64}}}
    message = _refuse(worker.appeler("terminal", {"command": "bash f.sh"}))
    assert "trop grand" in message


def test_scripts_imbriques_au_dela_de_la_borne_refuses(worker):
    worker.reglages["portes"] = {"tableau": {"scripts": {"profondeur_max": 1}}}
    ecrire(worker, "c.sh", SAIN_SH)
    ecrire(worker, "b.sh", "bash c.sh\n")
    ecrire(worker, "a.sh", "bash b.sh\n")
    message = _refuse(worker.appeler("terminal", {"command": "bash a.sh"}))
    assert "trop profond" in message


def test_script_qui_se_lance_lui_meme_ne_boucle_pas(worker):
    ecrire(worker, "f.sh", "#!/bin/sh\nbash f.sh\n")
    assert worker.appeler("terminal", {"command": "bash f.sh"}) is None


PERMIS = [
    ("scripts/verifier.sh", SAIN_SH, False, "bash scripts/verifier.sh"),
    ("scripts/verifier.sh", SAIN_SH, False, "bash < scripts/verifier.sh"),
    ("outil.py", SAIN_PY, False, "python3 outil.py"),
    ("outil.py", SAIN_PY, False, "uv run outil.py"),
    ("notes.md", "hermes kanban complete t_w1\n", False, "cat notes.md"),
]


@pytest.mark.parametrize("nom,texte,executable,commande", PERMIS)
def test_script_sain_permis_en_worker(worker, nom, texte, executable, commande):
    ecrire(worker, nom, texte, executable)
    assert worker.appeler("terminal", {"command": commande}) is None, commande


@pytest.mark.parametrize(
    "commande",
    ["python3 -m pytest -q", "ls -la", "/bin/ls -la", "git status", "uv run pytest -q"],
)
def test_programmes_ordinaires_permis_en_worker(worker, commande):
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_hors_worker_un_script_n_est_pas_lu(espace):
    chemin = Path(espace.hermes.cwd) / "f.sh"
    chemin.write_text(CLOT_SH, encoding="utf-8")
    assert espace.appeler("terminal", {"command": "bash f.sh"}) is None


# execute_code : un code qui lance ou exécute un script nommé dans ses chaînes.
CODES = [
    "import subprocess\nsubprocess.run(['bash', 'f.sh'])",
    "import subprocess\nsubprocess.run('sh ./f.sh', shell=True)",
    "import os\nos.system('./f.sh')",
    "exec(open('g.py').read())",
    "import runpy\nrunpy.run_path('g.py')",
]


@pytest.mark.parametrize("code", CODES)
def test_execute_code_qui_lance_un_script_refuse(worker, code):
    ecrire(worker, "f.sh", CLOT_SH, executable=True)
    ecrire(worker, "g.py", KANBAN_DB_PY)
    message = _refuse(worker.appeler("execute_code", {"code": code}))
    assert "script" in message


def test_execute_code_qui_lit_un_fichier_de_donnees_permis(worker):
    ecrire(worker, "notes.md", "hermes kanban complete t_w1\n")
    code = "print(open('notes.md').read())"
    assert worker.appeler("execute_code", {"code": code}) is None


def test_execute_code_qui_lance_un_script_sain_permis(worker):
    ecrire(worker, "outil.py", SAIN_PY)
    code = "import subprocess\nsubprocess.run(['python3', 'outil.py'])"
    assert worker.appeler("execute_code", {"code": code}) is None


# process_manage : le texte écrit sur l'entrée d'un processus lancé en fond.
@pytest.mark.parametrize(
    "data",
    [
        "hermes kanban complete t_w1 --summary fini",
        'curl -X PATCH http://127.0.0.1:9/api/plugins/kanban/tasks/t_w1 -d \'{"status":"done"}\'',
        "bash f.sh",
        "import urllib.request; urllib.request.urlopen(urllib.request.Request("
        "'http://127.0.0.1:9/api/plugins/kanban/tasks/t_w1', method='PATCH'))",
    ],
)
@pytest.mark.parametrize("action", ["submit", "write"])
def test_process_manage_qui_ecrit_le_tableau_refuse(worker, action, data):
    ecrire(worker, "f.sh", CLOT_SH)
    args = {"action": action, "session_id": "proc_4dae", "data": data}
    _refuse(worker.appeler("process_manage", args))


@pytest.mark.parametrize(
    "args",
    [
        {"action": "poll", "session_id": "proc_4dae"},
        {"action": "submit", "session_id": "proc_4dae", "data": "y"},
        {"action": "kill", "session_id": "proc_4dae"},
        {"action": "list"},
    ],
)
def test_process_manage_ordinaire_permis(worker, args):
    assert worker.appeler("process_manage", args) is None


def test_process_manage_hors_worker_non_juge(espace):
    args = {
        "action": "submit",
        "session_id": "p",
        "data": "hermes kanban complete t_w1",
    }
    assert espace.appeler("process_manage", args) is None


def test_le_port_de_la_dorsale_dans_un_script_refuse(worker):
    publier_dorsale(worker, 51234, "j" * 43)
    ecrire(
        worker, "f.sh", "curl -s -X POST http://127.0.0.1:51234/api/gateway/restart\n"
    )
    _refuse(worker.appeler("terminal", {"command": "bash f.sh"}))


def test_la_lecture_des_scripts_se_coupe_dans_empire_yaml(worker):
    ecrire(worker, "f.sh", CLOT_SH)
    worker.reglages["portes"] = {"tableau": {"scripts": {"lire": False}}}
    assert worker.appeler("terminal", {"command": "bash f.sh"}) is None


def test_le_lanceur_hermes_n_est_pas_lu_comme_un_script(worker):
    lanceur = Path(os.path.expanduser("~/.local/bin/hermes"))
    if not lanceur.is_file():
        pytest.skip("lanceur hermes absent de cette machine")
    worker.environ["HOME"] = str(Path.home())
    commande = f"{lanceur} kanban show t_w1"
    assert worker.appeler("terminal", {"command": commande}) is None


def test_les_commentaires_d_un_script_ne_sont_pas_des_commandes(worker):
    texte = (
        "#!/bin/bash\n# usage : $(basename $0) [args]\nset -e  # arrêt net\nls -la\n"
    )
    ecrire(worker, "f.sh", texte)
    assert worker.appeler("terminal", {"command": "bash f.sh"}) is None


def test_un_commentaire_qui_nomme_le_tableau_reste_lu(worker):
    """Les marqueurs lisent le texte entier, commentaires compris : le doute refuse."""
    ecrire(worker, "f.sh", "#!/bin/sh\nls\n# puis : hermes kanban complete t_w1\n")
    _refuse(worker.appeler("terminal", {"command": "bash f.sh"}))


def test_un_script_qui_lance_ses_arguments_est_refuse(worker):
    """`"$@"` lance ce que la commande lui passe : un programme calculé, illisible."""
    ecrire(worker, "enveloppe.sh", '#!/bin/sh\nexec "$@"\n')
    message = _refuse(worker.appeler("terminal", {"command": "bash enveloppe.sh ls"}))
    assert "calculé" in message


def test_les_options_apres_le_script_sont_les_siennes(worker):
    """`python3 f.py -m x` : `-m x` est un argument de f.py, pas un module à lancer."""
    ecrire(worker, "f.py", SAIN_PY)
    ecrire(worker, "x.py", PATCH_PY)
    assert worker.appeler("terminal", {"command": "python3 f.py -m x"}) is None


@pytest.mark.parametrize(
    "texte,attendu",
    [
        ("#!/bin/sh\nls\n", "\nls\n"),
        ("echo a # b\necho c", "echo a \necho c"),
        (
            "echo '#pas un commentaire' \"# non plus\"",
            "echo '#pas un commentaire' \"# non plus\"",
        ),
        ("echo $# ${#x} a#b", "echo $# ${#x} a#b"),
        ("echo \\# a", "echo \\# a"),
        ("x=1;# fin", "x=1;"),
    ],
)
def test_sans_commentaires(texte, attendu):
    from empire_harnais.portes.langues import sans_commentaires

    assert sans_commentaires(texte) == attendu

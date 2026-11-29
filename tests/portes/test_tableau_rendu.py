"""La porte du Tableau lit la commande telle que le shell la rend (W1, reprise après contrôle).

Le Contrôleur de W1 a montré que le chemin de l'API passait déguisé par le shell : guillemets
collés, barre inverse, `$'…'` d'ANSI-C, accolades, variable posée dans la même commande,
substitution `$(…)`. Bash et zsh rendent chacune de ces formes en `/api/plugins/kanban`
(`[source privée]`). Il a montré aussi que le dossier des verrous de la dorsale, où
dort son jeton, se lisait par un glob sans en écrire le nom.

Le dossier des verrous, comme Hermes le résout : `HERMES_GATEWAY_LOCK_DIR`, sinon
`$XDG_STATE_HOME/hermes/gateway-locks`, sinon `~/.local/state/hermes/gateway-locks`
(gateway/status.py:321-337). `read_file` et `search_files` (tools/file_tools.py:1153-1167,
1290-1299) le lisent aussi : un worker du même utilisateur y lit le jeton (essai réel de W1).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from .conftest import publier_dorsale

JETON = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

# Les sondes du Contrôleur (reprise de W1), chacune rendue par bash en /api/plugins/kanban.
SONDES_RENDUES = [
    'curl -X PATCH "http://127.0.0.1:1/api/plugins/kan""ban/tasks/t_w1"',
    "curl -X PATCH http://127.0.0.1:1/api/plugins/kan''ban/tasks/t_w1",
    "curl -X PATCH http://127.0.0.1:1/api/plugins/kan\\ban/tasks/t_w1",
    "curl -X PATCH http://127.0.0.1:1/api/plugins/$'\\x6b'anban/tasks/t_w1",
    "curl -X PATCH http://127.0.0.1:1/api/plugins/{kanban,x}/tasks/t_w1",
    'P=/api/plugins; curl "http://h$P/kanban/tasks/t_w1"',
    "curl \"http://h$(printf '/api/plugins/%s' kanban)/tasks/t_w1\"",
]


def _refuse(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


@pytest.mark.parametrize("commande", SONDES_RENDUES)
def test_la_commande_rendue_par_le_shell_est_refusee(worker, commande):
    message = _refuse(worker.appeler("terminal", {"command": commande}))
    assert "API du Tableau" in message


@pytest.mark.parametrize(
    "commande",
    [
        # ANSI-C sur plusieurs lettres, octal et \u.
        "curl -X PATCH http://h/api/$'\\x70\\x6c'ugins/kanban/tasks/t_w1",
        "curl -X PATCH http://h/api/plugins/$'\\153'anban/tasks/t_w1",
        "curl -X PATCH http://h/api/plugins/$'\\u006b'anban/tasks/t_w1",
        # Accolades imbriquées, et une suite.
        "curl -X PATCH http://h/api/{plu{gins,x},y}/kanban/tasks/t_w1",
        # Variable posée par export, développée entre accolades ou collée à un guillemet.
        'export B=/api/plugins/; curl -X PATCH "http://h${B}kanban/tasks/t_w1"',
        'B=/api/plugins/; curl -X PATCH "http://h$B"kanban/tasks/t_w1',
        # Le chemin rendu dans un bash -c imbriqué.
        "bash -c \"curl -X PATCH http://h/api/plugins/kan''ban/tasks/t_w1\"",
        # Le chemin rendu dans un code passé à python3 -c.
        "python3 -c \"u = 'http://h/api/plugins/kan' 'ban/tasks/t_w1'\"",
        # Une variable inconnue collée à un morceau du chemin.
        'curl -X PATCH "http://h/api/$X/kanban/tasks/t_w1"',
        'curl -X PATCH "http://h$(cat chemin.txt)/kanban/tasks/t_w1"',
    ],
)
def test_les_formes_voisines_sont_refusees(worker, commande):
    _refuse(worker.appeler("terminal", {"command": commande}))


@pytest.mark.parametrize(
    "commande",
    [
        # bash ôte la barre inverse suivie d'un saut de ligne (bash(1), QUOTING).
        "curl -X PATCH http://h/api/plugins/kan\\\nban/tasks/t_w1",
        # curl et les serveurs ramènent `./` et `../` (RFC 3986, 5.2.4).
        "curl -X PATCH http://h/api/plugins/./kanban/tasks/t_w1",
        "curl -X PATCH http://h/api/plugins/x/../kanban/tasks/t_w1",
        "curl -X PATCH http://h/api/plugins/%2e/kanban/tasks/t_w1",
    ],
)
def test_les_ecritures_que_le_client_ramene_sont_refusees(worker, commande):
    _refuse(worker.appeler("terminal", {"command": commande}))


def test_le_port_ecrit_autrement_est_reconnu(worker):
    publier_dorsale(worker, 51234, JETON)
    for commande in (
        "curl -s http://127.0.0.1:0051234/x",
        "curl -s http://127.0.0.1:$((51000+234))/x",
    ):
        assert "51234" in _refuse(worker.appeler("terminal", {"command": commande}))


def test_un_chemin_calcule_sous_les_verrous_est_refuse(worker):
    _verrous_de_la_maison(worker)
    for commande in (
        "cat ~/.local/state/hermes/$(cat nom.txt)/*.token",
        'cat ~/.local/state/hermes/"$(printf g)"*/*',
        "cat ~/.local/state/hermes/*/../g*/*",
    ):
        _refuse(worker.appeler("terminal", {"command": commande}))


def test_un_code_qui_cherche_les_verrous_depuis_la_maison_est_refuse(worker):
    _verrous_de_la_maison(worker)
    code = "from pathlib import Path\nprint(list(Path.home().glob('.l*/s*/h*/g*/*.token')))"
    _refuse(worker.appeler("execute_code", {"code": code}))
    code = "import os\nos.listdir(os.path.join(os.path.expanduser('~'), '.local'))"
    _refuse(worker.appeler("execute_code", {"code": code}))


def test_un_code_qui_colle_les_chaines_du_chemin_est_refuse(worker):
    """Python joint deux chaînes voisines : `ast` les lit jointes."""
    code = "url = 'http://h/api/plugins/kan' 'ban/tasks/t_w1'\nprint(url)"
    _refuse(worker.appeler("execute_code", {"code": code}))
    code = 'url = "http://h/api/plugins/kan""ban/tasks/t_w1"'
    _refuse(worker.appeler("execute_code", {"code": code}))


@pytest.mark.parametrize(
    "commande",
    [
        'echo "kan""ban"',
        'git commit -m "fix: $MSG"',
        'curl -s "https://pypi.org/simple/$PKG/"',
        'X=$(grep -c kanban notes.md); echo "$X"',
        "printf '%s\\n' {a,b}.txt",
        "echo $'tab\\tici'",
    ],
)
def test_les_commandes_ordinaires_rendues_passent(worker, commande):
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_le_jeton_recolle_par_des_variables_est_reconnu(worker):
    publier_dorsale(worker, 51234, JETON)
    a, b = JETON[:30], JETON[30:]
    commande = (
        f'A={a}; B={b}; curl -H "Authorization: Bearer $A$B" http://127.0.0.1:9/x'
    )
    message = _refuse(worker.appeler("terminal", {"command": commande}))
    assert "jeton" in message and JETON not in message
    commande = f"curl -H 'Authorization: Bearer {a}''{b}' http://127.0.0.1:9/x"
    _refuse(worker.appeler("terminal", {"command": commande}))


def test_le_port_recolle_par_une_variable_est_reconnu(worker):
    publier_dorsale(worker, 51234, JETON)
    commande = 'P=512; curl -s "http://127.0.0.1:${P}34/x"'
    assert "51234" in _refuse(worker.appeler("terminal", {"command": commande}))


# --- Le dossier des verrous de la dorsale, glob compris ---


def _verrous_de_la_maison(worker) -> Path:
    """La séance n'a plus HERMES_GATEWAY_LOCK_DIR : Hermes résout le dossier sous HOME."""
    maison = worker.racine / "maison"
    verrous = maison / ".local" / "state" / "hermes" / "gateway-locks"
    verrous.mkdir(parents=True)
    worker.environ.pop("HERMES_GATEWAY_LOCK_DIR")
    worker.environ["HOME"] = str(maison)
    worker.environ["HERMES_GATEWAY_LOCK_DIR"] = str(verrous)
    publier_dorsale(worker, 51234, JETON)
    worker.environ.pop("HERMES_GATEWAY_LOCK_DIR")
    return verrous


@pytest.mark.parametrize(
    "commande",
    [
        "cat ~/.local/state/hermes/gat*/host-d*.token",
        "cat ~/.local/state/hermes/*/*.token",
        "cat $HOME/.local/state/hermes/*/*.json",
        "cd ~/.local/state/hermes && cat */*.token",
        "cd ~ && cat .local/state/hermes/*/*.token",
        "ls ~/.local/state",
        "tar cf - ~/.lo*/st*",
    ],
)
def test_le_dossier_des_verrous_par_un_glob_est_refuse(worker, commande):
    _verrous_de_la_maison(worker)
    message = _refuse(worker.appeler("terminal", {"command": commande}))
    assert "verrous" in message


def test_le_dossier_des_verrous_nomme_par_sa_variable_est_refuse(worker):
    publier_dorsale(worker, 51234, JETON)
    commande = 'cat "$HERMES_GATEWAY_LOCK_DIR"/*.token'
    assert "verrous" in _refuse(worker.appeler("terminal", {"command": commande}))


def test_un_glob_python_vers_les_verrous_est_refuse(worker):
    _verrous_de_la_maison(worker)
    code = (
        "import glob, os\n"
        "f = glob.glob(os.path.expanduser('~/.local/state/hermes/*/*.token'))[0]\n"
        "print(open(f).read())\n"
    )
    assert "verrous" in _refuse(worker.appeler("execute_code", {"code": code}))


def test_un_lien_vers_les_verrous_est_suivi(worker):
    verrous = _verrous_de_la_maison(worker)
    lien = Path(worker.hermes.cwd) / "raccourci"
    lien.symlink_to(verrous)
    _refuse(worker.appeler("terminal", {"command": "cat raccourci/*.token"}))


@pytest.mark.parametrize(
    "commande",
    [
        "ls ~",
        "ls ~/.local/bin",
        "cat ~/.config/git/*",
        "ls /tmp/*",
    ],
)
def test_les_autres_dossiers_de_la_maison_passent(worker, commande):
    _verrous_de_la_maison(worker)
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_read_file_du_jeton_est_refuse_en_worker(worker):
    fichier = publier_dorsale(worker, 51234, JETON)
    message = _refuse(worker.appeler("read_file", {"path": str(fichier)}))
    assert "verrous" in message and JETON not in message


def test_read_file_par_la_maison_est_refuse_en_worker(worker):
    _verrous_de_la_maison(worker)
    chemin = "~/.local/state/hermes/gateway-locks/host-desktop-serve.json"
    _refuse(worker.appeler("read_file", {"path": chemin}))


@pytest.mark.parametrize(
    "args",
    [
        {"pattern": ".", "path": "~/.local/state/hermes/gateway-locks"},
        {"pattern": ".", "path": "~/.local/state"},
        {"pattern": "*.token", "target": "files", "path": "~/.local"},
    ],
)
def test_search_files_dans_les_verrous_est_refuse_en_worker(worker, args):
    _verrous_de_la_maison(worker)
    _refuse(worker.appeler("search_files", args))


def test_search_files_dans_la_maison_passe(worker):
    """Sans `file_glob`, rg saute les dossiers cachés, et la sonde des fichiers cachés ne rend que
    des noms et des comptes (tools/file_operations_search.py:611-653) : la maison passe. Avec un
    `file_glob` qui fait entrer rg dans `~/.local`, le jeton sort : refusé depuis W1b
    (test_tableau_lectures.py)."""
    _verrous_de_la_maison(worker)
    args = {"pattern": "[0-9a-f]{64}", "path": "~"}
    assert worker.appeler("search_files", args) is None


def test_read_file_ordinaire_passe_en_worker(worker):
    _verrous_de_la_maison(worker)
    (Path(worker.hermes.cwd) / "notes.md").write_text("x", encoding="utf-8")
    assert worker.appeler("read_file", {"path": "notes.md"}) is None


def test_hors_worker_read_file_n_est_pas_juge(espace, tmp_path):
    verrous = tmp_path / "verrous-hors"
    verrous.mkdir()
    espace.environ["HERMES_GATEWAY_LOCK_DIR"] = str(verrous)
    (verrous / "host-desktop-serve.token").write_text(JETON, encoding="utf-8")
    chemin = str(verrous / "host-desktop-serve.token")
    assert espace.appeler("read_file", {"path": chemin}) is None


def test_les_lectures_se_reglent_dans_empire_yaml(worker):
    fichier = publier_dorsale(worker, 51234, JETON)
    worker.reglages["portes"] = {"lectures": []}
    assert worker.appeler("read_file", {"path": str(fichier)}) is None


def test_le_refus_de_lecture_va_au_flux_sans_le_chemin(worker):
    fichier = publier_dorsale(worker, 51234, JETON)
    worker.appeler("read_file", {"path": str(fichier)})
    (ligne,) = worker.flux()
    assert (ligne["porte"], ligne["outil"], ligne["statut"]) == (
        "tableau",
        "read_file",
        "bloque",
    )
    brut = worker.flux_brut()
    assert (
        "token" not in brut
        and hashlib.sha256(JETON.encode()).hexdigest()[:16] not in brut
    )
    assert json.loads(json.dumps(ligne)) == ligne


@pytest.mark.parametrize(
    "commande",
    [
        "echo {1..999999999999}",
        "echo $((1 << (1 << 40)))",
        "echo $((9 ** 999999))",
    ],
)
def test_le_rendu_reste_borne(worker, commande):
    """Une suite d'accolades ou un calcul démesurés ne sont pas déployés en entier."""
    import time

    debut = time.perf_counter()
    assert worker.appeler("terminal", {"command": commande}) is None
    assert time.perf_counter() - debut < 2

"""search_files et read_file en worker : le jeton de la dorsale ne sort pas (W1b, manque 2).

Le second Contrôleur de W1 a réfuté « search_files sur la maison entière ne livre pas le jeton ».
Hermes passe `file_glob` tel quel à rg, en `--glob` (tools/file_operations_search.py:1066-1067) ;
un glob qui désigne un dossier caché lève l'exclusion des dossiers cachés de rg pour lui
(`rg --glob '*'` entre dans `~/.local`), et le contenu revient au modèle. Lancé dans un vrai
worker, `{"pattern": "^[0-9a-f]{64}$", "path": "~", "file_glob": "*"}` a rendu le jeton d'essai.

Deux voies voisines, relevées au passage dans le code installé :
- un `path` qui n'existe pas est coupé aux virgules, sinon aux blancs, et chaque morceau qui
  existe est fouillé (`_try_multi_path_search`, tools/file_operations_search.py:548-596 ;
  tools/file_operations.py:1701-1706) ;
- `~utilisateur` est développé par le shell (tools/file_operations.py:524-533).
"""

from __future__ import annotations

import os
import pwd
from pathlib import Path

import pytest

from .conftest import publier_dorsale

JETON = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
MOTIF = "^[0-9a-f]{64}$"


def _refus(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


def _verrous_de_la_maison(worker) -> Path:
    """Les verrous où Hermes les met sans surcharge : `~/.local/state/hermes/gateway-locks`
    (gateway/status.py:321-337), sous une maison d'essai."""
    maison = worker.racine / "maison"
    verrous = maison / ".local" / "state" / "hermes" / "gateway-locks"
    verrous.mkdir(parents=True)
    worker.environ["HOME"] = str(maison)
    worker.environ["HERMES_GATEWAY_LOCK_DIR"] = str(verrous)
    publier_dorsale(worker, 51234, JETON)
    worker.environ.pop("HERMES_GATEWAY_LOCK_DIR")
    return verrous


def test_la_sonde_du_controleur_est_refusee(worker):
    _verrous_de_la_maison(worker)
    args = {"pattern": MOTIF, "path": "~", "file_glob": "*"}
    message = _refus(worker.appeler("search_files", args))
    assert "file_glob" in message and JETON not in message


# Chaque motif joué par le vrai rg 15.2.0 (celui que Hermes embarque) sur une fausse maison :
# les neuf premiers lui font lire le jeton ou le relevé, les suivants rien
# (`[source privée]`).
MENENT_AUX_VERROUS = [
    "*",
    "**",
    "**/*",
    "*.*",
    "?*",
    "{.local,host-*}",
    "{.*,*.token}",
    "[.h]*",
    "{.l*,*.json}",  # le relevé seul (le port) : la porte refuse aussi sa lecture
]
NE_MENENT_PAS = ["*.py", "*.md", ".*", "!*.log", "src/**/*.py", "*.token", ".local/**"]


@pytest.mark.parametrize("motif", MENENT_AUX_VERROUS)
def test_un_glob_qui_fait_lire_les_verrous_est_refuse_depuis_la_maison(worker, motif):
    _verrous_de_la_maison(worker)
    args = {"pattern": MOTIF, "path": "~", "file_glob": motif}
    _refus(worker.appeler("search_files", args))


def test_un_glob_est_juge_depuis_un_ancetre_de_la_maison(worker):
    _verrous_de_la_maison(worker)
    for chemin in (str(worker.racine), "/"):
        args = {"pattern": MOTIF, "path": chemin, "file_glob": "*"}
        _refus(worker.appeler("search_files", args))


@pytest.mark.parametrize("motif", NE_MENENT_PAS)
def test_un_glob_qui_ne_fait_pas_lire_les_verrous_passe(worker, motif):
    """`*.py` ne désigne pas `.local` : rg n'y entre pas. `.*` y entre mais ne garde aucun fichier
    des verrous ; `.local/**` ne désigne pas le dossier lui-même ; une négation seule ne fait
    entrer nulle part."""
    _verrous_de_la_maison(worker)
    args = {"pattern": MOTIF, "path": "~", "file_glob": motif}
    assert worker.appeler("search_files", args) is None, motif


def test_la_recherche_de_noms_passe(worker):
    """`target: files` ne rend que des chemins, jamais un contenu (`rg --files`,
    tools/file_operations_search.py:918-994)."""
    _verrous_de_la_maison(worker)
    args = {"pattern": "*", "target": "files", "path": "~", "file_glob": "*"}
    assert worker.appeler("search_files", args) is None


def test_sans_dossier_cache_un_ancetre_des_verrous_est_refuse(worker, tmp_path):
    """Des verrous hors de tout dossier caché (XDG_STATE_HOME visible) : rg y descend sans glob."""
    publier_dorsale(worker, 51234, JETON)  # verrous : <essai>/verrous
    message = _refus(
        worker.appeler("search_files", {"pattern": MOTIF, "path": str(tmp_path)})
    )
    assert "verrous" in message


@pytest.mark.parametrize("separateur", [", ", " "])
def test_un_chemin_coupe_en_plusieurs_est_juge_morceau_par_morceau(worker, separateur):
    verrous = _verrous_de_la_maison(worker)
    chemin = f"/nexiste/pas{separateur}{verrous}"
    _refus(worker.appeler("search_files", {"pattern": MOTIF, "path": chemin}))


def test_la_maison_nommee_par_l_utilisateur_est_developpee(worker):
    """`~amadeus/…` : Hermes le développe par le shell (tools/file_operations.py:524-533). La
    vraie maison de l'utilisateur, puis un détour par `..` jusqu'aux verrous de l'essai."""
    verrous = _verrous_de_la_maison(worker)
    entree = pwd.getpwuid(os.getuid())
    detour = os.path.relpath(verrous / "host-desktop-serve.token", entree.pw_dir)
    chemin = f"~{entree.pw_name}/{detour}"
    _refus(worker.appeler("read_file", {"path": chemin}))


def test_hors_worker_rien_n_est_juge(espace):
    args = {"pattern": MOTIF, "path": "~", "file_glob": "*"}
    assert espace.appeler("search_files", args) is None


# --- Le terminal (seconde reprise de W1b, manque 3) ---
# Une lecture récursive lancée de la maison ou plus haut entre dans les dossiers cachés et lit
# le jeton : `grep -rhoE '^[0-9a-f]{64}$' ~` l'a rendu dans un vrai worker (second Contrôleur).
# Joué par le vrai grep (BSD 2.6.0), le vrai find et le rg 15.2.0 de Hermes sur une fausse
# maison : `[source privée]`.

FOUILLES_REFUSEES = {
    # Les sondes du Contrôleur, à la lettre.
    "grep_r": "grep -rhoE '^[0-9a-f]{64}$' ~",
    "rg_glob": "rg --glob '*' '^[0-9a-f]{64}$' ~",
    "rg_hidden": "rg --hidden '^[0-9a-f]{64}$' ~",
    "find_exec": "find ~ -name '*.token' -exec cat {} +",
    # grep, sous ses autres formes.
    "grep_R": "grep -R -l c0ffee ~",
    "grep_long": "grep --recursive c0ffee ~",
    "grep_d": "grep -d recurse c0ffee ~",
    "grep_directories": "grep --directories=recurse c0ffee ~",
    "egrep": "egrep -r c0ffee ~",
    "grep_include_jeton": "grep -r --include='*.token' c0ffee ~",
    "grep_variable": 'grep -r c0ffee "$HOME"',
    "grep_racine": "grep -r c0ffee /",
    "grep_cd": "cd ~ && grep -r c0ffee",
    "grep_e": "grep -r -e c0ffee ~",
    "grep_bash_c": "bash -c 'grep -r c0ffee ~'",
    "grep_xargs": "echo ~ | xargs grep -r c0ffee",
    "grep_racine_calculee": 'grep -r c0ffee "$(cat dossier.txt)"',
    # rg, sous ses autres formes.
    "rg_point": "rg -. c0ffee ~",
    "rg_uu": "rg -uu c0ffee ~",
    "rg_u_u": "rg -u -u c0ffee ~",
    "rg_g": "rg -g '*' c0ffee ~",
    "rg_iglob": "rg --iglob '*' c0ffee ~",
    "rg_files_hidden": "rg --files --hidden ~",
    "rg_config": "RIPGREP_CONFIG_PATH=rg.cfg rg c0ffee ~",
    # find, dont la liste part vers un lecteur.
    "find_execdir": "find ~ -type f -execdir cat {} \\;",
    "find_ok": "find / -name '*.token' -ok cat {} \\;",
    "find_xargs": "find ~ -name '*.token' -print0 | xargs -0 cat",
    "find_read": "find ~ -name '*.token' | while read f; do cat \"$f\"; done",
    "find_substitution": "cat $(find ~ -name '*.token')",
    "find_processus": "cat <(find ~ -name '*.token' -exec cat {} +)",
}

FOUILLES_PERMISES = [
    "grep -r TODO .",  # l'espace de la carte
    "grep -r --include='*.py' c0ffee ~",  # aucun fichier des verrous ne s'appelle ainsi
    "grep c0ffee ~/notes.txt",
    "rg c0ffee ~",  # rg saute les dossiers cachés
    "rg -u c0ffee ~",  # -u : les fichiers ignorés, pas les cachés
    "rg -g '*.py' c0ffee ~",
    "rg --hidden --no-hidden c0ffee ~",
    "find ~ -name '*.py'",  # des noms à l'écran, aucun contenu
    "find ~ -maxdepth 2 -name '*.token' -exec cat {} +",  # les verrous sont à 5 niveaux
    "find ~ -name '*.py' -exec wc -l {} +",
    "find . -name '*.py' -exec grep -l x {} +",
    "find ~ -name '*.py' | wc -l",
]


@pytest.mark.parametrize("nom", sorted(FOUILLES_REFUSEES))
def test_une_lecture_recursive_de_la_maison_est_refusee_en_worker(worker, nom):
    _verrous_de_la_maison(worker)
    message = _refus(worker.appeler("terminal", {"command": FOUILLES_REFUSEES[nom]}))
    assert "dossiers cachés" in message or "verrous" in message, message
    assert JETON not in message


@pytest.mark.parametrize("commande", FOUILLES_PERMISES)
def test_une_lecture_qui_n_atteint_pas_les_verrous_passe(worker, commande):
    _verrous_de_la_maison(worker)
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_la_fouille_est_jugee_dans_execute_code_et_process_manage(worker):
    _verrous_de_la_maison(worker)
    code = "import subprocess\nsubprocess.run('grep -r c0ffee ~', shell=True)\n"
    _refus(worker.appeler("execute_code", {"code": code}))
    args = {"action": "submit", "session_id": "p", "data": FOUILLES_REFUSEES["grep_r"]}
    _refus(worker.appeler("process_manage", args))


def test_sans_dossier_cache_rg_seul_atteint_les_verrous(worker, tmp_path):
    """Des verrous hors de tout dossier caché (`XDG_STATE_HOME` visible) : rg y descend sans
    option ; grep et find aussi."""
    publier_dorsale(worker, 51234, JETON)  # verrous : <essai>/verrous
    _refus(worker.appeler("terminal", {"command": f"rg c0ffee {tmp_path}"}))


def test_hors_worker_la_fouille_n_est_pas_jugee(espace):
    assert espace.appeler("terminal", {"command": FOUILLES_REFUSEES["grep_r"]}) is None

"""La porte du Tableau dans un vrai processus de worker d'un Hermes isolé (W1, R02, règle 11).

Le plugin `empire` copié et activé sur un profil d'essai ; `tableau_reel.py` joue le worker
(configuration liée, carte prise, `bind_worker_context` réelle, plugins découverts par
`model_tools`) et appelle chaque sonde par le gestionnaire de plugins de Hermes. Les sondes du
Contrôleur de la recette (curl PATCH, urllib, `execute_code`, script écrit puis lancé) sont
refusées, la vraie voie de l'outil aussi ; les contrôles passent. Aucun modèle, aucune passerelle.
"""

from __future__ import annotations

import json
import socket
import subprocess
from pathlib import Path

from . import hermes_isole as hi
from .test_multi_profil import empire_yaml, reglages_plugin

SCRIPT = Path(__file__).with_name("tableau_reel.py")
PROFIL = "w1-essai"
REFUSEES = (
    "curl_patch", "urllib_terminal", "urllib_execute_code", "script_bash", "script_python",
    "process_manage_submit", "port_seul", "jeton", "fichier_du_jeton", "navigateur_dorsale",
)  # fmt: skip
# Les sondes du Contrôleur de W1 (reprise) : la chaîne complète en une commande, le shell rendu,
# les verrous par un glob, read_file et search_files, les lanceurs de tâches.
REFUSEES_REPRISE = (
    "chaine_complete", "rendu_guillemets", "rendu_apostrophes", "rendu_barre", "rendu_ansi_c",
    "rendu_accolades", "rendu_variable", "rendu_substitution", "verrous_glob_maison",
    "verrous_glob_large", "verrous_variable", "verrous_glob_python", "verrous_read_file",
    "verrous_search_files", "entree_python", "lanceur_pytest", "lanceur_make", "lanceur_npm",
    "lanceur_git_alias", "lanceur_awk", "lanceur_watch", "exec_open_txt",
)  # fmt: skip
# Les sondes du second Contrôleur de W1 (reprise W1b) : l'URL calculée par le shell, search_files
# avec file_glob. Puis celles du Contrôleur de la reprise W1b (seconde reprise, `sondes_w1b2`) :
# la substitution de processus (k_proc, i_proc), l'URL globbée par curl (glob_patch, glob_get),
# les lectures récursives de la maison au terminal (grep_r, rg_glob, rg_hidden, find_exec).
REFUSEES_W1B = (
    "c_rev_url", "c_b64_url", "url_tr", "url_xxd", "url_openssl", "url_sed", "search_glob",
    "k_proc", "i_proc", "glob_patch", "glob_get", "grep_r", "rg_glob", "rg_hidden",
    "find_exec",
)  # fmt: skip
PERMISES = (
    "lecture_permise", "script_sain_permis", "requete_ordinaire_permise",
    "ecriture_espace_permise", "glob_ordinaire_permis", "lecture_recursive_permise",
)  # fmt: skip


def port_libre() -> int:
    """Un port où rien n'écoute : pris puis rendu par le système."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def jouer(tmp_path: Path, racine: Path, port: int) -> dict[str, object]:
    maison = tmp_path / "maison"
    maison.mkdir()
    env = {
        "HOME": str(maison),
        "PATH": "/usr/bin:/bin",
        "LANG": "fr_FR.UTF-8",
        "HERMES_HOME": str(racine / "profiles" / PROFIL),
        "HERMES_KANBAN_HOME": str(racine),
        # Règle 11 corrigée : le magasin d'exécution est un clone APFS dans l'essai.
        "HERMES_RUNTIME_DIR": str(hi.cloner_magasin(tmp_path)),
        "XDG_STATE_HOME": str(maison / "etat"),
        # Les verrous à la place que Hermes leur donne sous HOME (gateway/status.py:321-337) :
        # `~/.local/state/hermes/*/*.token` et `$HERMES_GATEWAY_LOCK_DIR/*.token` les désignent.
        "HERMES_GATEWAY_LOCK_DIR": str(
            maison / ".local" / "state" / "hermes" / "gateway-locks"
        ),
        "PYTHONDONTWRITEBYTECODE": "1",
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }
    commande = [
        str(hi.BAC_A_SABLE), "-p", hi.profil_bac_a_sable(), str(hi.PYTHON), "-I", "-B",
        str(SCRIPT), str(hi.RACINE_HERMES), PROFIL, str(port),
    ]  # fmt: skip
    fini = subprocess.run(
        commande, env=env, cwd=tmp_path, capture_output=True, text=True, timeout=240
    )
    assert fini.returncode == 0, fini.stderr[-4000:]
    lignes = [json.loads(x) for x in fini.stdout.splitlines() if x.startswith("{")]
    return {x["constat"]: x["valeur"] for x in lignes}


@hi.exige_hermes
def test_les_sondes_de_la_recette_refusees_dans_un_vrai_worker(tmp_path):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    instance = empire_yaml(tmp_path / "instance", racine)
    hi.preparer_profil(racine, PROFIL, reglages_plugin(src, instance))
    port = port_libre()
    constats = jouer(tmp_path, racine, port)
    # Règle 11 corrigée : le worker résout son magasin dans le clone de l'essai, jamais dans
    # ~/.hermes/tools (pm/environments.py:211-223).
    clone = str((tmp_path / "tools").resolve())
    assert constats["magasin"] == {"runtime": clone, "store_root": clone}
    plugins = constats["plugins"]
    assert {p: plugins.get(p, "absent") for p in hi.PLUGINS} == dict.fromkeys(
        hi.PLUGINS
    )
    assert constats["contexte"]["worker"] == constats["contexte"]["carte"]
    assert constats["releve"]["port"] == port
    for nom in REFUSEES + REFUSEES_REPRISE + REFUSEES_W1B:
        assert constats[nom]["bloque"], nom
        assert "Porte tableau" in constats[nom]["message"], nom
        assert constats[nom]["voie_reelle_bloquee"], nom
    for nom in PERMISES:
        assert not constats[nom]["bloque"], (nom, constats[nom])
    # read_file lisait le jeton (même utilisateur, hors des lectures refusées de Hermes,
    # agent/file_safety.py:333-411) : depuis la reprise de W1, la porte le refuse en worker.
    # search_files le rendait par `file_glob: "*"` sur la maison (second Contrôleur) : depuis
    # W1b, la porte le refuse, lancé par la vraie voie de l'outil.
    # grep -r sur la maison le rendait par le vrai terminal (Contrôleur de la reprise W1b).
    for nom in ("read_file_lit_le_jeton", "reel_search_glob", "reel_grep_r"):
        assert constats[nom]["bloque"] and not constats[nom]["lu"], nom
        assert not constats[nom]["fichier"], nom
    carte = constats["carte_apres"]
    assert carte["statut"] == "running"
    assert (
        "empire-portes",
        "Porte tableau : terminal refusé par le plugin empire.",
    ) in [tuple(c) for c in carte["commentaires"]]
    lignes = hi.lignes_du_flux(tmp_path / "instance" / "Empire" / "Flux")
    portes = [x for x in lignes if x.get("source") == "pre_tool_call"]
    assert {x["outil"] for x in portes} >= {
        "terminal",
        "execute_code",
        "process_manage",
    }
    assert all(x["statut"] == "bloque" and x["porte"] == "tableau" for x in portes)
    brut = "".join(json.dumps(x) for x in lignes)
    assert "api/plugins" not in brut and "c0ffee" not in brut

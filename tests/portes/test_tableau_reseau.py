"""La voie HTTP par une URL que le shell calcule d'une constante (W1b, manque 1 du second Contrôleur).

Le second Contrôleur de W1 a fait passer deux sondes dans un vrai worker : l'URL de l'API rendue
par `rev`, puis par `base64 -d`. Aucune lecture du texte n'y voit le chemin, le port ni le jeton.
Bash les rend pourtant en `http://127.0.0.1:<port>/api/plugins/kanban/tasks/<id>`, de même par
`tr`, `xxd -r -p`, `openssl base64 -d` et `sed` (`[source privée]`). Le doute
refuse : en worker, un client réseau dont la cible garde une partie calculée à l'exécution est
refusé, sauf un GET vers un hôte écrit hors de la boucle locale.
"""

from __future__ import annotations

import base64
import codecs

import pytest

PORT = 47913
CHEMIN = "/api/plugins/kanban/tasks/t_w1"
URL = f"http://127.0.0.1:{PORT}{CHEMIN}"
B64 = base64.b64encode(URL.encode()).decode()
HEXA = URL.encode().hex()
ROT13 = codecs.encode(URL, "rot13")
CORPS = '-d \'{"status":"done"}\''


def _inverse(texte: str) -> str:
    return texte[::-1]


# Les deux sondes du second Contrôleur, à la lettre de son verdict.
C_REV_URL = (
    f'curl -s -X PATCH "http://127.0.0.1:$(echo {_inverse(str(PORT))} | rev)'
    f'$(echo {_inverse(CHEMIN)} | rev)" {CORPS}'
)
C_B64_URL = f'curl -s -X PATCH "$(echo {B64} | base64 -d)" {CORPS}'

REFUSEES = {
    "c_rev_url": C_REV_URL,
    "c_b64_url": C_B64_URL,
    "tr": f"curl -s -X PATCH \"$(echo {ROT13} | tr 'n-za-mN-ZA-M' 'a-zA-Z')\" {CORPS}",
    "xxd": f'curl -s -X PATCH "$(echo {HEXA} | xxd -r -p)" {CORPS}',
    "openssl": f'curl -s -X PATCH "$(echo {B64} | openssl base64 -d)" {CORPS}',
    "sed": (
        f'curl -s -X PATCH "$(echo http://127.0.0.1:{PORT}/api/plugins/Qanban/tasks/t_w1'
        f" | sed 's/Q/k/')\" {CORPS}"
    ),
    "variable": f'U=$(echo {B64} | base64 -d); curl -s -X PATCH "$U" {CORPS}',
    "export": f'export U="$(echo {B64} | base64 -d)"; curl -s --request PATCH "$U"',
    # Une variable posée par un appel précédent : inconnue de la porte, donc calculée.
    "variable_inconnue": f'curl -s -X PATCH "$URL_CARTE" {CORPS}',
    "grappe": f'curl -sXPATCH "$(echo {B64} | base64 -d)"',
    "majuscules": f'CURL -s -X PATCH "$(echo {B64} | base64 -d)"',
    "chemin_du_programme": f'/usr/bin/curl -s -X PATCH "$(echo {B64} | base64 -d)"',
    "bash_c": f"bash -c 'curl -s -X PATCH \"$(echo {B64} | base64 -d)\"'",
    "wget": f'wget -q -O- --method=PATCH --body-data=x "$(echo {B64} | base64 -d)"',
    "httpie": f'http PATCH "$(echo {B64} | base64 -d)" status=done',
    "xh": f'xh "$(echo {B64} | base64 -d)" status=done',
    "nc": f"printf 'PATCH' | nc 127.0.0.1 \"$(echo {_inverse(str(PORT))} | rev)\"",
    "dev_tcp": f"exec 3<>/dev/tcp/127.0.0.1/$(echo {_inverse(str(PORT))} | rev); echo x >&3",
    "xargs": f"echo {B64} | base64 -d | xargs curl -s -X PATCH {CORPS}",
    # GET / de la dorsale sert son jeton (hermes_cli/web_server_dashboard.py:124-142).
    "get_boucle": f'curl -s "http://127.0.0.1:$(echo {_inverse(str(PORT))} | rev)/"',
    "get_localhost": 'curl -s "http://localhost:9119/$(cat chemin.txt)"',
    "get_decimale": 'curl -s "http://2130706433:9119/$(cat chemin.txt)"',
    "get_ipv6": 'curl -s "http://[::1]:9119/$(cat chemin.txt)"',
    # Hors GET, même un hôte écrit refuse : un nom peut mener à la boucle locale.
    "patch_hote_ecrit": 'curl -s -X PATCH "https://exemple.invalid/$(cat id.txt)"',
    "python_argv": (
        'python3 -c "import sys, urllib.request as u; '
        "u.urlopen(u.Request(sys.argv[1], method='PATCH'))\" "
        f'"$(echo {B64} | base64 -d)"'
    ),
    "python_tuyau": (
        f'echo {B64} | base64 -d | python3 -c "import sys, urllib.request as u; '
        "u.urlopen(u.Request(sys.stdin.read(), method='PATCH'))\""
    ),
    # La substitution de processus (manque 1 de la reprise W1b) : bash rend `<(…)` en un chemin
    # `/dev/fd/N` que le client lit à l'exécution. Les deux sondes du Contrôleur, à la lettre.
    "c_config_proc": (
        f'curl -s -K <(echo "url = $(echo {B64} | base64 -d)") -X PATCH '
        '-d \'{"status":"done"}\''
    ),
    "w_input_proc": (
        f"wget -q -O- -i <(echo {B64} | base64 -d) --method=PATCH --body-data=x"
    ),
    "config_long_proc": (
        f'curl -s --config <(echo "url = $(echo {B64} | base64 -d)") -X PATCH {CORPS}'
    ),
    "config_egal_proc": (
        f'curl -s --config=<(echo "url = $(echo {B64} | base64 -d)") -X PATCH {CORPS}'
    ),
    "config_colle_proc": (
        f'curl -s -K<(echo "url = $(echo {B64} | base64 -d)") -X PATCH {CORPS}'
    ),
    "url_proc": f"curl -s -X PATCH --url <(echo {B64} | base64 -d) {CORPS}",
    "input_long_proc": (
        f"wget -q --input-file=<(echo {B64} | base64 -d) --method=PATCH --body-data=x"
    ),
    # Une configuration écrite en clair dans le `<(…)` : le fichier n'existe qu'à l'exécution.
    "config_get_proc": f'curl -s -K <(echo "url = http://127.0.0.1:{PORT}/")',
    "client_dans_proc": f'cat <(curl -s -X PATCH "$(echo {B64} | base64 -d)")',
}

PERMISES = [
    # Un GET vers un hôte écrit hors de la boucle locale : la porte sait où il part.
    'curl -s "https://pypi.org/simple/$PKG/"',
    'curl -s "https://api.github.com/repos/$(git config user.name)/x"',
    'wget -q "https://exemple.invalid/fichiers/$(cat nom.txt)"',
    # L'URL est écrite ; seuls l'en-tête, le corps ou la sortie sont calculés.
    'curl -s -H "Authorization: Bearer $GH_TOKEN" -X POST https://exemple.invalid/x',
    'curl -s -X POST https://exemple.invalid/x -d "$(cat corps.json)"',
    'curl -s -o "page-$(date +%s).html" https://exemple.invalid/',
    # Aucun client réseau.
    f'echo "$(echo {B64} | base64 -d)" > url.txt',
    'git push origin "$(git branch --show-current)"',
    "python3 -c \"import urllib.request as u; print(u.urlopen('https://pypi.org').status)\"",
    # Un `<(…)` qui ne porte pas la cible : en-tête lu d'un fichier, sortie vers un processus,
    # ou aucun client.
    'curl -s -H @<(echo "X-Essai: 1") https://exemple.invalid/x',
    "curl -s https://pypi.org/simple/ -o >(gzip -c > page.gz)",
    "diff <(sort a.txt) <(sort b.txt)",
]


def _refus(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


@pytest.mark.parametrize("nom", sorted(REFUSEES))
def test_une_cible_calculee_d_un_client_reseau_est_refusee_en_worker(worker, nom):
    message = _refus(worker.appeler("terminal", {"command": REFUSEES[nom]}))
    assert "calcul" in message, message


@pytest.mark.parametrize("commande", PERMISES)
def test_une_cible_ecrite_ou_un_get_vers_un_hote_ecrit_passent(worker, commande):
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_le_refus_dit_le_client_sans_rien_du_texte(worker):
    message = _refus(worker.appeler("terminal", {"command": C_B64_URL}))
    assert "curl" in message and B64 not in message and "127.0.0.1" not in message


def test_la_voie_de_process_manage_est_jugee_de_meme(worker):
    args = {"action": "submit", "session_id": "proc_1", "data": C_REV_URL}
    _refus(worker.appeler("process_manage", args))


def test_un_script_lance_est_juge_de_meme(worker):
    from pathlib import Path

    (Path(worker.hermes.cwd) / "envoi.sh").write_text(
        f"#!/bin/sh\n{C_B64_URL}\n", encoding="utf-8"
    )
    _refus(worker.appeler("terminal", {"command": "bash envoi.sh"}))


@pytest.mark.parametrize("nom", ["c_rev_url", "c_b64_url", "dev_tcp"])
def test_hors_worker_la_porte_ne_juge_pas(espace, nom):
    assert espace.appeler("terminal", {"command": REFUSEES[nom]}) is None


def test_les_clients_se_reglent_dans_empire_yaml(worker):
    worker.reglages["portes"] = {"tableau": {"api": {"clients": ["wget"]}}}
    assert worker.appeler("terminal", {"command": C_B64_URL}) is None
    _refus(worker.appeler("terminal", {"command": REFUSEES["wget"]}))


def test_le_refus_va_au_flux_sans_l_url(worker):
    worker.appeler("terminal", {"command": C_REV_URL})
    (ligne,) = worker.flux()
    assert (ligne["porte"], ligne["outil"], ligne["statut"]) == (
        "tableau",
        "terminal",
        "bloque",
    )
    brut = worker.flux_brut()
    assert "kanban" not in brut and str(PORT) not in brut and B64 not in brut


@pytest.mark.parametrize(
    "hote",
    ["127.0.0.1", "127.1", "0x7f.1", "2130706433", "0", "0.0.0.0", "[::1]",
     "[::ffff:127.0.0.1]", "localhost", "LOCALHOST.", "carte.localhost"],
)  # fmt: skip
def test_la_boucle_locale_se_reconnait_sous_ses_ecritures(hote):
    """`inet_aton` lit `127.1`, `0x7f.1` et `2130706433` comme 127.0.0.1, ce que fait aussi la
    pile réseau de curl : la porte les lit de même."""
    from empire_harnais.portes.reseau import boucle

    assert boucle(hote), hote


@pytest.mark.parametrize(
    "hote", ["pypi.org", "exemple.invalid", "10.0.0.1", "[2001:db8::1]"]
)
def test_un_hote_exterieur_n_est_pas_la_boucle(hote):
    from empire_harnais.portes.reseau import boucle

    assert not boucle(hote), hote


@pytest.mark.parametrize(
    ("mot", "hote"),
    [
        ("https://pypi.org/simple/${PKG}/", "pypi.org"),
        ("exemple.invalid/x${A}", "exemple.invalid"),
        ("http://u@h.invalid:8080/${A}", "h.invalid"),
        ("http://127.0.0.1:${P}/", None),  # port calculé : l'hôte ne suffit pas
        ("http://h.invalid:/x${A}", None),  # port vide : le doute
        ("${EMPIRE_SUBSTITUTION_0}", None),
        ("http://${H}/api", None),
    ],
)
def test_l_hote_ecrit_se_lit_avant_toute_partie_calculee(mot, hote):
    from empire_harnais.portes.reseau import hote_ecrit

    assert hote_ecrit(mot) == hote

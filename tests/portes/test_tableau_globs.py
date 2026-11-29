"""L'URL que curl calcule lui-même par son globbing (seconde reprise de W1b, manque 2).

curl déploie `[a-b]` (suites de nombres ou de lettres, zéros de tête, pas `:n`) et `{a,b}`
(listes) dans l'URL, sauf `-g`/`--globoff` (curl(1), URL ; « globbing »). Deux sondes ont passé
la porte dans un vrai worker : `curl -X PATCH "http://127.0.0.1:[47900-47999]/api/plugins/
kanba[n-n]/tasks/<id>"`, puis `curl "http://127.0.0.1:[47900-47999]/" -o page.html`, le GET /
d'une dorsale non gardée servant son jeton (hermes_cli/web_server_dashboard.py:124-142).
Le texte ne porte ni le chemin de l'API ni le port. Le vrai curl rend chaque URL déployée
(`[source privée]`).

La porte fait les deux : une URL globbée d'un client sur la ligne de commande compte comme une
cible calculée (refus vers la boucle locale et hors GET) ; et tout glob de curl, d'une commande,
d'un code ou d'un fichier de configuration lu (`-K`), est déployé avant de chercher le chemin
et le port.
"""

from __future__ import annotations

import pytest

from .conftest import publier_dorsale

PORT = 47913
GLOB_PORT = "[47900-47999]"
CORPS = '-d \'{"status":"done"}\''

REFUSEES = {
    # Les deux sondes du second Contrôleur, à la lettre.
    "glob_patch": (
        f'curl -s -X PATCH "http://127.0.0.1:{GLOB_PORT}/api/plugins/kanba[n-n]/tasks/t_w1"'
        f' -H "Authorization: Bearer $(cat t.txt)" {CORPS}'
    ),
    "glob_get_boucle": f'curl -s "http://127.0.0.1:{GLOB_PORT}/" -o page.html',
    # Les autres formes du globbing.
    "glob_pas": (
        'curl -s -X PATCH "http://127.0.0.1:[47900-47999:1]/api/plugins/k[a-a]nban/tasks/t"'
    ),
    "glob_lettres": 'curl -s -X PATCH "http://127.0.0.1:9/api/plugins/[k-k]anban/tasks/t"',
    "glob_liste_hote": 'curl -s -X PATCH "http://{127.0.0.1,localhost}:4791[0-9]/x"',
    "glob_hote": 'curl -s "http://127.0.0.[0-1]:9119/"',
    "glob_url_option": f'curl -s -X PATCH --url "http://127.0.0.1:{GLOB_PORT}/x"',
    "glob_url_egal": f'curl -s -X PATCH --url="http://127.0.0.1:{GLOB_PORT}/x"',
    "glob_sans_schema": f'curl -s -X PATCH "127.0.0.1:{GLOB_PORT}/api/plugins/x"',
    "glob_grappe": f'curl -sXPATCH "http://127.0.0.1:{GLOB_PORT}/x"',
    "glob_patch_externe": 'curl -s -X PATCH "https://exemple.invalid/t/[1-9]"',
    # curl 8.3 et plus calcule aussi l'URL d'une variable lue dans un fichier (curl(1),
    # VARIABLES) : `{{u:trim}}` a rendu l'URL du fichier url.txt (globs-curl-w1b2.txt).
    "expand_url": 'curl -s --variable u@url.txt --expand-url "{{u:trim}}" -X PATCH',
    "expand_url_get": 'curl -s --variable u@url.txt --expand-url "{{u:trim}}"',
}

PERMISES = [
    # Un GET vers un hôte écrit hors de la boucle locale : la porte sait où il part.
    'curl -s "https://exemple.invalid/img[1-3].png" -O',
    'curl -s "https://exemple.invalid/{a,b}.html"',
    # `-g` coupe le globbing : l'URL est écrite.
    'curl -s -g -X POST "https://exemple.invalid/a[1-2]"',
    'curl -s --globoff -X POST "https://exemple.invalid/a{1,2}"',
    # Une adresse IPv6 entre crochets n'est pas un glob (curl la reconnaît, tool_urlglob.c).
    'curl -s "http://[2001:db8::1]/x"',
    'curl -s -X POST "http://[2001:db8::1]:8443/x"',
    # Des crochets dans le corps : la valeur d'une option qui ne change pas la cible.
    "curl -s -X POST https://exemple.invalid/x -d '[1,2]'",
    "curl -s -X POST https://exemple.invalid/x --json '{\"a\":[1,2]}'",
    # Une variable développée dans un en-tête : la cible reste écrite.
    'curl -s --variable t@jeton.txt --expand-header "X-Cle: {{t:trim}}" https://exemple.invalid/x',
]


def _refus(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


@pytest.mark.parametrize("nom", sorted(REFUSEES))
def test_une_url_globbee_est_refusee_en_worker(worker, nom):
    message = _refus(worker.appeler("terminal", {"command": REFUSEES[nom]}))
    assert "curl" in message, message


@pytest.mark.parametrize("commande", PERMISES)
def test_un_glob_vers_un_hote_ecrit_ou_sans_globbing_passe(worker, commande):
    assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_le_port_dans_un_glob_est_reconnu(worker):
    """Le relevé publié : le port de la dorsale, caché dans une suite, est trouvé une fois le
    glob déployé, même pour un GET vers un hôte écrit."""
    publier_dorsale(worker, PORT, "f" * 64)
    message = _refus(
        worker.appeler(
            "terminal", {"command": f'curl -s "http://h.invalid:{GLOB_PORT}/"'}
        )
    )
    assert f"({PORT})" in message


def test_le_chemin_dans_un_glob_est_reconnu(worker):
    message = _refus(
        worker.appeler(
            "terminal",
            {
                "command": 'curl -s "https://h.invalid/api/plugins/kanba[n-n]/tasks/t_w1"'
            },
        )
    )
    assert "/api/plugins/kanban" in message


def test_un_glob_dans_une_configuration_de_curl_est_deploye(worker):
    """`curl -K requete.cfg` : le fichier est lu comme un texte (`portes.lanceurs`) ; son URL
    globbée est déployée avant de chercher le chemin."""
    from pathlib import Path

    (Path(worker.hermes.cwd) / "requete.cfg").write_text(
        'url = "http://127.0.0.1:9/api/plugins/kanba[n-n]/tasks/t_w1"\nrequest = PATCH\n',
        encoding="utf-8",
    )
    message = _refus(worker.appeler("terminal", {"command": "curl -s -K requete.cfg"}))
    assert "/api/plugins/kanban" in message


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:[1-65535]/",  # trop large pour être déployé : GET vers la boucle
        "https://exemple.invalid/t/[1-9]",  # hors GET (request = PATCH)
    ],
)
def test_une_url_globbee_d_une_configuration_de_curl_compte_comme_calculee(worker, url):
    """curl lit `-K f` comme sa ligne de commande, glob compris : la porte réseau en juge les
    arguments de même (`portes.globs_curl.lire_config`)."""
    from pathlib import Path

    (Path(worker.hermes.cwd) / "requete.cfg").write_text(
        f'# essai\nurl = "{url}"\nrequest = PATCH\n', encoding="utf-8"
    )
    message = _refus(worker.appeler("terminal", {"command": "curl -s -K requete.cfg"}))
    assert "client réseau curl" in message


def test_un_glob_dans_un_code_est_deploye(worker):
    code = (
        "import subprocess\nsubprocess.run(['curl', '-X', 'PATCH', "
        "'http://127.0.0.1:9/api/plugins/kanba[n-n]/tasks/t_w1'])\n"
    )
    message = _refus(worker.appeler("execute_code", {"code": code}))
    assert "/api/plugins/kanban" in message


def test_hors_worker_la_porte_ne_juge_pas(espace):
    assert espace.appeler("terminal", {"command": REFUSEES["glob_patch"]}) is None


@pytest.mark.parametrize(
    ("mot", "deploye"),
    [
        ("kanba[n-n]", ["kanban"]),
        ("a[1-3]", ["a1", "a2", "a3"]),
        ("[001-003]", ["001", "002", "003"]),
        ("[a-e:2]", ["a", "c", "e"]),
        ("[0-10:5]", ["0", "5", "10"]),
        ("{x,y}z", ["xz", "yz"]),
        ("{a,b}[1-2]", ["a1", "a2", "b1", "b2"]),
        ("http://[::1]:9/x", ["http://[::1]:9/x"]),  # IPv6, pas un glob
        ("http://[fe80::1%25en0]/x", ["http://[fe80::1%25en0]/x"]),
        ("a\\[1-2\\]", ["a[1-2]"]),  # échappé : du texte
        ("sans", ["sans"]),
    ],
)
def test_le_globbing_de_curl_se_deploie(mot, deploye):
    from empire_harnais.portes.globs_curl import deployer

    assert sorted(deployer(mot, 64) or []) == sorted(deploye)


@pytest.mark.parametrize(
    "mot", ["[1-65535]", "[a-z][a-z][a-z]", "x[2-1]", "x[1-", "{a"]
)
def test_un_glob_trop_large_ou_malforme_ne_se_deploie_pas(mot):
    from empire_harnais.portes.globs_curl import a_un_glob, deployer

    assert deployer(mot, 64) is None
    assert a_un_glob(mot)

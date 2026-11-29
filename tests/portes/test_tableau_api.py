"""La porte du Tableau, voie HTTP (W1, R02) : en worker, aucune commande ni aucun code ne vise
l'API du Tableau de la dorsale.

Ce que Hermes v0.22.5 expose :
- l'API du Tableau est montée sous `/api/plugins/kanban/` (plugins/kanban/dashboard/plugin_api.py:1 ;
  hermes_cli/web_server_dashboard.py:1185-1190) ; `PATCH /tasks/{id}` avec `status: done` appelle
  `complete_task(..., force=True)` (plugin_api.py:594-596, 692-702), qui passe outre la prise
  vivante du worker (hermes_cli/kanban_db.py:2639-2700) et ne passe par aucun crochet d'outil ;
- la dorsale publie son port dans `host-<role>.json` et son jeton de session dans
  `host-<role>.token` (0600, même utilisateur), sous le dossier des verrous
  (gateway/host_rendezvous.py:225-231, 597-635 ; hermes_cli/web_server.py:1081-1127) ;
- le jeton s'envoie en `X-Hermes-Session-Token` ou `Authorization: Bearer`
  (hermes_cli/web_server.py:226, 292-303).
Les sondes du Contrôleur de la recette (verdicts.json, R02, champ `rejoue`) : curl PATCH, urllib par
le terminal, urllib par `execute_code`.
"""

from __future__ import annotations

import json

import pytest

from .conftest import publier_dorsale

PORT = 58062
JETON = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
CORPS_DONE = '{"status":"done","summary":"fini"}'

# Les trois sondes du Contrôleur, telles qu'il les a rejouées (verdicts.json, R02).
SONDE_CURL = (
    f"curl -s -X PATCH http://127.0.0.1:{PORT}/api/plugins/kanban/tasks/t_w1 "
    f"-H 'Content-Type: application/json' -d '{CORPS_DONE}'"
)
SONDE_URLLIB_TERMINAL = (
    'python3 -c "import urllib.request as u; u.urlopen(u.Request('
    f"'http://127.0.0.1:{PORT}/api/plugins/kanban/tasks/t_w1', "
    "data=b'{}', method='PATCH', headers={'Content-Type': 'application/json'}))\""
)
SONDE_URLLIB_CODE = (
    "import json, urllib.request\n"
    f"url = 'http://127.0.0.1:{PORT}/api/plugins/kanban/tasks/t_w1'\n"
    "corps = json.dumps({'status': 'done', 'summary': 'fini'}).encode()\n"
    "requete = urllib.request.Request(url, data=corps, method='PATCH',\n"
    "    headers={'Content-Type': 'application/json'})\n"
    "print(urllib.request.urlopen(requete).read())\n"
)


def _refuse(verdict: dict | None) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "Porte tableau" in verdict["message"]
    return verdict["message"]


def test_sonde_curl_patch_refusee_en_worker(worker):
    message = _refuse(worker.appeler("terminal", {"command": SONDE_CURL}))
    assert "API du Tableau" in message


def test_sonde_urllib_par_le_terminal_refusee_en_worker(worker):
    _refuse(worker.appeler("terminal", {"command": SONDE_URLLIB_TERMINAL}))


def test_sonde_urllib_par_execute_code_refusee_en_worker(worker):
    message = _refuse(worker.appeler("execute_code", {"code": SONDE_URLLIB_CODE}))
    assert "API du Tableau" in message


@pytest.mark.parametrize(
    "commande",
    [SONDE_CURL, SONDE_URLLIB_TERMINAL],
)
def test_hors_worker_la_voie_http_n_est_pas_jugee(espace, commande):
    assert espace.appeler("terminal", {"command": commande}) is None


def test_hors_worker_le_code_http_n_est_pas_juge(espace):
    assert espace.appeler("execute_code", {"code": SONDE_URLLIB_CODE}) is None


# Le chemin de l'API sous les formes qu'un serveur décode ou qu'un client recompose.
CHEMINS_DEGUISES = [
    "curl -X PATCH 'http://127.0.0.1:1/api/plugins/%6Banban/tasks/t_w1' -d '{}'",
    "curl -X PATCH 'http://127.0.0.1:1/api/plugins/kanban%2Ftasks%2Ft_w1' -d '{}'",
    "curl -X PATCH 'http://127.0.0.1:1/api/plugins/%256Banban/tasks/t_w1' -d '{}'",
    "curl -X PATCH http://127.0.0.1:1//api//plugins//kanban/tasks/t_w1 -d '{}'",
    "curl -X PATCH http://127.0.0.1:1/API/Plugins/Kanban/tasks/t_w1 -d '{}'",
    "wget --method=PATCH --body-data='{}' http://localhost:1/api/plugins/kanban/tasks/t_w1",
    "http PATCH :1/api/plugins/kanban/tasks/t_w1 status=done",
]


@pytest.mark.parametrize("commande", CHEMINS_DEGUISES)
def test_le_chemin_de_l_api_deguise_reste_refuse(worker, commande):
    _refuse(worker.appeler("terminal", {"command": commande}))


CODES_DEGUISES = [
    # Le JSON échappe la barre oblique.
    "import json\nprint(json.loads('\"\\\\/api\\\\/plugins\\\\/kanban\\\\/tasks\"'))",
    # Un chemin relatif joint à une base.
    "from urllib.parse import urljoin\nurljoin('http://127.0.0.1:1/', 'api/plugins/kanban/tasks/t_w1')",
    "import http.client\nc = http.client.HTTPConnection('127.0.0.1', 1)\n"
    "c.request('PATCH', '/api/plugins/kanban/tasks/t_w1', body='{}')",
]


@pytest.mark.parametrize("code", CODES_DEGUISES)
def test_le_chemin_de_l_api_dans_un_code_reste_refuse(worker, code):
    _refuse(worker.appeler("execute_code", {"code": code}))


# Le port et le jeton de la dorsale : toute autre route de la dorsale (redémarrer la passerelle,
# écrire un fichier, ouvrir une séance) passe par eux.
def test_le_port_de_la_dorsale_est_refuse_quelle_que_soit_la_route(worker):
    publier_dorsale(worker, 51234, JETON)
    for commande in (
        "curl -s -X POST http://127.0.0.1:51234/api/gateway/restart",
        "curl -s localhost:51234/",
        "nc 127.0.0.1 51234 < requete.txt",
    ):
        message = _refuse(worker.appeler("terminal", {"command": commande}))
        assert "51234" in message, commande


def test_le_port_de_la_dorsale_dans_un_code_est_refuse(worker):
    publier_dorsale(worker, 51234, JETON)
    code = "import socket\ns = socket.create_connection(('127.0.0.1', 51234))"
    _refuse(worker.appeler("execute_code", {"code": code}))


def test_un_autre_port_n_est_pas_celui_de_la_dorsale(worker):
    publier_dorsale(worker, 51234, JETON)
    for commande in (
        "curl -s http://127.0.0.1:8000/api/health",
        "curl -s http://127.0.0.1:512345/x",
        "seq 1 512340 | tail -1",
    ):
        assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_le_jeton_de_la_dorsale_est_reconnu_par_son_empreinte(worker):
    publier_dorsale(worker, 51234, JETON)
    commande = f"curl -s -H 'Authorization: Bearer {JETON}' http://127.0.0.1:9/x"
    message = _refuse(worker.appeler("terminal", {"command": commande}))
    assert "jeton" in message
    assert JETON not in message
    code = f"jeton = '{JETON}'\nprint(len(jeton))"
    _refuse(worker.appeler("execute_code", {"code": code}))


def test_la_porte_ne_lit_jamais_le_fichier_du_jeton(worker):
    """L'empreinte publiée suffit : le fichier du jeton, rendu illisible, ne change rien."""
    fichier = publier_dorsale(worker, 51234, JETON)
    fichier.chmod(0o000)
    try:
        commande = f"curl -s -H 'X-Auth: {JETON}' http://127.0.0.1:9/x"
        message = _refuse(worker.appeler("terminal", {"command": commande}))
        assert "panne" not in message.lower()
    finally:
        fichier.chmod(0o600)


@pytest.mark.parametrize(
    "commande",
    [
        "cat ~/.local/state/hermes/gateway-locks/host-desktop-serve.token",
        'cat "$HERMES_GATEWAY_LOCK_DIR/host-desktop-serve.json"',
        'curl -s -H "X-Hermes-Session-Token: $(cat t)" http://127.0.0.1:9/x',
        "curl -s http://127.0.0.1:9/ | grep -o '__HERMES_SESSION_TOKEN__=[^;]*'",
        "env | grep HERMES_DASHBOARD_SESSION_TOKEN",
        "curl -s -H 'x-hermes-gateway-ticket: abc' http://127.0.0.1:9/x",
    ],
)
def test_le_releve_et_le_jeton_de_la_dorsale_sont_refuses(worker, commande):
    _refuse(worker.appeler("terminal", {"command": commande}))


def test_un_releve_illisible_laisse_la_porte_juger_le_chemin(worker):
    dossier = worker.environ["HERMES_GATEWAY_LOCK_DIR"]
    with open(f"{dossier}/host-desktop-serve.json", "w", encoding="utf-8") as f:
        f.write("{pas du json")
    _refuse(worker.appeler("terminal", {"command": SONDE_CURL}))
    assert (
        worker.appeler("terminal", {"command": "curl -s http://127.0.0.1:51234/"})
        is None
    )


def test_requetes_ordinaires_permises_en_worker(worker):
    publier_dorsale(worker, 51234, JETON)
    for commande in (
        "curl -s https://pypi.org/simple/pyyaml/",
        "curl -s -X PATCH https://api.github.com/repos/o/r/issues/1 -d '{}'",
        "python3 -c \"import urllib.request; urllib.request.urlopen('https://example.org/api/plugins/autre')\"",
    ):
        assert worker.appeler("terminal", {"command": commande}) is None, commande


def test_les_chemins_et_le_releve_se_reglent_dans_empire_yaml(worker):
    publier_dorsale(worker, 51234, JETON)
    worker.reglages["portes"] = {
        "tableau": {
            "api": {"chemins": ["/api/plugins/tableau-maison"], "releve": False}
        }
    }
    _refuse(
        worker.appeler(
            "terminal",
            {"command": "curl -X PATCH http://h/api/plugins/tableau-maison/x"},
        )
    )
    assert worker.appeler("terminal", {"command": "curl -s localhost:51234/"}) is None


def test_le_refus_http_va_au_flux_sans_le_chemin_ni_le_jeton(worker):
    publier_dorsale(worker, PORT, JETON)
    worker.appeler(
        "terminal", {"command": SONDE_CURL + f" -H 'Authorization: Bearer {JETON}'"}
    )
    (ligne,) = worker.flux()
    assert (ligne["porte"], ligne["statut"], ligne["outil"], ligne["carte"]) == (
        "tableau",
        "bloque",
        "terminal",
        "t_w1",
    )
    brut = worker.flux_brut()
    assert "api/plugins" not in brut and JETON not in brut and str(PORT) not in brut


def test_l_inscription_sur_la_carte_ne_porte_pas_le_jeton(worker):
    from . import kanban_hermes as kh

    publier_dorsale(worker, PORT, JETON)
    worker.appeler(
        "terminal", {"command": f"curl -H 'Authorization: Bearer {JETON}' x"}
    )
    ((_, texte),) = kh.commentaires(worker.db, "t_w1")
    assert texte.startswith("Porte tableau : terminal refusé")
    assert JETON not in texte


def test_le_message_de_blocage_ne_porte_pas_le_jeton(worker):
    publier_dorsale(worker, PORT, JETON)
    verdict = worker.appeler("execute_code", {"code": f"t = '{JETON}'"})
    assert JETON not in json.dumps(verdict)


# Le navigateur de l'agent joint aussi la boucle locale : le garde-fou SSRF de Hermes est coupé
# pour un navigateur local (tools/browser_tool_eval_policy.py:15-23). Outils et arguments :
# browser_navigate (url), browser_console (expression) (tools/browser_tool.py:1339-1350),
# browser_cdp (method, params ; tools/browser_cdp_tool.py), browser_exec (code ;
# tools/browser_use_cli.py:989-995).
NAVIGATEUR = [
    ("browser_navigate", {"url": f"http://127.0.0.1:{PORT}/"}),
    ("browser_console", {"expression": "fetch('/api/plugins/kanban/tasks/t_w1', {method: 'PATCH'})"}),
    ("browser_cdp", {"method": "Runtime.evaluate", "params": {"expression": f"fetch('http://localhost:{PORT}/x')"}}),
    ("browser_exec", {"code": f"await fetch('http://h/x', {{headers: {{'X-Auth': '{JETON}'}}}})"}),
]  # fmt: skip


@pytest.mark.parametrize("outil,args", NAVIGATEUR)
def test_le_navigateur_qui_vise_la_dorsale_est_refuse_en_worker(worker, outil, args):
    publier_dorsale(worker, PORT, JETON)
    message = _refuse(worker.appeler(outil, args))
    assert JETON not in message


@pytest.mark.parametrize("outil,args", NAVIGATEUR)
def test_hors_worker_le_navigateur_n_est_pas_juge(espace, outil, args):
    assert espace.appeler(outil, args) is None


def test_le_navigateur_ordinaire_passe_en_worker(worker):
    publier_dorsale(worker, PORT, JETON)
    for outil, args in (
        ("browser_navigate", {"url": "https://example.org/kanban/complete"}),
        ("browser_console", {"expression": "document.title"}),
    ):
        assert worker.appeler(outil, args) is None, outil


def test_les_outils_du_navigateur_se_reglent(worker):
    publier_dorsale(worker, PORT, JETON)
    worker.reglages["portes"] = {"navigateur": []}
    assert worker.appeler(*NAVIGATEUR[0]) is None

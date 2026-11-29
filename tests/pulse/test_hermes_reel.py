"""Les faits Hermes dont Pulse dépend, vérifiés dans le code installé (lecture seule).

Sautés si `~/.hermes/hermes-agent` est absent. Après une mise à jour de Hermes, un échec
ici dit quel fait a bougé : une tâche interne nouvelle, une valeur par défaut, une ligne.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.pulse import src_desktop, src_passerelle

CODE = Path("~/.hermes/hermes-agent").expanduser()
pytestmark = pytest.mark.skipif(
    not (CODE / "gateway" / "run.py").is_file(), reason="Hermes non installé"
)
DEFAUTS = config.defauts_modules()[0]["pulse"]["pulse"]


def _ligne(chemin: str, numero: int) -> str:
    return (CODE / chemin).read_text(encoding="utf-8").splitlines()[numero - 1]


def test_version_installee():
    tampon = json.loads((CODE / "install-stamp.json").read_text(encoding="utf-8-sig"))
    assert tampon["baseVersion"] == "0.22.5"


@pytest.mark.parametrize(
    "chemin, numero, attendu",
    [
        ("cron/jobs.py", 89, 'CRON_DIR = HERMES_DIR / "cron"'),
        ("cron/jobs.py", 100, "TICKER_INTERVAL_SECONDS = 60"),
        ("gateway/run.py", 4570, "def _start_cron_ticker("),
        ("gateway/run.py", 4498, "def _start_gateway_housekeeping("),
        ("gateway/run_startup.py", 1584, "_PRE_RECONNECT_WATCHERS = ("),
        (
            "gateway/kanban_watchers.py",
            60,
            "async def _kanban_notifier_watcher(self, interval: float = 5.0)",
        ),
        (
            "gateway/kanban_watchers.py",
            257,
            "async def _kanban_dispatcher_watcher(self)",
        ),
        ("hermes_cli/heartbeat.py", 20, "POLL_SECONDS = 5.0"),
        ("hermes_cli/cron.py", 174, '_STATE_BADGES = {"paused": ("[paused]"'),
        (
            "hermes_cli/webhook.py",
            20,
            '_SUBSCRIPTIONS_FILENAME = "webhook_subscriptions.json"',
        ),
        (
            "gateway/platforms/webhook.py",
            221,
            'self._static_routes: dict[str, dict] = extra.get("routes", {})',
        ),
        ("agent/curator.py", 35, "DEFAULT_CONSOLIDATE = False"),
        # tâches supervisées hors des tuples de veilleurs
        (
            "gateway/run_startup.py",
            1507,
            'self._spawn_supervised(self._hosted_room_worker_watcher, "hosted_room_worker")',
        ),
        ("gateway/run_startup.py", 1574, "self._spawn_supervised("),
        (
            "gateway/run_startup.py",
            1576,
            "f\"process_watcher:{watcher.get('session_id')}\", restart=False,",
        ),
        ("gateway/run_startup.py", 1603, "self._spawn_reconnect_watcher()"),
        (
            "gateway/run_adapters.py",
            683,
            "self._reconnect_watcher_task = self._spawn_supervised(",
        ),
        (
            "gateway/run_adapters.py",
            684,
            'self._platform_reconnect_watcher, "platform_reconnect_watcher",',
        ),
        (
            "gateway/run_adapters.py",
            939,
            "self._schedule_resume_pending_sessions(platform=platform)",
        ),
        ("gateway/run_idle_exit.py", 224, '"unmanaged_idle_exit_watcher")'),
        (
            "gateway/run_notifications.py",
            1763,
            "async def _run_process_watcher(self, watcher: dict) -> None:",
        ),
        (
            "gateway/run_notifications.py",
            1775,
            'agent_notify = watcher.get("notify_on_complete", False)',
        ),
        # tâches de démarrage hors _spawn_supervised
        (
            "gateway/run_startup.py",
            600,
            "def _schedule_resume_pending_sessions(self, platform=None) -> int:",
        ),
        (
            "gateway/run_startup.py",
            646,
            "asyncio.create_task(self._run_startup_resume_event(adapter, event, entry.session_key))",
        ),
        (
            "gateway/run_startup.py",
            863,
            "def _start_loop_heartbeat_task(self) -> None:",
        ),
        ("gateway/shutdown_watchdog.py", 34, "DEFAULT_HEARTBEAT_INTERVAL_S = 30.0"),
        ("gateway/run.py", 4556, "queue_watch = DeliveryQueueWatch("),
        (
            "gateway/run_delivery_queue_watch.py",
            19,
            "DELIVERY_QUEUE_WATCH_SECONDS = 1.0",
        ),
        ("gateway/config.py", 623, "systemd_watchdog_seconds: int = 0"),
        # le ticker des routines, dans la passerelle et dans le Desktop
        ("gateway/run_bootstrap.py", 426, "cron_thread = SupervisedTickerThread("),
        (
            "cron/scheduler_provider.py",
            439,
            "self, stop_event, *, adapters=None, loop=None, interval=60,",
        ),
        ("hermes_cli/web_server_app.py", 126, "target=_start_desktop_cron_ticker,"),
        (
            "hermes_cli/web_server.py",
            81,
            "def _gateway_owns_cron(name: str, home) -> bool:",
        ),
        (
            "hermes_cli/web_server.py",
            115,
            "profile_gate = lambda name, home: not _gateway_owns_cron(name, home)",
        ),
    ],
)
def test_lignes_citees(chemin, numero, attendu):
    assert attendu in _ligne(chemin, numero)


def test_valeurs_par_defaut_du_tableau():
    texte = (CODE / "hermes_cli" / "config_defaults.py").read_text(encoding="utf-8")
    for cle, valeur in DEFAUTS["hermes_defauts"]["kanban"].items():
        litteral = (
            f'"{cle}": {valeur!r}'
            if not isinstance(valeur, bool)
            else f'"{cle}": {valeur}'
        )
        assert litteral in texte, litteral


def test_valeurs_par_defaut_du_curateur():
    texte = (CODE / "agent" / "curator.py").read_text(encoding="utf-8")
    assert "DEFAULT_INTERVAL_HOURS, DEFAULT_MIN_IDLE_HOURS = 24 * 7, 2" in texte
    assert DEFAUTS["hermes_defauts"]["curator"]["interval_hours"] == 24 * 7
    assert 'return bool(_load_config().get("enabled", True))' in texte


def _taches(code):
    passerelle = DEFAUTS["passerelle"]
    return src_passerelle.recenser_taches(
        code,
        passerelle["taches"],
        passerelle["supplementaires"],
        passerelle["demarrage"],
    )


def test_toutes_les_taches_du_code_installe_sont_qualifiees():
    taches = _taches(CODE)
    inconnues = [
        t["nom"]
        for t in taches
        if t["appel_modele"] == "inconnu" or t["etat"] == "introuvable"
    ]
    assert inconnues == []
    # 15 corvées, 9 veilleurs des tuples, 7 tâches supervisées nommées, 5 tâches de démarrage,
    # le ticker des routines, 2 tâches déclarées par motif
    assert len(taches) == 39


def test_taches_supervisees_et_de_demarrage_du_code_installe():
    lieux = {t["nom"]: t["preuve"] for t in _taches(CODE)}
    attendus = {
        "platform_reconnect_watcher": "gateway/run_adapters.py:683",
        "unmanaged_idle_exit_watcher": "gateway/run_idle_exit.py:224",
        "process_watcher": "gateway/run_startup.py:1574",
        "hosted_room_worker": "gateway/run_startup.py:1507",
        "runtime_downgrade_watcher": "gateway/run_startup.py:1607",
        "scale_to_zero_watcher": "gateway/run_startup.py:1615",
        "drain_control_watcher": "gateway/run_startup.py:1623",
        "schedule_resume_pending_sessions": "gateway/run_startup.py:646",
        "loop_heartbeat_task": "gateway/run_startup.py:873",
        "heartbeat_poller": "gateway/run_goals.py:210",
        "await_startup_boot_sends": "gateway/run_startup.py:305",
        "schedule_flood_redelivery": "gateway/run_startup.py:434",
        "delivery_queue_watch": "gateway/run.py:4556",
        "cron_ticker": "gateway/run_bootstrap.py:426",
    }
    for nom, lieu in attendus.items():
        assert lieux[nom].startswith(lieu), (nom, lieux[nom])
    assert "_run_startup_resume_event" in lieux["schedule_resume_pending_sessions"]


def test_l_extrait_enregistre_suit_le_code_installe():
    from .conftest import MACHINE

    champs = ("nom", "cadence", "preuve", "appel_modele", "etat")
    reel = [tuple(t[c] for c in champs) for t in _taches(CODE)]
    extrait = [tuple(t[c] for c in champs) for t in _taches(MACHINE / "hermes-agent")]
    assert reel == extrait


def test_le_ticker_du_desktop_est_dans_le_code_installe():
    desktop = src_desktop.recenser_desktop(CODE.parent, CODE)
    assert [d["id"] for d in desktop] == ["passerelle:desktop_cron_ticker"]
    assert desktop[0]["preuve"].startswith("hermes_cli/web_server_app.py:126")

"""Les déclencheurs des plugins activés, dont le sommeil de mnemosyne (X49, R49).

L'instance de test est bâtie aux formes du code installé de Hermes v0.22.5 et des plugins de
production, lues le 30/10 (fichier et ligne cités à chaque gabarit) :
- `plugins.enabled`, `plugins.disabled` et `memory.provider` dans le config.yaml de chaque foyer
  (hermes_cli/plugins_discovery.py:112-131, 257-322 ; plugins/memory/__init__.py:497-504) ;
- les plugins dans `<foyer>/plugins/<nom>/`, manifeste `plugin.yaml` (plugins_discovery.py:209-211) ;
- le sommeil de mnemosyne : `~/.hermes/plugins/mnemosyne/__init__.py:1383-1405` et `:2583-2609`.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from empire_harnais.pulse import ecarts, src_plugins
from empire_harnais.pulse.recenser import recenser

from .conftest import MACHINE, par_id, reglages_pour

# ~/.hermes/plugins/mnemosyne/__init__.py:1383-1406 et 2583-2610, réduits à leur forme.
MNEMOSYNE = """import threading


class MnemosyneMemoryProvider:
    def sync_turn(self, user_content, assistant_content):
        self._turn_count += 1
        if self._auto_sleep_enabled and self._turn_count % 10 == 0:
            self._maybe_auto_sleep()

    def _maybe_auto_sleep(self) -> None:
        sleep_fn = self._beam.sleep
        sleep_thread = threading.Thread(target=sleep_fn, daemon=True)
        sleep_thread.start()

    def on_session_end(self, messages) -> None:
        def _sleep_with_logging():
            beam.sleep()

        sleep_thread = threading.Thread(target=_sleep_with_logging, daemon=True)
        sleep_thread.start()


def register(ctx):
    ctx.register_memory_provider(MnemosyneMemoryProvider())
"""
# ~/.hermes/plugins/cron-bulletin/__init__.py:9-10.
SANS_RIEN = "def register(ctx) -> None:  # noqa: ARG001\n    return None\n"
# ~/.hermes/plugins/costguard/__init__.py:17-20.
CROCHET = (
    "def register(ctx):\n"
    "    def _pre_tool_call(tool_name, args=None, **kwargs):\n"
    "        return None\n"
    '    ctx.register_hook("pre_tool_call", _pre_tool_call)\n'
)
INCONNU = "import threading\n\ndef register(ctx):\n    threading.Thread(target=print).start()\n"


def _plugin(foyer: Path, dossier: str, nom: str, code: str, manifeste=True) -> None:
    d = foyer / "plugins" / dossier
    d.mkdir(parents=True)
    (d / "__init__.py").write_text(code, encoding="utf-8")
    if manifeste:
        (d / "plugin.yaml").write_text(f"name: {nom}\nversion: 0.1.0\n", "utf-8")


def _config(foyer: Path, cfg: dict) -> None:
    foyer.mkdir(parents=True, exist_ok=True)
    (foyer / "config.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")


def _foyer(tmp_path: Path) -> dict[str, Path]:
    racine = tmp_path / "hermes"
    _config(
        racine,
        {
            "memory": {"provider": "mnemosyne"},
            "plugins": {
                "enabled": ["cron-bulletin", "costguard", "costtrack", "inconnu"],
                "disabled": ["company"],
            },
        },
    )
    _plugin(racine, "mnemosyne", "hermes-mnemosyne", MNEMOSYNE)
    _plugin(racine, "cron-bulletin", "cron-bulletin", SANS_RIEN)
    _plugin(racine, "costguard", "costguard", CROCHET)
    _plugin(racine, "costtrack", "costtrack", SANS_RIEN, manifeste=False)
    _plugin(racine, "inconnu", "inconnu", INCONNU)
    _plugin(racine, "company", "company", CROCHET)  # désactivé : hors catalogue
    _plugin(racine, "pocket-watch", "pocket-watch", SANS_RIEN)  # non activé
    chasseur = racine / "profiles" / "chasseur"
    _config(chasseur, {"plugins": {"enabled": ["costguard"]}})
    _plugin(chasseur, "costguard", "costguard", CROCHET)
    return {"default": racine, "chasseur": chasseur}


def _ids(liste):
    return {d["id"]: d for d in liste}


def test_le_sommeil_de_mnemosyne_est_recense_avec_ses_deux_fils(tmp_path):
    d = _ids(src_plugins.recenser_plugins(_foyer(tmp_path)))
    auto = d["passerelle:plugin:default:mnemosyne:sommeil-auto"]
    fin = d["passerelle:plugin:default:mnemosyne:sommeil-fin-de-session"]
    assert auto["categorie"] == fin["categorie"] == "passerelle"
    assert auto["etat"] == fin["etat"] == "actif"
    assert auto["preuve"].endswith("plugins/mnemosyne/__init__.py:12")
    assert fin["preuve"].endswith("plugins/mnemosyne/__init__.py:19")
    assert auto["appel_modele"] == fin["appel_modele"] == "non_etabli"
    assert "summarize_memories" in auto["modele"]
    assert "memory.provider" in auto["lance"] or "memory.provider" in auto["activation"]


def test_le_sommeil_auto_coupe_par_la_config_est_desactive(tmp_path):
    profils = _foyer(tmp_path)
    _config(
        profils["default"],
        {"memory": {"provider": "mnemosyne", "mnemosyne": {"auto_sleep": False}}},
    )
    d = _ids(src_plugins.recenser_plugins(profils))
    assert d["passerelle:plugin:default:mnemosyne:sommeil-auto"]["etat"] == "desactive"
    assert (
        d["passerelle:plugin:default:mnemosyne:sommeil-fin-de-session"]["etat"]
        == "actif"
    )


def test_chaque_plugin_active_est_juge_et_lui_seul(tmp_path):
    d = _ids(src_plugins.recenser_plugins(_foyer(tmp_path)))
    rien = d["passerelle:plugin:default:cron-bulletin"]
    assert rien["appel_modele"] == "non" and rien["lance"].startswith(
        "aucun déclencheur"
    )
    assert rien["preuve"].endswith("plugins/cron-bulletin/__init__.py")
    crochet = d["passerelle:plugin:default:costguard:crochet-pre_tool_call"]
    assert crochet["appel_modele"] == "non"
    assert crochet["preuve"].endswith("plugins/costguard/__init__.py:4")
    assert "passerelle:plugin:chasseur:costguard:crochet-pre_tool_call" in d
    assert d["passerelle:plugin:default:costtrack"]["etat"] == "non_charge"
    assert not [i for i in d if ":company" in i or ":pocket-watch" in i]


def test_un_site_non_juge_sort_inconnu_et_compte_comme_ecart(tmp_path):
    liste = src_plugins.recenser_plugins(_foyer(tmp_path))
    inconnus = [x for x in liste if x["appel_modele"] == "inconnu"]
    assert [x["id"] for x in inconnus] == [
        "passerelle:plugin:default:inconnu:__init__.py:4"
    ]
    trouves = ecarts.ecarts_qualification({"declencheurs": liste})
    assert [e["cle"] for e in trouves] == [inconnus[0]["id"]]


def test_sans_plugins_enabled_rien_n_est_active(tmp_path):
    racine = tmp_path / "hermes"
    _config(racine, {"model": {"default": "x"}})
    _plugin(racine, "cron-bulletin", "cron-bulletin", SANS_RIEN)
    assert src_plugins.recenser_plugins({"default": racine}) == []


def test_un_plugin_active_et_coupe_n_est_pas_recense(tmp_path):
    # plugins.disabled gagne sur plugins.enabled (hermes_cli/plugins_discovery.py:113, :278).
    racine = tmp_path / "hermes"
    _config(
        racine,
        {"plugins": {"enabled": ["costguard", "company"], "disabled": ["company"]}},
    )
    _plugin(racine, "costguard", "costguard", CROCHET)
    _plugin(racine, "company", "company", CROCHET)
    d = _ids(src_plugins.recenser_plugins({"default": racine}))
    assert "passerelle:plugin:default:costguard:crochet-pre_tool_call" in d
    assert not [i for i in d if ":company" in i]


def test_le_plugin_se_trouve_aussi_par_le_nom_de_son_manifeste(tmp_path):
    racine = tmp_path / "hermes"
    _config(racine, {"plugins": {"enabled": ["hermes-mnemosyne"]}})
    _plugin(racine, "mnemosyne", "hermes-mnemosyne", MNEMOSYNE)
    d = _ids(src_plugins.recenser_plugins({"default": racine}))
    assert "passerelle:plugin:default:mnemosyne:sommeil-auto" in d


def test_le_catalogue_porte_les_plugins_sous_la_passerelle(tmp_path, crontab):
    machine = tmp_path / "machine"
    import shutil

    shutil.copytree(MACHINE, machine)
    _plugin(machine / "hermes", "mnemosyne", "hermes-mnemosyne", MNEMOSYNE)
    cfg = yaml.safe_load((machine / "hermes" / "config.yaml").read_text("utf-8"))
    cfg["memory"] = {"provider": "mnemosyne"}
    _config(machine / "hermes", cfg)
    catalogue = recenser(reglages_pour(machine), crontab_texte=crontab)
    d = par_id(catalogue)
    assert d["passerelle:plugin:default:mnemosyne:sommeil-auto"]["etat"] == "actif"
    sans = recenser(reglages_pour(machine, sources=["kanban"]), crontab_texte=crontab)
    assert not [x for x in sans["declencheurs"] if ":plugin:" in x["id"]]

"""Le branchement de l'intégration I2 : le plugin `empire` enregistre les crochets des portes (B1),
de l'irréversible (B5) et de l'observateur (B4), sans toucher leur logique (INTERFACES.md, § 8).
Depuis la correction de la vague 2, vingt-deux crochets de neuf sortes (les listes ci-dessous, au
compte réel du plugin) ; à l'intégration de la fin, neuf crochets de quatre sortes : les portes
enveloppées par la relance, l'irréversible, le crochet d'écriture de l'orchestrateur
(`pre_tool_call`), la fin de carte (`kanban_task_completed`), les deux rappels du diagnostic à
chaque écriture (`pre_tool_call`, `transform_tool_result`), la porte de lecture de R20
(`pre_tool_call`), puis la porte du go de la revue adverse (`pre_tool_call`, R36) et la veille du
budget de carte (`post_api_request`, R81) ; sept depuis J3 C12.

Dans le vrai Hermes v0.22.5 (interpréteur de la passerelle, HERMES_HOME temporaire, sous
`sandbox-exec` qui refuse toute écriture dans les dossiers de production) : le gestionnaire de
plugins liste chaque crochet, et ceux des portes, de l'irréversible et de l'observateur,
appelés par lui, font ce que leur paquet promet : un refus de porte, un refus d'irréversible,
une fiche de l'observateur. Harnais introuvable : les mêmes crochets, ceux de la panne.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from . import hermes_isole as hi

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
OBSERVATEUR = DEPOT / "tests" / "observateur"
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
REGISTRE = (
    "---\nregistre: problemes\nredacteur: default\nrelecture: hebdomadaire\n"
    "lecteurs: [tous]\n---\n\n# Le registre des problèmes\n"
)


def interprete_passerelle() -> Path | None:
    surcharge = os.environ.get("EMPIRE_HERMES_PYTHON")
    if surcharge:
        return Path(surcharge)
    environnements = sorted(
        (MAISON / ".hermes" / "installs").glob("*/environments/*/"),
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )
    for env in environnements:
        if (env / "venv" / "bin" / "python").is_file():
            return env / "venv" / "bin" / "python"
    return None


PYTHON = interprete_passerelle()
exige_hermes = pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)


def _plugin():
    """Le module du plugin, chargé depuis plugins/empire/ (il n'est pas un paquet installé)."""
    spec = importlib.util.spec_from_file_location(
        "plugin_empire_essai", DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------- sans Hermes


def test_la_liste_de_panne_de_l_irreversible_est_celle_du_harnais():
    """Les outils que l'irréversible laisse passer en panne sont ses outils sûrs et ceux de ses
    classes natives : la copie du plugin ne dérive pas du harnais."""
    plugin = _plugin()
    defauts = config.defauts_modules()[0]["irreversible"]["irreversible"]
    natifs = {
        o
        for c in defauts["classes"]
        if c["approbateur"] == "natif"
        for o in c["outils"]
    }
    assert set(plugin.OUTILS_SURS_EN_PANNE) == set(defauts["outils_surs"])
    assert set(plugin.OUTILS_NATIFS_EN_PANNE) == natifs


def test_le_manifeste_annonce_les_quatre_sortes_de_crochets():
    manifeste = yaml.safe_load(
        (DEPOT / "plugins" / "empire" / "plugin.yaml").read_text()
    )
    assert manifeste["provides_hooks"] == [
        "pre_tool_call",
        "kanban_task_completed",
        "transform_tool_result",
        "post_api_request",
        "post_tool_call",
        "post_auxiliary_call",
        "post_gateway_admission",
        "post_compaction",
        "pre_llm_call",
    ]


# ---------------------------------------------------------------- dans le vrai Hermes


def _profil_bac_a_sable() -> str:
    """Le bac de la règle 11 corrigée, `~/.config/empire` et `~/.local` compris
    (`hermes_isole.profil_bac_a_sable`, seconde reprise de W1b)."""
    return hi.profil_bac_a_sable()


def _harnais(tmp_path: Path) -> Path:
    """Une copie du paquet entier (sans caches) : le harnais tel que la roue l'emporte."""
    src = tmp_path / "harnais" / "src"
    shutil.copytree(
        DEPOT / "src" / "empire_harnais",
        src / "empire_harnais",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return src


def _preparer(tmp_path: Path, harnais: Path) -> tuple[dict, dict]:
    home = tmp_path / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(
        DEPOT / "plugins" / "empire",
        home / "plugins" / "empire",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for dossier in ("Empire/Registres", "Empire/Flux", "garde/autorisations", "etat"):
        (tmp_path / dossier).mkdir(parents=True, exist_ok=True)
    (tmp_path / "Empire" / "Registres" / "problemes.md").write_text(REGISTRE)
    lanceur = [str(PYTHON), "-I", "-B", str(OBSERVATEUR / "lanceur_hermes.py")]
    empire = {
        "chemins": {
            "empire": str(tmp_path / "Empire"),
            "flux": str(tmp_path / "Empire" / "Flux"),
            "personnel": str(tmp_path / "Prive"),
            "banc_cache": str(tmp_path / "Banc-secret"),
            "hermes": str(home),
        },
        "commandes": {"hermes": [*lanceur, str(RACINE_HERMES)]},
        "garde": {
            "journal": str(tmp_path / "garde" / "journal.jsonl"),
            "dossier_autorisations": str(tmp_path / "garde" / "autorisations"),
            "dossier_alias": str(tmp_path / "bin"),
            "profils_en_service": ["default"],
        },
        "flux": {"kanban": {"curseurs": str(tmp_path / "etat" / "flux")}},
        "observateur": {"etat": str(tmp_path / "etat" / "observateur")},
        "irreversible": {"classes_instance": []},
    }
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(empire, allow_unicode=True), encoding="utf-8")
    reglages_plugin = {"harnais_src": str(harnais), "empire_config": str(fichier)}
    hermes = {
        "plugins": {
            "enabled": ["empire"],
            "entries": {"empire": {"settings": reglages_plugin}},
        }
    }
    (home / "config.yaml").write_text(yaml.safe_dump(hermes), encoding="utf-8")
    env = {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "LANG": "fr_FR.UTF-8",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        # Règle 11 corrigée : le magasin d'exécution est un clone dans l'essai.
        "HERMES_RUNTIME_DIR": str(hi.cloner_magasin(tmp_path)),
        "XDG_STATE_HOME": str(tmp_path / "etat"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }
    return env, config.charger(fichier)


def _lancer(tmp_path: Path, mode: str, harnais: Path) -> tuple[dict, dict]:
    env, reglages = _preparer(tmp_path, harnais)
    commande = [
        str(BAC_A_SABLE), "-p", _profil_bac_a_sable(), str(PYTHON), "-I", "-B",
        str(ICI / "branchement_reel.py"), str(RACINE_HERMES), str(OBSERVATEUR), mode,
    ]  # fmt: skip
    fini = subprocess.run(
        commande, env=env, cwd=tmp_path, capture_output=True, text=True, timeout=240
    )
    assert fini.returncode == 0, fini.stderr[-4000:]
    return json.loads(fini.stdout.strip().splitlines()[-1]), reglages


def _flux(reglages: dict) -> list[dict]:
    dossier = Path(reglages["chemins"]["flux"])
    return [
        json.loads(x)
        for f in sorted(dossier.glob("*.jsonl"))
        for x in f.read_text(encoding="utf-8").splitlines()
    ]


@exige_hermes
def test_les_neuf_crochets_branches_font_ce_que_leur_paquet_promet(tmp_path):
    rapport, reglages = _lancer(tmp_path, "complet", _harnais(tmp_path))
    liste, r = rapport["liste"], rapport["resultats"]

    # Le gestionnaire de plugins liste chaque crochet du plugin empire.
    plugin = liste["plugin"]
    assert plugin["enabled"] and plugin["error"] is None and plugin["hooks"] == 22
    assert liste["crochets"] == [
        "pre_tool_call",
        "pre_tool_call",
        "pre_tool_call",
        "kanban_task_completed",
        "pre_tool_call",
        "transform_tool_result",
        "pre_tool_call",
        "pre_tool_call",
        "post_api_request",
        "pre_tool_call",
        "post_tool_call",
        "pre_tool_call",
        "pre_tool_call",
        "post_tool_call",
        "post_tool_call",
        "post_auxiliary_call",
        "post_gateway_admission",
        "post_compaction",
        "transform_tool_result",
        "pre_llm_call",
        "pre_tool_call",
        "transform_tool_result",
    ]
    # J3 (C2) : le rappel des portes est enveloppé par la relance ; le crochet d'écriture suit
    # l'irréversible.
    assert liste["rappels"]["pre_tool_call"] == [
        "empire_harnais.irreversible.relance.Crochet.pre_tool_call",
        "empire_harnais.irreversible.crochets.pre_tool_call",
        "empire_harnais.irreversible.ecriture.Crochet.pre_tool_call",
        "empire_harnais.diagnostics.crochet.Crochet.pre_tool_call",
        "empire_harnais.portes.zones.Crochet.pre_tool_call",
        "empire_harnais.adverse.crochet.Crochet.pre_tool_call",
        "empire_harnais.gardes.noyau.Gardes.pre_tool_call",
        "empire_harnais.gardes_forge.garde.GardeConfig.pre_tool_call",
        "empire_harnais.patron.crochet.Crochet.pre_tool_call",
        "empire_harnais.crise.approbation.Crochet.pre_tool_call",
    ]
    # Un seul rappel de fin de carte, celui du plugin (R64b) : il appelle l'observateur,
    # puis le branchement du classement. Hermes nomme le module du plugin
    # (plugins_loader.py:700-709) : le nom se compare sans lui.
    (fin,) = liste["rappels"]["kanban_task_completed"]
    assert ".".join(fin.rsplit(".", 2)[1:]) == "FinDeCarte.kanban_task_completed"

    # Un refus de porte (B1), un refus d'irréversible (B5), une lecture qui passe.
    assert "Porte P6 (étape 9)" in r["porte"] and "sortie absente" in r["porte"]
    assert r["irreversible"].startswith("Action irréversible refusée : message_agent")
    assert r["lecture"] is None

    # Une fiche de l'observateur (B4) : la clôture sans artefact, faite par la vraie voie de
    # l'outil, donne une fiche au registre et une carte fille.
    assert r["cloture"].get("ok") is True, r["cloture"]
    registre = (
        Path(reglages["chemins"]["empire"]) / "Registres" / "problemes.md"
    ).read_text()
    assert f"P-OBS-default-{r['sans_artefact']}" in registre
    base = Path(reglages["chemins"]["hermes"]) / "kanban.db"
    con = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    try:
        filles = con.execute(
            "SELECT l.parent_id FROM task_links l JOIN tasks t ON t.id = l.child_id "
            "WHERE t.created_by = 'empire-observateur'"
        ).fetchall()
    finally:
        con.close()
    assert filles == [(r["sans_artefact"],)]

    # Au flux, une ligne par paquet, sans contenu.
    lignes = _flux(reglages)
    vues = {(x["source"], x["type"], x["statut"], x.get("outil")) for x in lignes}
    assert ("pre_tool_call", "porte", "bloque", "kanban_complete") in vues
    assert ("irreversible", "irreversible", "bloque", "message_agent") in vues
    assert ("observateur", "cloture", "sans_artefact", None) in vues
    assert "CONTENU-ARG" not in json.dumps(
        lignes
    ) and "sortie absente" not in json.dumps(lignes)


@exige_hermes
def test_harnais_introuvable_les_neuf_crochets_passent_en_panne(tmp_path):
    vide = tmp_path / "harnais-absent"
    vide.mkdir()
    rapport, _ = _lancer(tmp_path, "panne", vide)
    liste, r = rapport["liste"], rapport["resultats"]
    assert liste["plugin"]["hooks"] == 22 and liste["plugin"]["error"] is None
    assert [n.rsplit(".", 2)[-2] for n in liste["rappels"]["pre_tool_call"]] == [
        "Panne",
        "PanneIrreversible",
        "PanneEcriture",
        "PanneDiagnostic",
        "PanneZones",
        "PanneAdverse",
        "PanneGardes",
        "PanneGardeConfig",
        "PanneMuette",
        "PanneRedescente",
    ]
    assert liste["rappels"]["kanban_task_completed"][0].endswith(
        "PanneObservateur.kanban_task_completed"
    )
    assert "le harnais de l'Empire ne se charge pas" in r["irreversible"]
    assert "ModuleNotFoundError" in r["irreversible"]
    # Les outils sûrs et natifs passent l'irréversible ; kanban_create reste fermé par les portes.
    assert r["lecture"] is None and r["terminal"] is None
    assert "Porte de l'Empire fermée" in r["kanban_create"]
    assert r["observateur"] == []  # aucun résultat, aucune exception remontée à Hermes

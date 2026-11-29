"""Le plugin `empire` dans le vrai Hermes v0.22.5 : chargé par son chargeur, crochets appelés par
le gestionnaire de plugins (même montage que tests/flux/test_hermes_reel.py, A3).

L'essai tourne dans l'interpréteur de la passerelle (environnement le plus récent sous
~/.hermes/installs), avec un HERMES_HOME temporaire, sous `sandbox-exec` qui refuse toute
écriture dans les dossiers de production. Le harnais est une copie réduite (socle, schéma,
patron, garde, registres, flux, portes, et ce qu'ils importent de proche en proche,
tests/installation/copie_reduite.py) : l'essai ne dépend pas du travail en cours des autres
modules.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from installation.copie_reduite import SOCLE, copier_harnais_reduit

from . import hermes_isole as hi

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
MODULES = ("patron", "garde", "registres", "flux", "portes")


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
pytestmark = pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)


def harnais_reduit(tmp_path: Path) -> Path:
    """Le socle, le schéma, les MODULES et ce qu'ils importent, de proche en proche (HR) :
    `decision` par les règles du patron, `releve` par l'état de la garde, entre autres."""
    src = tmp_path / "harnais" / "src" / "empire_harnais"
    copier_harnais_reduit(src, (*SOCLE, *MODULES, "schema"))
    return src.parent


def preparer(tmp_path: Path, harnais: Path) -> dict[str, str]:
    home = tmp_path / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(DEPOT / "plugins" / "empire", home / "plugins" / "empire")
    (tmp_path / "Empire").mkdir(exist_ok=True)
    (tmp_path / "travail").mkdir(exist_ok=True)
    empire = {
        "chemins": {
            "empire": str(tmp_path / "Empire"),
            "personnel": str(tmp_path / "Prive"),
            "banc_cache": str(tmp_path / "Banc-secret"),
            "hermes": str(home),
        },
        "garde": {
            "journal": str(tmp_path / "garde" / "journal.jsonl"),
            "dossier_autorisations": str(tmp_path / "garde" / "autorisations"),
            "dossier_alias": str(tmp_path / "bin"),
            "profils_en_service": ["default"],
        },
    }
    (tmp_path / "empire.yaml").write_text(yaml.safe_dump(empire), encoding="utf-8")
    reglages_plugin = {
        "harnais_src": str(harnais),
        "empire_config": str(tmp_path / "empire.yaml"),
    }
    config = {
        "plugins": {
            "enabled": ["empire"],
            "entries": {"empire": {"settings": reglages_plugin}},
        }
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        # Règle 11 corrigée (seconde reprise de W1b) : le magasin d'exécution est un clone
        # dans l'essai, et Hermes n'y prépare rien (hermes_cli/venv_sync.py:374).
        "HERMES_RUNTIME_DIR": str(hi.cloner_magasin(tmp_path)),
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
        "XDG_STATE_HOME": str(tmp_path / "etat"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def lancer(tmp_path: Path, mode: str, harnais: Path) -> dict:
    profil = hi.profil_bac_a_sable()  # règle 11 corrigée, `~/.local` compris
    commande = [
        str(BAC_A_SABLE),
        "-p",
        profil,
        str(PYTHON),
        "-I",
        "-B",
        str(ICI / "hermes_reel.py"),
        str(RACINE_HERMES),
        mode,
        str(tmp_path / "travail"),
    ]
    resultat = subprocess.run(
        commande,
        env=preparer(tmp_path, harnais),
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    return json.loads(resultat.stdout.strip().splitlines()[-1])


def lignes_du_flux(tmp_path: Path) -> list[dict]:
    fichiers = sorted((tmp_path / "Empire" / "Flux").glob("*.jsonl"))
    return [
        json.loads(x)
        for f in fichiers
        for x in f.read_text(encoding="utf-8").splitlines()
    ]


def test_les_portes_dans_le_vrai_hermes(tmp_path):
    rapport = lancer(tmp_path, "portes", harnais_reduit(tmp_path))
    (plugin,) = rapport["plugins"]
    # Neuf crochets depuis l'intégration de la fin : six pre_tool_call (les portes,
    # l'irréversible, le crochet d'écriture, le diagnostic, la porte de lecture, la porte du go
    # de la revue adverse), la fin de carte (kanban_task_completed), le diagnostic
    # (transform_tool_result) et la veille du budget (post_api_request) ; sept depuis C12. Hermes compte une entrée par enregistrement
    # (hermes_cli/plugins_loader.py:636 ; hermes_cli/plugins.py:1502). Un module que le harnais
    # réduit de cet essai n'a pas donne son crochet de panne à sa place : le compte ne change
    # pas.
    assert plugin["enabled"] and plugin["error"] is None and plugin["hooks"] == 22
    assert (
        rapport["rappels"] == 10
    )  # vague 2 : gardes, config, patron ; puis la sortie de crise
    r = rapport["resultats"]
    assert (
        "Porte P6 (étape 9)" in r["sans_artefact"]
        and "sortie absente" in r["sans_artefact"]
    )
    assert r["hors_patron"] is None
    assert "tour déclaré 1, tour réel 2" in r["tour_ment"]
    assert r["avec_artefact"] is None
    assert "Porte tableau" in r["terminal_worker"]
    assert "eval exécute un texte calculé" in r["eval_worker"]
    assert (
        "Porte P6 (étape 9)" in r["board_explicite_worker"]
        and "sortie absente" in r["board_explicite_worker"]
    )
    assert r["terminal_hors_worker"] is None
    assert "profil d'essai (Q48)" in r["assignation_essai"]
    assert "Porte redacteur" in r["registre"]
    assert r["lecture"] is None
    auteurs = {a for a, _ in r["commentaires"]}
    assert auteurs == {"empire-portes"}
    corps = [b for _, b in r["commentaires"]]
    assert corps[0].startswith("Porte P6 (étape 9) : kanban_complete refusé")
    assert any(b.startswith("Porte tableau : terminal refusé") for b in corps)

    flux = lignes_du_flux(tmp_path)
    assert [(x["porte"], x["outil"]) for x in flux] == [
        ("P6", "kanban_complete"),
        ("P6", "kanban_complete"),
        ("tableau", "terminal"),
        ("tableau", "terminal"),
        ("P6", "kanban_complete"),
        ("garde", "kanban_create"),
        ("redacteur", "write_file"),
    ]
    assert all(x["statut"] == "bloque" and x["source"] == "pre_tool_call" for x in flux)
    assert "sortie absente" not in json.dumps(flux, ensure_ascii=False)


def test_une_panne_du_harnais_ferme_la_porte(tmp_path):
    vide = tmp_path / "harnais-absent"
    vide.mkdir()
    rapport = lancer(tmp_path, "panne", vide)
    (plugin,) = rapport["plugins"]
    # Harnais introuvable : les neuf crochets de la panne, au même compte.
    assert plugin["enabled"] and plugin["error"] is None and plugin["hooks"] == 22
    r = rapport["resultats"]
    assert (
        "Porte de l'Empire fermée : le harnais ne se charge pas" in r["kanban_complete"]
    )
    assert "ModuleNotFoundError" in r["kanban_complete"]
    assert r["read_file"] is None and r["terminal_hors_worker"] is None
    # Une carte hors patron ne bloque jamais aux portes, même en panne : lue par Hermes seul.
    assert r["carte_libre"] is None
    # Mais depuis l'intégration de la vague 2 (bf651a5), la panne des gardes refuse toute
    # demande de revue, carte hors patron comprise : « Harnais en panne : une classe de panne du
    # plugin refuse `skill_manage`, `kanban_request_review` et `kanban_block` sans l'une des
    # quatre natures » ([source privée] de la campagne ; `PanneGardes`).
    assert (
        "Garde de l'Empire en panne : le harnais ne se charge pas" in r["revue_libre"]
    )
    assert "kanban_request_review refusé" in r["revue_libre"]
    assert r["worker_libre"] is None and r["worker_libre_board"] is None
    for cle in ("carte_patron", "creation", "worker_terminal"):
        assert "le harnais ne se charge pas" in r[cle], cle

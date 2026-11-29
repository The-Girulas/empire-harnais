"""Le plugin dans le vrai Hermes v0.22.5 : chargé par son chargeur, crochets émis par son code.

L'essai tourne dans l'interpréteur de la passerelle (environnement le plus récent sous
~/.hermes/installs, celui que charge le processus `gateway run`), avec un HERMES_HOME
temporaire, sous `sandbox-exec` qui refuse toute écriture dans les dossiers de production.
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

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
INTERDITS = (
    MAISON / ".hermes",
    MAISON / "Carnet",
    MAISON / "Empire",
    MAISON / "Projets",
    MAISON / "Library" / "LaunchAgents",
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
pytestmark = pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)


def harnais_reduit(tmp_path: Path) -> Path:
    """Copie du harnais réduite au socle, au schéma, au module flux et à `evaluateur`, que
    les crochets du flux importent (A4), et à ce qu'ils importent, de proche en proche (HR) :
    `cartes` par la lecture en copie des bases (V2-12)."""
    src = tmp_path / "harnais" / "src" / "empire_harnais"
    copier_harnais_reduit(src, (*SOCLE, "schema", "flux", "evaluateur"))
    return src.parent


def preparer(tmp_path: Path) -> dict[str, str]:
    home = tmp_path / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(
        DEPOT / "plugins" / "empire-observateur",
        home / "plugins" / "empire-observateur",
    )
    (tmp_path / "Empire").mkdir()
    empire = {
        "chemins": {
            "empire": str(tmp_path / "Empire"),
            "personnel": str(tmp_path / "Prive"),
            "banc_cache": str(tmp_path / "Banc-secret"),
            "hermes": str(home),
        },
        "flux": {"kanban": {"curseurs": str(tmp_path / "etat")}},
    }
    (tmp_path / "empire.yaml").write_text(yaml.safe_dump(empire), encoding="utf-8")
    reglages_plugin = {
        "harnais_src": str(harnais_reduit(tmp_path)),
        "empire_config": str(tmp_path / "empire.yaml"),
    }
    config = {
        "plugins": {
            "enabled": ["empire-observateur"],
            "entries": {"empire-observateur": {"settings": reglages_plugin}},
        },
        # B5 : approbation à la main, sans juge automatique (aucun appel de modèle).
        "approvals": {"mode": "manual"},
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        "XDG_STATE_HOME": str(tmp_path / "etat"),
        # Sans cela, le lanceur prépare un runtime neuf pour ce dossier temporaire puis s'y
        # relance (hermes_bootstrap.py:584-597 ; hermes_cli/venv_sync.py:343-377, 574-576) :
        # l'essai tournerait hors de l'environnement de la passerelle.
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }


def lancer(tmp_path: Path) -> subprocess.CompletedProcess:
    profil = "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{chemin.resolve()}"))'
        for chemin in INTERDITS
        if chemin.exists()
    )
    commande = [
        str(BAC_A_SABLE),
        "-p",
        profil,
        str(PYTHON),
        "-I",
        "-B",
        str(ICI / "hermes_reel.py"),
        str(RACINE_HERMES),
    ]
    return subprocess.run(
        commande,
        env=preparer(tmp_path),
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_le_plugin_tourne_dans_le_vrai_hermes(tmp_path):
    resultat = lancer(tmp_path)
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    rapport = json.loads(resultat.stdout.strip().splitlines()[-1])
    (plugin,) = rapport["plugins"]
    # Six crochets du flux, plus le tic du dispatcher (W2) : on_kanban_dispatch_tick.
    assert plugin["enabled"] and plugin["error"] is None and plugin["hooks"] == 7
    assert set(rapport["crochets"].values()) == {1}

    fichiers = sorted((tmp_path / "Empire" / "Flux").glob("*.jsonl"))
    assert fichiers, "aucune ligne écrite : " + resultat.stderr[-2000:]
    brut = "".join(f.read_text(encoding="utf-8") for f in fichiers)
    lignes = [json.loads(ligne) for ligne in brut.splitlines()]
    resume = [(ligne["source"], ligne["statut"]) for ligne in lignes]
    assert resume == [
        ("post_tool_call", "ok"),
        ("post_tool_call", "bloque"),
        ("post_tool_call", "bloque"),
        # R23 (B5b) : le refus d'execute_code, reconnu par la parade branchée.
        ("post_tool_call", "bloque"),
        # Deux erreurs à la forme d'un refus, sans la marque « BLOCKED » : « erreur » (W2).
        ("post_tool_call", "erreur"),
        ("post_tool_call", "erreur"),
        ("subagent_start", "demarre"),
        ("subagent_stop", "termine"),
        ("subagent_stop", "echoue"),
        ("on_session_finalize", "finalisee"),
        # B5 : un appel de modèle, puis le refus d'approbation d'execute_code, enfin « bloque ».
        ("post_api_request", "ok"),
        ("post_approval_response", "bloque"),
        # R23 (B5b) : les refus sans personne (cron, -q, webhook), par post_tool_call.
        ("post_tool_call", "bloque"),
        ("post_tool_call", "bloque"),
        ("post_tool_call", "bloque"),
        # W2 (R23) : le vrai juge refuse execute_code sans personne ; il émet sa réponse
        # (decided_by aux_llm), puis les vrais refus de computer_use (cron), de write_file vers
        # la config SSH (-q) et d'execute_code (juge) arrivent « bloque » par post_tool_call.
        ("post_approval_response", "bloque"),
        ("post_tool_call", "bloque"),
        ("post_tool_call", "bloque"),
        ("post_tool_call", "bloque"),
    ]
    assert rapport["vrais_refus"] == {
        "computer_use": True,
        "write_file": True,
        "execute_code": True,
    }
    assert lignes[15]["type"] == "approbation_juge"
    assert [ligne["outil"] for ligne in lignes[16:]] == [
        "computer_use",
        "write_file",
        "execute_code",
    ]
    assert "BLOCKED" not in brut
    assert lignes[0]["outil"] == "terminal" and lignes[0]["duree_ms"] == 12
    assert lignes[1]["outil"] == "kanban_complete"
    # Le refus d'approbation, émis sans statut : Hermes le tire en "error", le flux dit "bloque".
    assert lignes[2]["outil"] == "terminal" and lignes[2]["duree_ms"] == 3
    # Refus de execute_code (vrai `_error_result`, avec `user_summary`) : « bloque » par la
    # parade ; computer_use et write_file (vrai `tool_error`) : Hermes les tire en "error",
    # rien ne les distingue, le flux dit "erreur".
    assert [ligne["outil"] for ligne in lignes[3:6]] == [
        "execute_code",
        "computer_use",
        "write_file",
    ]
    assert lignes[7]["duree_ms"] == 1500 and lignes[7]["modele"] == "z-ai/glm-5.3-flash"
    assert (
        lignes[7]["tokens_entree"],
        lignes[7]["tokens_sortie"],
        lignes[7]["cout_usd"],
    ) == (1000, 120, 0.0031)
    assert lignes[8]["duree_ms"] == 250 and "modele" not in lignes[8]
    assert (lignes[9]["modele"], lignes[9]["tokens_entree"], lignes[9]["cout_usd"]) == (
        "xiaomi/mimo-v2",
        7010,
        0.0185,
    )
    assert (
        lignes[10]["modele"],
        lignes[10]["tokens_entree"],
        lignes[10]["tokens_sortie"],
        lignes[10]["duree_ms"],
    ) == ("xiaomi/mimo-v2", 3000, 250, 1250)
    assert "cout_usd" not in lignes[10]
    # R45 : le fournisseur configuré (`provider`), jamais `upstream_provider` (« xiaomi »),
    # qui vit dans `response` avec le texte de la réponse.
    assert lignes[10]["fournisseur"] == "openrouter"
    assert (lignes[11]["type"], lignes[11]["outil"]) == ("approbation", "execute_code")
    # R23 : sans personne (cron, -q, webhook), le vrai garde refuse execute_code sans émettre
    # post_approval_response (tools/approval.py:1247-1253) : 0 ligne de cette source. Le refus
    # arrive pourtant au flux, « bloque », par post_tool_call et la parade branchée (B5b).
    assert rapport["sans_personne"] == {
        nom: {
            "approuve": False,
            "lignes_ajoutees": 0,
            "parade": True,
            "statut_post_tool_call": "bloque",
        }
        for nom in ("cron", "q", "webhook")
    }
    assert [ligne["outil"] for ligne in lignes[12:15]] == ["execute_code"] * 3
    assert all(ligne["profil"] == "default" for ligne in lignes)
    assert "CONTENU" not in brut

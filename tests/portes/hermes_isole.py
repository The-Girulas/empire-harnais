"""Lancer un script dans le vrai Hermes v0.22.5, isolé, depuis pytest (paquet V1).

- L'interpréteur : celui de la passerelle, relevé en lecture dans
  `~/.hermes/installs/*/facts.json` (`packages.venv.environment`, la génération sélectionnée).
- Un HERMES_HOME temporaire, et `HERMES_DISABLE_LAZY_INSTALLS=1` : sans elle, Hermes prépare ses
  dépendances dans le dossier temporaire (1,3 Go, constaté le 28/10).
- `sandbox-exec` refuse toute écriture dans les dossiers de production, `~/.local` compris ;
  `-I -B` et `PYTHONDONTWRITEBYTECODE=1` : aucun cache écrit dans `~/.hermes/hermes-agent`.
- Règle 11 corrigée (vague 4 bis) : `HERMES_RUNTIME_DIR` sur un clone APFS du magasin
  (`cp -c -R ~/.hermes/tools <essai>/tools`). Sans lui, un Hermes isolé résout son magasin dans
  celui de son propriétaire (pm/environments.py:211-250 : `store_root`, puis `_unstamped_store`,
  `owning_home_root(...)/tools`) et peut y republier le Python de la production ; avec lui, le
  magasin est le clone (`HERMES_RUNTIME_DIR` lu en premier, 214-223). Prouvé par
  `test_hermes_isole.py` : rouge, le script lancé résolvait `~/.hermes/tools`.
- Aucune passerelle, aucun modèle, aucune séance d'agent : le script appelle les crochets par le
  gestionnaire de plugins de Hermes.

Le dossier personnel réel se lit par `pwd` : un montage de test qui redirige HOME (tests de
l'irréversible) ne déplace ni l'interpréteur ni la liste des dossiers interdits.
"""

from __future__ import annotations

import json
import os
import pwd
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
MAISON_REELLE = Path(pwd.getpwuid(os.getuid()).pw_dir)
RACINE_HERMES = MAISON_REELLE / ".hermes" / "hermes-agent"
INSTALLS = MAISON_REELLE / ".hermes" / "installs"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
MAGASIN = MAISON_REELLE / ".hermes" / "tools"
INTERDITS = (
    MAISON_REELLE / ".hermes",
    MAISON_REELLE / "Carnet",
    MAISON_REELLE / "Empire",
    MAISON_REELLE / "Projets",
    MAISON_REELLE / ".config" / "empire",
    MAISON_REELLE / ".local",
    MAISON_REELLE / "Library" / "LaunchAgents",
)
PLUGINS = ("empire", "empire-observateur")


def interprete_passerelle() -> Path | None:
    """`<environment>/bin/python` de la génération sélectionnée (facts.json, lu seulement)."""
    surcharge = os.environ.get("EMPIRE_HERMES_PYTHON")
    if surcharge:
        return Path(surcharge)
    for faits in sorted(INSTALLS.glob("*/facts.json")):
        try:
            env = json.loads(faits.read_text(encoding="utf-8"))["packages"]["venv"]
            python = Path(env["environment"]) / "bin" / "python"
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if python.is_file():
            return python
    return None


PYTHON = interprete_passerelle()
exige_hermes = pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)


def profil_bac_a_sable(interdits: tuple[Path, ...] = INTERDITS) -> str:
    return "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{chemin.resolve()}"))'
        for chemin in interdits
        if chemin.exists()
    )


def cloner_magasin(dossier: Path) -> Path:
    """Le clone APFS du magasin dans `dossier/tools` (fait une fois par essai) : la valeur de
    `HERMES_RUNTIME_DIR`. `cp -c` clone sans copier les octets (cp(1), `-c`) ; le magasin n'est
    que lu."""
    clone = dossier / "tools"
    if not clone.is_dir():
        subprocess.run(
            ["/bin/cp", "-c", "-R", str(MAGASIN), str(clone)],
            check=True,
            capture_output=True,
            timeout=120,
        )
    return clone.resolve()


def copier_harnais(dossier: Path) -> Path:
    """Une copie du paquet (sans caches) : le harnais tel que la roue l'emporte. Rend `src`."""
    src = dossier / "src"
    shutil.copytree(
        DEPOT / "src" / "empire_harnais",
        src / "empire_harnais",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return src


def preparer_profil(racine: Path, nom: str, reglages: dict[str, dict]) -> Path:
    """Le profil `nom` sous `<racine>/profiles/` : les deux plugins copiés dans son dossier
    `plugins/` (comme `rsync`), réglés puis activés dans son config.yaml. `reglages` : par plugin,
    ses `settings` (`harnais_src`, `empire_config`)."""
    foyer = racine / "profiles" / nom
    (foyer / "plugins").mkdir(parents=True)
    for plugin in PLUGINS:
        shutil.copytree(
            DEPOT / "plugins" / plugin,
            foyer / "plugins" / plugin,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    configuration = {
        "plugins": {
            "enabled": list(PLUGINS),
            "entries": {p: {"settings": reglages.get(p, {})} for p in PLUGINS},
        }
    }
    (foyer / "config.yaml").write_text(yaml.safe_dump(configuration), encoding="utf-8")
    return foyer


def preparer_racine(dossier: Path) -> Path:
    """La racine de Hermes de l'essai (le Tableau y vit) : un config.yaml la marque comme telle."""
    racine = dossier / "home"
    (racine / "profiles").mkdir(parents=True)
    (racine / "config.yaml").write_text("{}\n", encoding="utf-8")
    return racine


def lancer(
    script: Path,
    *arguments: str,
    racine: Path,
    maison: Path,
    cwd: Path,
    delai_s: int = 240,
) -> dict:
    """Le script dans le vrai Hermes isolé ; rend sa dernière ligne JSON. Le magasin est un
    clone à côté de la racine de l'essai (`HERMES_RUNTIME_DIR`, règle 11 corrigée)."""
    maison.mkdir(parents=True, exist_ok=True)
    env = {
        "HOME": str(maison),
        "PATH": "/usr/bin:/bin",
        "LANG": "fr_FR.UTF-8",
        "HERMES_HOME": str(racine),
        "HERMES_KANBAN_HOME": str(racine),
        "HERMES_RUNTIME_DIR": str(cloner_magasin(racine.parent)),
        "XDG_STATE_HOME": str(maison / "etat"),
        "HERMES_GATEWAY_LOCK_DIR": str(maison / "verrous"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }
    commande = [
        str(BAC_A_SABLE), "-p", profil_bac_a_sable(), str(PYTHON), "-I", "-B",
        str(script), str(RACINE_HERMES), *arguments,
    ]  # fmt: skip
    fini = subprocess.run(
        commande, env=env, cwd=cwd, capture_output=True, text=True, timeout=delai_s
    )
    assert fini.returncode == 0, fini.stderr[-4000:]
    return json.loads(fini.stdout.strip().splitlines()[-1])


def lignes_du_flux(dossier: Path) -> list[dict]:
    return [
        json.loads(ligne)
        for fichier in sorted(dossier.glob("*.jsonl"))
        for ligne in fichier.read_text(encoding="utf-8").splitlines()
    ]

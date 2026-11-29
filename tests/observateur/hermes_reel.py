"""Le vrai Hermes v0.22.5 pour les essais de l'observateur, côté pytest.

Les scénarios (`scenarios.py`) et la ligne de commande d'essai (`lanceur_hermes.py`) tournent
dans l'interpréteur de la passerelle (l'environnement le plus récent sous ~/.hermes/installs),
avec un HERMES_HOME et un HERMES_KANBAN_HOME jetables, sous `sandbox-exec` qui refuse toute
écriture dans les dossiers de production. Ils importent le code installé sans passer par
`hermes_cli.main` : ce point d'entrée prépare 1,3 Go de dépendances pour tout nouveau dossier
de données (constaté le 28/10), alors que les modules du Tableau n'en ont pas besoin.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from installation.copie_reduite import SOCLE, copier_harnais_reduit

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
# Les dossiers de production, ceux de la règle 11 corrigée ([source privée], vague 4 bis) :
# `~/.local` porte les alias de profils et les verrous de la dorsale, `~/.config/empire`
# l'instance d'`empire.yaml`, que la garde de la suite surveille (tests/conftest.py).
INTERDITS = (
    MAISON / ".hermes",
    MAISON / "Carnet",
    MAISON / "Empire",
    MAISON / "Projets",
    MAISON / ".config" / "empire",
    MAISON / ".local",
    MAISON / "Library" / "LaunchAgents",
)
# Le harnais réduit aux modules que l'observateur appelle : l'essai ne dépend pas de l'état,
# en cours, des défauts des modules des autres paquets. `irreversible` : l'observateur y lit le
# foyer Hermes de l'appel (`irreversible.reglages.foyer`, V1). `evaluateur` : les crochets du
# flux l'importent (`flux/crochets.py`, A4). `lecons` : l'écriture d'un registre l'importe
# (`registres/ancre.py`, `_controle_fiches`, A8). `decision` : les règles du patron l'importent
# (`patron/regles.py`, la fiche reliée à ses générateurs, HQ-7). Le reste de ce qu'ils importent,
# de proche en proche, la copie le prend d'elle-même (`releve`, par `garde/etat.py` ; HR,
# tests/installation/copie_reduite.py).
MODULES_UTILES = (
    "flux",
    "patron",
    "registres",
    "garde",
    "irreversible",
    "observateur",
    "evaluateur",
    "lecons",
    "decision",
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
DISPONIBLE = PYTHON is not None and BAC_A_SABLE.is_file() and RACINE_HERMES.is_dir()
exige_hermes = pytest.mark.skipif(
    not DISPONIBLE, reason="Hermes installé ou sandbox-exec absent sur cette machine"
)


def profil_bac_a_sable() -> str:
    """Tout est permis, sauf d'écrire dans un dossier de production. Un dossier absent est
    refusé aussi : le bac en refuse la création."""
    return "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{chemin.resolve()}"))' for chemin in INTERDITS
    )


def commande_hermes(dans_le_bac: bool) -> list[str]:
    """La commande `hermes` d'essai (clé du socle commandes.hermes) : le vrai gestionnaire
    de `hermes kanban` (hermes_cli/kanban.py:139), lancé par l'interpréteur de la passerelle.
    Hors du bac à sable (depuis pytest), elle y entre ; dedans (depuis un scénario), elle y est."""
    base = [str(PYTHON), "-I", "-B", str(ICI / "lanceur_hermes.py"), str(RACINE_HERMES)]
    if dans_le_bac:
        return base
    return [str(BAC_A_SABLE), "-p", profil_bac_a_sable(), *base]


def harnais_reduit(dossier: Path) -> Path:
    """Copie du harnais (socle, schéma, modules utiles et ce qu'ils importent, de proche en
    proche) ; rend le dossier `src`."""
    src = dossier / "src" / "empire_harnais"
    copier_harnais_reduit(src, (*SOCLE, "schema", *MODULES_UTILES))
    return src.parent


def environnement(home: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    """Un environnement neuf : rien de la session ne passe (ni HERMES_KANBAN_DB, ni clé)."""
    return {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "LANG": "fr_FR.UTF-8",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
        **(extra or {}),
    }


def lancer_scenario(
    nom: str, home: Path, extra: dict[str, str] | None = None, *args: str
) -> dict:
    """Lance un scénario de `scenarios.py` dans le bac à sable ; rend sa dernière ligne JSON."""
    commande = [
        str(BAC_A_SABLE),
        "-p",
        profil_bac_a_sable(),
        str(PYTHON),
        "-I",
        "-B",
        str(ICI / "scenarios.py"),
        str(RACINE_HERMES),
        nom,
        *args,
    ]
    resultat = subprocess.run(
        commande,
        env=environnement(home, extra),
        cwd=home.parent,
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert resultat.returncode == 0, resultat.stderr[-4000:]
    return json.loads(resultat.stdout.strip().splitlines()[-1])

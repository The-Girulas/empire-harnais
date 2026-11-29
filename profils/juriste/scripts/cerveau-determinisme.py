"""cerveau-determinisme : la revue hebdomadaire du déterminisme du cerveau juridique (AP37, R19).

Routine 199b0e83a208 du Juriste, sans agent (`no_agent: true`), livrée en `local`. Hermes la lance
par son propre interpréteur, depuis `<foyer>/scripts/`. Le script remplace celui de la production,
qui portait son alerte d'échec par une messagerie externe, plateforme que la relève coupe : en échec, il ouvre à
la place une carte au Juriste, avec une clé d'idempotence (une par semaine et par code d'échec).

Les deux valeurs de l'instance, `CERVEAU_PYTHON` (l'interpréteur du moteur) et `CERVEAU_WORKSPACE`
(son espace de travail), viennent de l'environnement, sinon du fichier `cerveau-determinisme.conf`
voisin, sous `scripts/` du foyer : des lignes `CLE=valeur`, lues sans être exécutées. Aucune n'est
écrite ici.

Succès : sortie vide, code 0, un passage muet. Échec : une carte au Juriste, le message sur la
sortie standard, code 1.
"""

from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

PROFIL = "juriste"
CONF = "cerveau-determinisme.conf"
CLES = ("CERVEAU_PYTHON", "CERVEAU_WORKSPACE")
DELAI_S = 3600
DELAI_CARTE_S = 120


def _harnais() -> None:
    """Rend le harnais importable comme le plugin `empire` (plugins/empire/__init__.py) :
    installé, sinon `EMPIRE_HARNAIS_SRC`, sinon le dépôt."""
    try:
        import empire_harnais  # noqa: F401
    except ImportError:
        src = os.environ.get("EMPIRE_HARNAIS_SRC") or "~/src/empire-harnais/src"
        chemin = os.path.expanduser(src)
        if chemin not in sys.path:
            sys.path.append(chemin)


_harnais()
from empire_harnais import config  # noqa: E402


def _conf(dossier: Path) -> dict[str, str]:
    """Les lignes `CLE=valeur` du fichier voisin, la dernière gagne ; absent, vide."""
    sortie: dict[str, str] = {}
    try:
        lignes = (dossier / CONF).read_text(encoding="utf-8").splitlines()
    except OSError:
        return sortie
    for ligne in lignes:
        cle, egal, valeur = ligne.partition("=")
        if egal and cle.strip() in CLES:
            sortie[cle.strip()] = valeur.strip()
    return sortie


def _valeurs(dossier: Path) -> dict[str, str]:
    lues = _conf(dossier)
    return {c: os.environ.get(c, "").strip() or lues.get(c, "") for c in CLES}


def _controle(valeurs: dict[str, str]) -> tuple[int, str]:
    """Le contrôle : (code, fin de sa sortie). Un manque de réglage est un échec de code 2."""
    python, espace = valeurs["CERVEAU_PYTHON"], valeurs["CERVEAU_WORKSPACE"]
    if not python or not Path(python).is_file():
        return 2, "l'interpréteur du moteur est introuvable (CERVEAU_PYTHON)"
    if not espace or not Path(espace).is_dir():
        return 2, "l'espace de travail du moteur est introuvable (CERVEAU_WORKSPACE)"
    try:
        fait = subprocess.run(
            [python, "-m", "cerveau.cli", "-w", espace, "check", "--determinism"],
            cwd=espace,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=DELAI_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return 1, f"le contrôle n'a pas pu se lancer : {type(e).__name__}"
    fin = "\n".join((fait.stdout + fait.stderr).splitlines()[-40:])
    return fait.returncode, fin


def _carte(code: int, fin: str) -> str:
    """Ouvre la carte d'alerte ; rend son id, ou lève OSError."""
    reglages = config.charger()
    production = config.valeur(
        reglages, "boards.production", config.du_socle("boards.production")
    )
    env = dict(os.environ)
    if isinstance(production, list) and production:
        env["HERMES_KANBAN_BOARD"] = str(production[0])
    annee, semaine, _ = dt.date.today().isocalendar()
    corps = (
        "Critères : fini quand le contrôle de déterminisme repasse au vert, ou que l'écart est "
        "expliqué au principal.\n\n"
        f"La revue hebdomadaire du déterminisme du cerveau juridique a échoué (code {code}).\n\n"
        f"{fin}\n\n"
        "À faire : relancer `cerveau check --determinism` sur l'espace de travail et prévenir le "
        "principal ; ne pas employer le vault compilé comme preuve tant que ce n'est pas résolu."
    )
    argv = [
        *config.commande_hermes(reglages),
        "-p",
        PROFIL,
        "kanban",
        "create",
        "Alerte · déterminisme du cerveau juridique",
        "--body",
        corps,
        "--assignee",
        PROFIL,
        "--idempotency-key",
        f"cerveau-determinisme-{annee}-S{semaine:02d}-code{code}",
    ]
    fait = subprocess.run(
        argv,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=DELAI_CARTE_S,
        check=False,
    )
    if fait.returncode != 0:
        raise OSError(f"code {fait.returncode}")
    return (fait.stdout.strip().splitlines() or ["sans id"])[-1]


def principal() -> int:
    code, fin = _controle(_valeurs(Path(__file__).resolve().parent))
    if code == 0:
        return 0
    try:
        suite = f"carte ouverte : {_carte(code, fin)}"
    except (OSError, subprocess.SubprocessError, config.ReglagesInvalides) as e:
        suite = f"la carte n'a pas pu s'ouvrir ({type(e).__name__})"
    print(
        f"ALERTE cerveau juridique : la revue du déterminisme a échoué (code {code}) ; {suite}."
    )
    print(fin)
    return 1


if __name__ == "__main__":
    sys.exit(principal())

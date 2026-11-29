"""Les gestes joués avec `--executer`, et les vérifications d'après (C8-11, C8-12).

Chaque appel passe par `commandes.hermes`, sans variable HERMES_* héritée, avec HERMES_HOME
sur le foyer du profil que nomme `-p` (garde/profil_hermes.py, M10) et
`HERMES_DISABLE_LAZY_INSTALLS=1` (fait 8 de la spécification). Un écart, ou un geste qui
échoue, lève `Echec` (code 3) : plus aucun geste, rien n'est défait.

Une copie relit sa source par `lstat` au moment de copier, l'ouvre sans suivre de lien, et
n'écrit que sous le foyer du profil créé, dossier par dossier : un lien posé entre le plan et
l'exécution arrête tout au lieu d'être suivi.

La pose dans `config.yaml` (pose.py) relit le fichier sans suivre de lien et le remplace d'un
coup ; elle suit le dernier `config set`, dont Hermes réécrit le même fichier.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.creation import pose
from empire_harnais.creation.plan import TITRE_K28, Plan, egares, titre
from empire_harnais.garde import profil_hermes

DELAI_S = 180.0
STATUT_PLATEFORMES = "none configured"


class Echec(RuntimeError):
    """Un geste ou une vérification a échoué pendant l'exécution : code 3."""


def environnement(argv: Sequence[str], racine: Path) -> dict[str, str]:
    """L'environnement d'un appel : aucune variable HERMES_* héritée, HERMES_HOME sur le foyer
    du profil nommé, les installations paresseuses coupées."""
    env = profil_hermes.environnement(argv, racine, os.environ)
    env["HERMES_DISABLE_LAZY_INSTALLS"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _hermes(plan: Plan, argv: list[str], programme: list[str]) -> str:
    t = titre({"genre": "hermes", "argv": argv})
    try:
        r = subprocess.run(
            [*programme, *argv], env=environnement(argv, plan.racine), capture_output=True,
            text=True, timeout=DELAI_S, stdin=subprocess.DEVNULL, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        raise Echec(f"{t} : délai de {DELAI_S:g} s dépassé") from None
    except OSError as e:
        raise Echec(f"{t} : lancement impossible ({type(e).__name__})") from None
    try:
        profil_hermes.verifier(argv[1], r.stdout, r.stderr)
    except profil_hermes.ProfilIncertain as e:
        raise Echec(f"{t} : {e}") from None
    if r.returncode != 0:
        derniere = ((r.stderr or "").strip().splitlines() or [""])[-1]
        raise Echec(f"{t} : code {r.returncode} ({derniere})")
    return r.stdout or ""


def _valeur_de(sortie: str, etiquette: str) -> str:
    for ligne in sortie.splitlines():
        if ligne.strip().startswith(etiquette):
            return ligne.strip()[len(etiquette) :].strip()
    return ""


def _apres(plan: Plan, argv: list[str], sortie: str) -> None:
    """C8-12 : `config path` rend le config.yaml du profil créé ; `status` ne dit ni
    plateforme ni routine active."""
    t = titre({"genre": "hermes", "argv": argv})
    if argv[2:4] == ["config", "path"]:
        lu = (sortie.strip().splitlines() or [""])[-1].strip()
        attendu = plan.foyer / "config.yaml"
        if os.path.realpath(lu) != os.path.realpath(attendu):
            raise Echec(f"{t} : rend {lu or 'rien'}, attendu {attendu}")
    elif argv[2:] == ["status"]:
        plateformes, jobs = (
            _valeur_de(sortie, "Platforms:"),
            _valeur_de(sortie, "Jobs:"),
        )
        if plateformes != STATUT_PLATEFORMES:
            raise Echec(f"{t} : Platforms: {plateformes or 'absent'}, attendu {STATUT_PLATEFORMES}")  # fmt: skip
        if jobs != "0" and jobs.split(",")[0].strip() != "0 active":
            raise Echec(f"{t} : Jobs: {jobs or 'absent'}, attendu 0 ou 0 active")


def _k28(plan: Plan) -> None:
    """C8-12 : le dossier du profil créé existe à sa place, et nulle part ailleurs (K28)."""
    if os.path.islink(plan.foyer) or not plan.foyer.is_dir():
        raise Echec(f"vérification K28 : {plan.foyer} absent après profile create")
    trouves = egares(plan.racine)
    if trouves:
        raise Echec(f"vérification K28 : {', '.join(trouves)} présent")


def _dossier_sous_foyer(foyer: Path, cible: Path) -> None:
    """Crée les dossiers de `cible` sous `foyer`, un à un, sans jamais suivre un lien."""
    if not cible.is_relative_to(foyer) or ".." in cible.parts:
        raise Echec(f"copie vers {cible} : hors de {foyer}")
    dossiers = [foyer]
    for partie in cible.parent.relative_to(foyer).parts:
        dossiers.append(dossiers[-1] / partie)
    for courant in dossiers:
        if os.path.islink(courant):
            raise Echec(f"copie vers {cible} : {courant} est un lien")
        if not os.path.lexists(courant) and courant != foyer:
            os.mkdir(courant)
        elif not os.path.isdir(courant):
            raise Echec(f"copie vers {cible} : {courant} n'est pas un dossier")


def _copier(plan: Plan, source: str, cible: str) -> None:
    """Une copie : la source relue par `lstat`, ouverte sans suivre de lien, sous le foyer."""
    c = Path(cible)
    _dossier_sous_foyer(plan.foyer, c)
    if not stat.S_ISREG(os.lstat(source).st_mode):
        raise Echec(f"copie {source} : n'est plus un fichier ordinaire")
    drapeaux = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(source, drapeaux), "rb") as entree:
        mode = os.fstat(entree.fileno()).st_mode
        if not stat.S_ISREG(mode):
            raise Echec(f"copie {source} : n'est plus un fichier ordinaire")
        ecriture = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
        with os.fdopen(os.open(c, ecriture, stat.S_IMODE(mode)), "wb") as sortie:
            shutil.copyfileobj(entree, sortie)


def _jouer_geste(plan: Plan, geste: dict[str, Any], programme: list[str]) -> None:
    if geste["genre"] == "hermes":
        _apres(plan, geste["argv"], _hermes(plan, geste["argv"], programme))
    elif geste["genre"] == "copie":
        try:
            _copier(plan, geste["source"], geste["cible"])
        except OSError as e:
            raise Echec(f"{titre(geste)} : {type(e).__name__}") from None
    elif geste["genre"] == pose.GENRE:
        try:
            pose.jouer(plan.foyer, geste)
        except (OSError, ValueError) as e:
            raise Echec(f"{titre(geste)} : {type(e).__name__}") from None
    elif geste["titre"] == TITRE_K28:
        _k28(plan)
    else:
        raise Echec(f"{titre(geste)} : vérification inconnue")


def jouer(plan: Plan, reglages: dict[str, Any]) -> int:
    """Joue les gestes du plan dans l'ordre ; rend leur nombre, ou lève `Echec`."""
    programme = config.commande_hermes(reglages)
    for geste in plan.gestes:
        _jouer_geste(plan, geste, programme)
    return len(plan.gestes)

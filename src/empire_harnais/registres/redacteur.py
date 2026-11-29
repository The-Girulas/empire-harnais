"""Le rédacteur unique : l'en-tête d'un registre et l'auteur d'une écriture (EX-032).

Un registre déclare dans son en-tête YAML son nom, son seul rédacteur, sa cadence de
relecture et ses lecteurs (docs/INTERFACES.md, § 5). Un livrable n'a besoin que de
`redacteur`. Le rédacteur est un nom de profil Hermes : même syntaxe que les identifiants de
profil de la v0.22.5 (`hermes_constants.py:395`, `PROFILE_ID_RE`), `default` compris.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

from . import reglages as R
from . import resolution

# hermes_constants.py:395 : PROFILE_ID_RE = ^[a-z0-9][a-z0-9_-]{0,63}$
NOM_DE_PROFIL = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
NOM_DE_REGISTRE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
DELIMITEUR = "---"
# Variables où Hermes épingle le profil d'un processus (hermes_cli/profiles.py:2053-2070 ;
# le répartiteur du Kanban pose HERMES_PROFILE, hermes_cli/kanban_db_dispatch.py:2852-2855).
VARIABLES_PROFIL = ("HERMES_PROFILE_NAME", "HERMES_PROFILE")


class EnteteIllisible(ValueError):
    """L'en-tête YAML existe mais ne se lit pas comme une table."""


def bloc_entete(contenu: str) -> str | None:
    """Le texte entre la première ligne `---` et la suivante, ou None sans en-tête."""
    lignes = contenu.splitlines()
    if not lignes or lignes[0].rstrip() != DELIMITEUR:
        return None
    for i, ligne in enumerate(lignes[1:], start=1):
        if ligne.rstrip() == DELIMITEUR:
            return "\n".join(lignes[1:i])
    return None


def extraire_entete(contenu: str) -> dict[str, Any] | None:
    """L'en-tête YAML en tête du fichier ; None s'il n'y en a pas ; lève s'il est illisible."""
    bloc = bloc_entete(contenu)
    if bloc is None:
        return None
    try:
        donnees = yaml.safe_load(bloc)
    except yaml.YAMLError as e:
        raise EnteteIllisible(f"en-tête YAML illisible : {e}") from e
    if not isinstance(donnees, dict):
        raise EnteteIllisible("en-tête YAML illisible : une table de clés est attendue")
    return donnees


def corps(contenu: str) -> str:
    """Le texte qui suit l'en-tête (tout le texte s'il n'y en a pas)."""
    lignes = contenu.splitlines(keepends=True)
    if bloc_entete(contenu) is None:
        return contenu
    fin = next(
        i for i, ligne in enumerate(lignes[1:], start=1) if ligne.rstrip() == DELIMITEUR
    )
    return "".join(lignes[fin + 1 :])


def _manques_redacteur(entete: dict[str, Any]) -> list[str]:
    redacteur = entete.get("redacteur")
    if redacteur in (None, ""):
        return [
            "redacteur : absent (le seul profil autorisé à écrire doit être déclaré)"
        ]
    if not isinstance(redacteur, str):
        return [
            f"redacteur : un seul rédacteur, un nom de profil (reçu : {redacteur!r})"
        ]
    if not NOM_DE_PROFIL.match(redacteur):
        return [
            f"redacteur : « {redacteur} » n'a pas la forme d'un nom de profil Hermes"
        ]
    return []


def _manques_registre(entete: dict[str, Any], reglages: dict | None) -> list[str]:
    manques = []
    nom = entete.get("registre")
    if not isinstance(nom, str) or not NOM_DE_REGISTRE.match(nom):
        manques.append(
            f"registre : nom court attendu, minuscules et tirets (reçu : {nom!r})"
        )
    relectures = R.lire(reglages, "registres.relectures")
    if entete.get("relecture") not in relectures:
        permis = ", ".join(relectures)
        manques.append(
            f"relecture : une valeur parmi {permis} (reçu : {entete.get('relecture')!r})"
        )
    lecteurs = entete.get("lecteurs")
    if (
        not isinstance(lecteurs, list)
        or not lecteurs
        or not all(isinstance(x, str) and x for x in lecteurs)
    ):
        manques.append(
            f"lecteurs : une liste de profils, ou [tous] (reçu : {lecteurs!r})"
        )
    return manques


def manques_entete(entete: dict[str, Any] | None, reglages: dict | None) -> list[str]:
    """Ce qui manque à un en-tête : `redacteur` toujours, le reste pour un registre."""
    if entete is None:
        return ["aucun en-tête YAML : le rédacteur doit être déclaré dans le fichier"]
    manques = _manques_redacteur(entete)
    if "registre" in entete:
        manques += _manques_registre(entete, reglages)
    return manques


def manques_auteur(entete: dict[str, Any], auteur: str) -> list[str]:
    """Refus si l'auteur n'est pas le rédacteur déclaré."""
    redacteur = entete.get("redacteur")
    if auteur == redacteur:
        return []
    return [f"auteur : « {auteur} » n'est pas le rédacteur déclaré « {redacteur} »"]


def refus_du_redacteur(chemin: str | os.PathLike, auteur: str) -> list[str]:
    """Pour un crochet `pre_tool_call` (vague 2) sur `write_file` ou `patch` : refus si le
    fichier en place déclare un autre rédacteur que `auteur`. Un fichier absent ou sans
    rédacteur déclaré n'est pas un registre : rien à refuser ici. Un en-tête illisible est
    refusé (on ne sait plus qui écrit). Le fichier est lu au chemin que Hermes résout
    (resolution.py, W3b) : `a/absent/../registre.md` est `a/registre.md`."""
    chemin = resolution.plein(chemin)
    try:
        contenu = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    try:
        entete = extraire_entete(contenu)
    except EnteteIllisible as e:
        return [f"{chemin} : {e}"]
    if not entete or not entete.get("redacteur"):
        return []
    return [f"{chemin} : {m}" for m in manques_auteur(entete, auteur)]


def profil_depuis_home(home: str | None, racine: Path) -> str | None:
    """`default` pour la racine de Hermes, `<nom>` pour `<racine>/profiles/<nom>`, sinon None.

    Même règle que `get_active_profile_name` (hermes_cli/profiles.py:2036-2050).
    """
    if not home:
        return None
    chemin = Path(os.path.expanduser(home)).resolve()
    racine = Path(os.path.expanduser(str(racine))).resolve()
    if chemin == racine:
        return "default"
    if chemin.parent == racine / "profiles" and NOM_DE_PROFIL.match(chemin.name):
        return chemin.name
    return None


def profil_courant(environ: Mapping[str, str], racine: Path) -> str | None:
    """Le profil Hermes pour lequel tourne ce processus, ou None hors de Hermes.

    HERMES_HOME d'abord : l'outil terminal y reporte le profil servi (tools/environments/
    local.py:232-238), alors que les épingles d'environnement restent celles du profil qui a
    lancé la passerelle (hermes_cli/profiles.py:2058-2060).
    """
    trouve = profil_depuis_home(environ.get("HERMES_HOME"), racine)
    if trouve:
        return trouve
    for nom in VARIABLES_PROFIL:
        valeur = (environ.get(nom) or "").strip()
        if valeur:
            return valeur
    return None


def _registres_du_chemin(chemin: Path) -> Iterable[Path]:
    if chemin.is_dir():
        return sorted(p for p in chemin.rglob("*.md") if ".git" not in p.parts)
    return [chemin]


def _entete_du_fichier(fichier: Path, explicite: bool) -> tuple[dict | None, list[str]]:
    try:
        entete = extraire_entete(fichier.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, EnteteIllisible) as e:
        return None, [f"{fichier} : {e}"]
    if entete is None or "registre" not in entete:
        return None, [
            f"{fichier} : pas un registre (clé « registre » absente)"
        ] if explicite else []
    return entete, []


def verifier_chemins(chemins: Iterable[Path], reglages: dict | None) -> list[str]:
    """Contrôle l'en-tête de chaque registre et l'unicité de leurs noms.

    Un dossier est parcouru : seuls les fichiers dont l'en-tête porte `registre` comptent.
    Un fichier nommé explicitement doit être un registre.
    """
    manques: list[str] = []
    vus: dict[str, Path] = {}
    for chemin in chemins:
        chemin = Path(chemin)
        for fichier in _registres_du_chemin(chemin):
            entete, refus = _entete_du_fichier(fichier, explicite=fichier == chemin)
            manques += refus
            if entete is None:
                continue
            manques += [f"{fichier} : {m}" for m in manques_entete(entete, reglages)]
            nom = entete.get("registre")
            if isinstance(nom, str) and nom in vus:
                manques.append(
                    f"{fichier} : registre « {nom} » en double (déjà dans {vus[nom]})"
                )
            elif isinstance(nom, str):
                vus[nom] = fichier
    return manques

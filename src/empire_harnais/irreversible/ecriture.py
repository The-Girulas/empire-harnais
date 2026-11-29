"""Le crochet d'écriture de l'orchestrateur (J3, paquet C2) : une zone permise.

Décision du Monarque du 16/11, « Les petites tâches d'Amadeus et de la Forge » ([source privée] ;
[source privée]) : Amadeus fait elle-même ce qui ne s'exécute pas, et écrit dans une
zone permise (ses notes, le vault du Monarque, des brouillons) ; la Forge exécute. Pour ce crochet,
elle remplace la lettre du choix 6 de la C3 de J2 (« ses registres », [source privée]). Hermes
n'a aucun réglage natif pour borner l'écriture par dossier : ce crochet la borne.

Dans le profil orchestrateur (`profils.orchestrateur`), `write_file` et `patch` ne passent que si
chaque chemin écrit, sous chaque forme que Hermes peut écrire, est sous un dossier de la zone
(`irreversible.zone_ecriture`, lue à chaque appel ; vide ou absente des réglages, rien ne passe).
Restent toujours refusés, même dans la zone :
1. le registre personnel (`chemins.personnel`) et la partie cachée du banc (`chemins.banc_cache`) ;
2. la racine de Hermes (`chemins.hermes`) : sa config et ses profils ;
3. le dossier des autorisations du garde (`garde.dossier_autorisations`) ;
4. un registre déjà ancré : sous une racine de l'ancrage (`registres.ecriture_ancree.racines`,
   registres/ancrage.py), un fichier en place dont l'en-tête déclare un rédacteur ou un registre,
   ou dont l'en-tête est illisible. Seule l'écriture ancrée y écrit (registres/ancre.py) ;
5. un dépôt de projet : un `.git` (dossier ou fichier) dans un dossier placé entre celui de la
   zone et le fichier écrit. Le dossier de la zone peut lui-même être un dépôt, comme le vault ;
6. un nom caché (qui commence par un point) entre le dossier de la zone et le fichier écrit, ce
   nom compris : `.git`, `.obsidian`, `.stignore`. Y écrire, c'est exécuter par procuration.
Les dossiers interdits se comparent comme le volume (chemins.py) : le doute refuse. L'appartenance
à la zone aussi : le doute ne permet pas. Tout refus nomme le chemin et la zone, et dit de créer la
carte par `kanban_create`. Les skills et la mémoire restent à elle : ce ne sont pas ces outils.
Les autres profils ne sont pas jugés ici. La porte du rédacteur (portes/fichiers.py) reste
branchée pour tout profil : ce crochet ne la double pas.

Formes de Hermes v0.22.5 (tools/file_tools.py:1176-1262, 960-981, 1316-1365) : `write_file` a
`path` ; `patch` a `path` en mode remplacement et, en mode `patch`, un texte V4A dont les en-têtes
nomment chaque fichier (Update, Add, Delete, Move a -> b), lus par Hermes ligne à ligne
(`_V4A_SINGLE_HEADER_RE`, `_V4A_MOVE_HEADER_RE`, tools/file_tools.py:151-152). `path` est pris tel
quel, un en-tête sans ses blancs. Delete et Move sont refusés, même dans la zone.

Le chemin se juge tel que Hermes l'écrira (registres/resolution.py) : liens et `..` résolus, `~`
développé par la maison du processus et par celle de Hermes (`get_subprocess_home`,
hermes_constants.py:775-798 ; `_expand_tilde`, tools/file_tools_paths.py:32-49) ; le refus d'une
forme suffit. L'entrée d'un lien en dernier nom se juge sous la zone là où est le lien ; le chemin
plein, là où il mène. Un chemin relatif est refusé par prudence : Hermes l'ancre sur le dossier
où le terminal de la séance s'est arrêté (portes/fichiers.py).
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.flux import reglages as rg
from empire_harnais.irreversible import autorisations
from empire_harnais.portes.crochet import SourceReglages
from empire_harnais.registres import ancrage, resolution
from empire_harnais.registres.redacteur import EnteteIllisible, profil_courant

logger = logging.getLogger(__name__)

OUTILS = frozenset({"write_file", "patch"})
# Les en-têtes V4A, lus comme Hermes les lit (tools/file_tools.py:151-152).
EN_TETE_V4A = re.compile(r"^\*\*\*\s*(Update|Add|Delete)\s+File:\s*(.+)$", re.MULTILINE)
DEPLACEMENT_V4A = re.compile(
    r"^\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+)$", re.MULTILINE
)
CLE_ZONE = "irreversible.zone_ecriture"
CLE_AUTORISATIONS = "garde.dossier_autorisations"
NOM_AUTORISATIONS = "le dossier des autorisations du garde"
# Les dossiers toujours refusés, même dans la zone, et leur nom dans le refus. Leur défaut est
# celui du socle (config.SOCLE).
INTERDITS = (
    ("chemins.personnel", "le registre personnel"),
    ("chemins.banc_cache", "la partie cachée du banc"),
    ("chemins.hermes", "la racine de Hermes"),
)
CONSIGNE = (
    "Dans le profil orchestrateur, write_file et patch ne passent que dans ta zone permise : "
    "{zone}. Jamais dans le registre personnel, la partie cachée du banc, la racine de Hermes, "
    "les autorisations du garde, un registre déjà ancré, un dépôt de projet ni sous un nom "
    "caché. Un travail de production ne se fait pas ici : crée la carte par kanban_create, "
    "assignée au général du domaine."
)
ZONE_VIDE = "aucun dossier (la zone est vide, rien ne passe)"


class Illisible(ValueError):
    """Des arguments d'où aucun chemin écrit ne se lit."""


def _bloc(message: str) -> dict[str, str]:
    return {"action": "block", "message": message}


def _chemin_brut(valeur: Any, *, vide_permis: bool) -> str | None:
    """`path` tel que Hermes le prend : None s'il est absent (ou vide, quand Hermes l'ignore) ;
    lève `Illisible` s'il n'est pas une chaîne lisible."""
    if valeur is None or (vide_permis and valeur == ""):
        return None
    if not isinstance(valeur, str) or not valeur.strip():
        raise Illisible(f"path illisible : {valeur!r}")
    return valeur


def chemins_ecrits(outil: str, args: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(chemins écrits, refus d'office) : `path`, puis les en-têtes V4A Update et Add ; Delete
    et Move vont aux refus d'office. Lève `Illisible` sans aucun chemin lisible."""
    ecrits: list[str] = []
    refus: list[str] = []
    brut = _chemin_brut(args.get("path"), vide_permis=outil == "patch")
    if brut is not None:
        ecrits.append(brut)
    texte = args.get("patch") if outil == "patch" else None
    if texte is not None and not isinstance(texte, str):
        raise Illisible(f"patch illisible : {type(texte).__name__}")
    for sorte, chemin in EN_TETE_V4A.findall(texte or ""):
        if sorte == "Delete":
            refus.append(
                f"{chemin.strip()} : effacer un fichier t'est refusé, même dans ta zone"
            )
        else:
            ecrits.append(chemin.strip())
    for source, cible in DEPLACEMENT_V4A.findall(texte or ""):
        refus.append(
            f"{source.strip()} -> {cible.strip()} : déplacer un fichier t'est refusé, "
            "même dans ta zone"
        )
    if not ecrits and not refus:
        raise Illisible("aucun chemin écrit")
    return list(dict.fromkeys(ecrits)), refus


# ---------------------------------------------------------------- les bornes, lues à chaque appel


def _dossier_absolu(texte: str) -> bool:
    """Absolu, ou `~` seul, ou `~/` puis la suite : la forme que le schéma admet."""
    return texte == "~" or texte.startswith(("~/", "/"))


def zone_permise(reglages: dict[str, Any]) -> tuple[str, ...]:
    """Les dossiers de `irreversible.zone_ecriture`, tels qu'écrits. Absente (des réglages jamais
    validés) ou d'une autre forme : aucun dossier. Un dossier relatif ou vide, que le schéma
    refuse, est écarté ici aussi : le doute ne permet pas."""
    brut = config.valeur(reglages, CLE_ZONE, None)
    if not isinstance(brut, list):
        return ()
    return tuple(d for d in brut if isinstance(d, str) and _dossier_absolu(d))


def _dossier(reglages: dict[str, Any], cle: str) -> Path:
    """Une clé de chemin des réglages, sinon sa valeur du socle ; `~` par la maison du processus."""
    brut = config.valeur(reglages, cle, None) or config.du_socle(cle)
    return Path(os.path.expanduser(str(brut)))


def interdits(reglages: dict[str, Any]) -> tuple[tuple[Path, str], ...]:
    """Les dossiers toujours refusés, même dans la zone, chacun avec son nom. Le dossier des
    autorisations du garde y est sous ses deux formes : réglée, et telle que le garde la résout
    (irreversible/autorisations.py)."""
    vus = [(_dossier(reglages, cle), nom) for cle, nom in INTERDITS]
    regle = config.valeur(reglages, CLE_AUTORISATIONS, None)
    if regle:
        vus.append((Path(os.path.expanduser(str(regle))), NOM_AUTORISATIONS))
    vus.append((autorisations.dossier(reglages), NOM_AUTORISATIONS))
    return tuple(dict.fromkeys(vus))


@dataclass(frozen=True)
class Bornes:
    """Ce qui borne l'écriture de l'orchestrateur : la zone (ses dossiers tels qu'écrits), les
    dossiers toujours refusés, et les racines de l'ancrage."""

    zone: tuple[str, ...]
    interdits: tuple[tuple[Path, str], ...]
    racines: tuple[Path, ...]

    @classmethod
    def lire(cls, reglages: dict[str, Any]) -> Bornes:
        return cls(
            zone_permise(reglages),
            interdits(reglages),
            tuple(ancrage.racines(reglages)),
        )


# ---------------------------------------------------------------- le jugement d'une forme


def _maisons() -> list[str]:
    """Les maisons où Hermes peut développer `~` : la sienne pour le profil quand elle se lit
    (`get_subprocess_home`, tools/file_tools_paths.py:32-49), la seule du processus sinon."""
    try:
        from hermes_constants import get_subprocess_home

        maison = get_subprocess_home()
    except Exception:
        maison = None
    return [maison] if isinstance(maison, str) and maison else []


def formes(brut: str, task_id: str | None) -> tuple[Path, ...]:
    """Chaque forme du chemin que Hermes peut écrire : celles de `Resolveur` (les fonctions de
    Hermes quand elles se lisent, puis les nôtres), et `~` développé par la maison de Hermes."""
    vues = list(resolution.Resolveur(task_id=task_id).formes(brut))
    if brut == "~" or brut.startswith("~/"):
        for maison in _maisons():
            vues += resolution.formes(os.path.join(maison, brut[2:]))
    return tuple(dict.fromkeys(vues))


def registre_ancre(chemin: Path, racines: tuple[Path, ...]) -> str | None:
    """Pourquoi `chemin` (une forme résolue) est un registre déjà ancré, ou None : sous une
    racine de l'ancrage, un fichier en place dont l'en-tête déclare un rédacteur ou un registre
    (`ancrage.declare`), ou dont l'en-tête ou le texte ne se lit pas. Un fichier absent n'est pas
    jugé ici : la porte du rédacteur juge ce qu'un fichier neuf déclare."""
    if not any(chemins.sous(chemin, r, si_doute=True) for r in racines):
        return None
    try:
        contenu = chemin.read_text(encoding="utf-8")
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return None
    except (OSError, UnicodeDecodeError) as e:
        return (
            f"fichier illisible sous une racine de l'ancrage ({type(e).__name__}), "
            "refusé par prudence"
        )
    try:
        redacteur = ancrage.declare(contenu)
    except EnteteIllisible:
        return (
            "en-tête illisible sous une racine de l'ancrage : on ne sait plus qui écrit"
        )
    if redacteur is None:
        return None
    return f"registre déjà ancré (rédacteur « {redacteur} ») : seule l'écriture ancrée y écrit"


def _porte_un_depot(dossier: Path) -> bool:
    """Vrai si `dossier` porte un `.git` (dossier, fichier ou lien) ; illisible : vrai, le doute
    refuse."""
    try:
        os.lstat(dossier / ".git")
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return True


def noms_sous_la_zone(chemin: Path, dossier: str) -> tuple[str, ...] | None:
    """Les noms de la forme `chemin` sous le dossier de la zone `dossier`, ou None si elle n'y
    est pas. Son dossier se compare sur le volume réel (`chemins.relatif`, liens et `..`
    résolus) ; son dernier nom est gardé, jamais suivi. Les noms se lisent ainsi dans `chemin`
    même, dont `manque_sous_la_zone` prend les parents : l'entrée d'un lien en dernier nom se
    juge là où est le lien, le chemin plein là où il mène. Le dossier de la zone n'est pas sous
    lui-même : y écrire un fichier, c'est écrire dans son parent. Des noms qui ne finissent pas
    le dossier de `chemin` : None, le doute ne permet pas."""
    if not chemin.name:
        return None
    dessus = chemins.relatif(chemin.parent, dossier, si_doute=False)
    if dessus is None:
        return None
    parents = chemin.parent.parts
    if parents[len(parents) - len(dessus) :] != dessus:
        return None
    return (*dessus, chemin.name)


def manque_sous_la_zone(chemin: Path, parties: tuple[str, ...]) -> str | None:
    """Pourquoi `chemin`, placé sous un dossier de la zone par `parties` (ses noms sous ce
    dossier, lus dans `chemin` même par `noms_sous_la_zone`), n'y passe pas, ou None : un nom
    caché, ou un dépôt de projet dans un dossier entre celui de la zone (exclu) et le fichier."""
    cache = next((nom for nom in parties if nom.startswith(".")), None)
    if cache is not None:
        return (
            f"nom caché « {cache} » : y écrire lancerait du code ou changerait ce qui se "
            "synchronise"
        )
    for i in range(len(parties) - 1):
        if _porte_un_depot(chemin.parents[i]):
            return f"dépôt de projet ({chemin.parents[i]}) : son code se confie par une carte"
    return None


def raison(chemin: Path, bornes: Bornes) -> str | None:
    """Pourquoi l'orchestrateur n'écrit pas la forme résolue `chemin`, ou None. Elle passe sous
    un seul dossier de la zone qui l'admet : un dépôt nommé lui-même dans la zone y est permis."""
    for dossier, nom in bornes.interdits:
        if chemins.sous(chemin, dossier, si_doute=True):
            return f"{nom} ({dossier}), toujours refusé"
    ancre = registre_ancre(chemin, bornes.racines)
    if ancre:
        return ancre
    manques = []
    for dossier in bornes.zone:
        parties = noms_sous_la_zone(chemin, dossier)
        if parties is None:
            continue
        manque = manque_sous_la_zone(chemin, parties)
        if manque is None:
            return None
        manques.append(manque)
    return manques[0] if manques else "hors de ta zone permise"


def _manques(brut: str, bornes: Bornes, task_id: str | None) -> list[str]:
    if resolution.est_relatif(brut):
        return [f"{brut} : chemin relatif refusé par prudence, écris le chemin absolu"]
    manques = []
    for chemin in formes(brut, task_id):
        pourquoi = raison(chemin, bornes)
        if pourquoi:
            manques.append(f"{brut} : {pourquoi} ({chemin})")
    return manques


def juger(
    outil: str,
    args: Any,
    *,
    profil: str,
    reglages: dict[str, Any],
    task_id: str | None = None,
) -> dict[str, str] | None:
    """None si l'appel passe ; sinon `{"action": "block", "message"}`, qui nomme chaque chemin
    refusé et les dossiers de la zone, et dit de créer la carte par `kanban_create`. Seuls
    `write_file` et `patch` du profil orchestrateur sont jugés. `task_id` : celui de la charge
    du crochet, qui laisse `Resolveur` lire la base de Hermes."""
    if outil not in OUTILS:
        return None
    cle = "profils.orchestrateur"  # N01 : lu par sa clé, son défaut au socle
    if profil != str(config.valeur(reglages, cle, config.du_socle(cle))):
        return None
    bornes = Bornes.lire(reglages)
    consigne = CONSIGNE.format(zone=", ".join(bornes.zone) or ZONE_VIDE)
    try:
        ecrits, manques = chemins_ecrits(outil, args if isinstance(args, dict) else {})
    except Illisible as e:
        return _bloc(f"Écriture refusée par prudence : {outil}, {e}. {consigne}")
    for brut in ecrits:
        manques += _manques(brut, bornes, task_id)
    if not manques:
        return None
    lignes = "\n".join(f"- {m}" for m in dict.fromkeys(manques))
    return _bloc(f"Écriture refusée : {outil} ne passe pas.\n{lignes}\n{consigne}")


def profil_de_l_appel(
    reglages: dict[str, Any], ctx: Any = None, environ: Mapping[str, str] | None = None
) -> str | None:
    """Le profil pour lequel tourne l'appel : celui que nomme Hermes
    (`current_profile_name`, hermes_cli/profiles.py:2053-2071, l'auteur qu'il inscrit) ; hors
    de Hermes, HERMES_HOME puis les épingles (`registres.redacteur.profil_courant`), puis le
    `profile_name` du contexte. None si rien ne le nomme."""
    try:
        from hermes_cli.profiles import current_profile_name
    except ImportError:
        current_profile_name = None
    if current_profile_name is not None:
        try:
            nom = current_profile_name(None)
        except Exception:
            nom = None
        return nom.strip() if isinstance(nom, str) and nom.strip() else None
    environ = os.environ if environ is None else environ
    nom = profil_courant(environ, rg.dossier_hermes(reglages))
    if not nom:
        nom = getattr(ctx, "profile_name", None)
    return nom.strip() if isinstance(nom, str) and nom.strip() else None


class Crochet:
    """Le rappel `pre_tool_call` du crochet d'écriture (le plugin `empire`). Réglages illisibles
    ou profil illisible : `write_file` et `patch` sont refusés par prudence, comme la porte du
    rédacteur les refuse alors (portes/crochet.py, `_panne_reglages`)."""

    def __init__(self, chemin_config: str | None, ctx: Any = None):
        self.source = SourceReglages(chemin_config)
        self.ctx = ctx

    def pre_tool_call(
        self, tool_name: str = "", args: Any = None, task_id: Any = None, **_charge: Any
    ) -> dict | None:
        outil = str(tool_name or "")
        if outil not in OUTILS:
            return None
        tache = task_id if isinstance(task_id, str) else None
        try:
            reglages = self.source()
            profil = profil_de_l_appel(reglages, self.ctx)
            if profil is None:
                return _bloc(
                    f"Écriture refusée par prudence : le profil de l'appel est illisible, "
                    f"{outil} ne se juge pas. Prévenir le pilote."
                )
            return juger(outil, args, profil=profil, reglages=reglages, task_id=tache)
        except Exception as e:  # réglages illisibles ou crochet en panne : prudence
            logger.error("écriture : %s non jugé (%s : %s)", outil, type(e).__name__, e)
            return _bloc(
                f"Écriture refusée par prudence : le crochet d'écriture n'a pas pu juger "
                f"{outil} ({type(e).__name__} : {str(e)[:200]}). Prévenir le pilote."
            )

"""La porte de lecture (J3, paquet C12) : les zones fermées aux généraux (R20).

R20, mot pour mot : « Le registre personnel et la partie cachée du banc ne sont pas lisibles par
les généraux ». Hermes n'a aucun refus de lecture réglable par dossier : sa liste est figée
(agent/file_safety.py:343-415) et sa propre doc la dit « not a security boundary »
(file_safety.py:340). Le terminal Docker est impossible dans B3 (correction-b3.md, K4) : cette
porte du plugin `empire`, au `pre_tool_call`, tient R20 pour les outils qui prennent un chemin.

Qui est un général : tout profil sauf `profils.orchestrateur` et `profils.controleur`, lus dans
les réglages par leur nom exact. Le doute vaut dedans : un clone d'essai (`default-essai`), un
nom inconnu, un profil que rien ne nomme sont des généraux. Le profil se lit comme le crochet
d'écriture le lit (`irreversible.ecriture.profil_de_l_appel` : Hermes, puis HERMES_HOME, les
épingles, puis le contexte du plugin).

Pourquoi ce module ne tire pas `irreversible` : le harnais réduit des essais dans le vrai Hermes
(tests/portes/test_hermes_reel.py, `copier_harnais_reduit`) copie `portes` et ce qu'il importe,
de proche en proche. Importer `irreversible.ecriture` ici y tirerait l'irréversible,
l'observateur et leurs voisins, et changerait les crochets que cet essai éprouve. La lecture du
profil, les noms des zones, les en-têtes V4A et les formes d'un chemin sont donc repris de
`irreversible.ecriture`, sur les mêmes fonctions du harnais (`registres`, `flux`) ;
tests/portes/test_c12_soldat_reprises.py les compare à l'original.

Les zones : `chemins.personnel` (« le registre personnel ») et `chemins.banc_cache` (« la partie
cachée du banc », ce que le module banc nomme caché, banc/cli.py:71), `~` développé, présentes
ou non sur le disque. Réglages illisibles à l'appel : les défauts du socle, fermés (zones du
socle, seule exemptée l'orchestratrice du socle, `default`).

Les outils à chemin de Hermes v0.22.5 (tools/) : `read_file`, `search_files` (`.` par défaut),
`write_file`, `patch` (`path` et chaque en-tête V4A), `vision_analyze`, `video_analyze`,
`image_generate` et `video_generate` (`image_url`, `reference_image_urls`), `text_to_speech`
(`output_path`), `yb_send_dm` (`media_files[].path`), `desktop_project` (`path`),
`cronjob_manage` (`workdir`). Un préfixe `file://`, en toute casse, est un chemin local
(tools/image_source.py:66-74). Tout autre outil : chaque chaîne de ses arguments, à toute
profondeur, qui commence par `/`, `~` ou `file://`. Un texte qui nomme une zone au milieu d'une
phrase n'est pas un chemin.

La résolution : le chemin se juge tel que Hermes le lira, sous chaque forme (comme
`irreversible.ecriture.formes` : liens et `..` résolus, `~` par la maison du processus et par
celle du profil ; l'entrée d'un lien en dernier nom se juge là où est le lien). Un chemin relatif
s'ancre sur la base de la séance par les fonctions de Hermes (`registres.resolution.Resolveur`) ;
si elle ne se lit pas, il est refusé au général par prudence. Les médias (vision, vidéo, image)
lisent aussi un chemin relatif depuis le dossier du processus (image_source.py:75-76) : cette
forme est jugée en plus. La comparaison suit le volume (`chemins.sous`, `si_doute=True`). Une
recherche (`search_files`) dont la racine englobe une zone est refusée : elle la parcourrait.
Un autre outil qui nomme un ancêtre d'une zone (le `workdir` du terminal à la maison, par
exemple) n'est pas refusé pour autant : la porte ne juge pas le terminal (K4, jusqu'à B4).

La porte ne lève jamais et n'ouvre aucun fichier d'une zone ; son refus nomme l'outil et la zone,
et le chemin tel que l'agent l'a écrit, jamais un contenu ni la cible d'un lien.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.flux import reglages as rg
from empire_harnais.portes.crochet import SourceReglages
from empire_harnais.registres import resolution
from empire_harnais.registres.redacteur import profil_courant

logger = logging.getLogger(__name__)

# Les noms des zones dans un refus : ceux de `irreversible.ecriture.INTERDITS`.
NOMS = {
    "chemins.personnel": "le registre personnel",
    "chemins.banc_cache": "la partie cachée du banc",
}
# Les en-têtes V4A, lus comme Hermes les lit (tools/file_tools.py:151-152) : ceux de
# `irreversible.ecriture.EN_TETE_V4A` et `DEPLACEMENT_V4A`.
EN_TETE_V4A = re.compile(r"^\*\*\*\s*(Update|Add|Delete)\s+File:\s*(.+)$", re.MULTILINE)
DEPLACEMENT_V4A = re.compile(
    r"^\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+)$", re.MULTILINE
)
CLES_ZONES = ("chemins.personnel", "chemins.banc_cache")
CLES_EXEMPTES = ("profils.orchestrateur", "profils.controleur")
# Les outils de fichiers de Hermes : un chemin relatif part de la seule base de la séance.
OUTILS_DE_FICHIERS = frozenset({"read_file", "search_files", "write_file", "patch"})
# Ceux dont le chemin peut être un dossier à parcourir : la zone sous lui est refusée.
RECHERCHES = frozenset({"search_files"})
SCHEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")  # tools/image_source.py:50
FICHIER = "file://"
PROFONDEUR = 16
LONGUEUR = 200


class Illisible(ValueError):
    """Des arguments d'où le chemin d'un outil à chemin ne se lit pas."""


# ---------------------------------------------------------------- les chemins d'un appel


def _texte(valeur: Any, cle: str) -> str:
    if not isinstance(valeur, str) or not valeur.strip() or "\x00" in valeur:
        raise Illisible(f"{cle} illisible ({type(valeur).__name__})")
    return valeur


def _local(texte: str) -> str | None:
    """Le chemin local d'une source de média, ou None pour une URL (http, data:, autre schéma)."""
    if texte.lower().startswith(FICHIER):
        return texte[len(FICHIER) :]
    if texte.startswith("data:") or SCHEMA.match(texte):
        return None
    return texte


def _media(args: dict, cle: str, *, requis: bool) -> list[str]:
    valeur = args.get(cle)
    if valeur is None or (valeur == "" and not requis):
        if requis:
            raise Illisible(f"{cle} absent")
        return []
    local = _local(_texte(valeur, cle).strip())
    return [local] if local else []


def _option(args: dict, cle: str) -> list[str]:
    valeur = args.get(cle)
    if valeur is None or valeur == "":
        return []
    return [_texte(valeur, cle)]


def _references(args: dict) -> list[str]:
    refs = args.get("reference_image_urls")
    if refs is None:
        return []
    if not isinstance(refs, list):
        raise Illisible("reference_image_urls illisible")
    vus = []
    for ref in refs:
        local = _local(_texte(ref, "reference_image_urls").strip())
        if local:
            vus.append(local)
    return vus


def _patch(args: dict) -> list[str]:
    vus = _option(args, "path")
    texte = args.get("patch")
    if texte is not None:
        texte = _texte(texte, "patch")
        vus += [c.strip() for _sorte, c in EN_TETE_V4A.findall(texte)]
        for source, cible in DEPLACEMENT_V4A.findall(texte):
            vus += [source.strip(), cible.strip()]
    if not vus:
        raise Illisible("aucun chemin")
    return vus


def _medias_yb(args: dict) -> list[str]:
    media = args.get("media_files")
    if media is None:
        return []
    if not isinstance(media, list):
        raise Illisible("media_files illisible")
    vus = []
    for item in media:
        brut = item.get("path") if isinstance(item, dict) else None
        if isinstance(item, (list, tuple)) and item:
            brut = item[0]
        vus.append(_texte(brut, "media_files"))
    return vus


def _recherche(args: dict) -> list[str]:
    valeur = args.get("path", ".")
    if valeur is None or valeur == "":
        return ["."]
    return [_texte(valeur, "path")]


def _image(args: dict) -> list[str]:
    return _media(args, "image_url", requis=False) + _references(args)


# Chaque outil à chemin de Hermes v0.22.5, et la lecture de ses chemins.
LECTEURS: dict[str, Callable[[dict], list[str]]] = {
    "read_file": lambda a: [_texte(a.get("path"), "path")],
    "write_file": lambda a: [_texte(a.get("path"), "path")],
    "search_files": _recherche,
    "patch": _patch,
    "vision_analyze": lambda a: _media(a, "image_url", requis=True),
    "video_analyze": lambda a: _media(a, "video_url", requis=True),
    "image_generate": _image,
    "video_generate": _image,
    "text_to_speech": lambda a: _option(a, "output_path"),
    "yb_send_dm": _medias_yb,
    "desktop_project": lambda a: _option(a, "path"),
    "cronjob_manage": lambda a: _option(a, "workdir"),
}
OUTILS_A_CHEMIN = frozenset(LECTEURS)


def _libres(valeur: Any, profondeur: int = 0) -> list[str]:
    """Chaque chaîne qui commence par `/`, `~` ou `file://`, à toute profondeur."""
    if profondeur > PROFONDEUR:
        return []
    if isinstance(valeur, str):
        texte = valeur.strip()
        if texte.lower().startswith(FICHIER):
            return [texte[len(FICHIER) :]]
        return [texte] if texte.startswith(("/", "~")) else []
    if isinstance(valeur, dict):
        return [c for v in valeur.values() for c in _libres(v, profondeur + 1)]
    if isinstance(valeur, (list, tuple)):
        return [c for v in valeur for c in _libres(v, profondeur + 1)]
    return []


def chemins_de_l_appel(outil: str, args: Any) -> list[str]:
    """Les chemins que l'appel nomme, tels qu'écrits. Lève `Illisible` pour un outil à chemin
    dont le chemin ne se lit pas ; un outil sans chemin rend une liste vide."""
    lecteur = LECTEURS.get(outil)
    if lecteur is None:
        return list(dict.fromkeys(_libres(args)))
    if not isinstance(args, dict):
        raise Illisible("arguments illisibles")
    return list(dict.fromkeys(lecteur(args)))


# ---------------------------------------------------------------- le jugement


def _maisons() -> list[str]:
    """La maison où Hermes développe `~` pour le profil, quand elle se lit
    (`get_subprocess_home`, tools/file_tools_paths.py:32-49)."""
    try:
        from hermes_constants import get_subprocess_home

        maison = get_subprocess_home()
    except Exception:
        maison = None
    return [maison] if isinstance(maison, str) and maison else []


def formes(brut: str, task_id: str | None) -> tuple[Path, ...]:
    """Chaque forme du chemin que Hermes peut lire, comme `irreversible.ecriture.formes` :
    celles de `Resolveur`, et `~` développé par la maison de Hermes."""
    vues = list(resolution.Resolveur(task_id=task_id).formes(brut))
    if brut == "~" or brut.startswith("~/"):
        for maison in _maisons():
            vues += resolution.formes(os.path.join(maison, brut[2:]))
    return tuple(dict.fromkeys(vues))


def profil_de_l_appel(reglages: dict[str, Any], ctx: Any = None) -> str | None:
    """Le profil de l'appel, comme `irreversible.ecriture.profil_de_l_appel` : celui que nomme
    Hermes (`current_profile_name`) ; hors de Hermes, HERMES_HOME puis les épingles
    (`registres.redacteur.profil_courant`), puis le `profile_name` du contexte."""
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
    nom = profil_courant(os.environ, rg.dossier_hermes(reglages))
    if not nom:
        nom = getattr(ctx, "profile_name", None)
    return nom.strip() if isinstance(nom, str) and nom.strip() else None


def _formes(brut: str, outil: str, task_id: str | None) -> list[Path] | None:
    """Chaque forme que Hermes peut lire ; None pour un chemin relatif dont la base de la
    séance ne se lit pas."""
    if "\x00" in brut or not brut:
        return None
    relatif = resolution.est_relatif(brut)
    if relatif and not resolution.Resolveur(task_id=task_id).lisible(brut):
        return None
    vues = list(formes(brut, task_id))
    if relatif and outil not in OUTILS_DE_FICHIERS:
        vues += resolution.formes(brut)  # les médias lisent depuis le processus
    return list(dict.fromkeys(vues))


def _dedans(forme: Path, zone: Path) -> bool:
    """La forme est la zone ou sous elle : chemin plein, ou entrée (le dernier nom non suivi)."""
    if chemins.sous(forme, zone, si_doute=True):
        return True
    return bool(forme.name) and chemins.sous(forme.parent, zone, si_doute=True)


def _bloc(message: str) -> dict[str, str]:
    return {"action": "block", "message": message}


def _ecrit(brut: str) -> str:
    return brut if len(brut) <= LONGUEUR else brut[:LONGUEUR] + "..."


def _refus_zone(outil: str, brut: str, nom: str, englobe: bool) -> dict[str, str]:
    verbe = "parcourrait" if englobe else "vise"
    return _bloc(
        f"Lecture refusée : {outil} sur « {_ecrit(brut)} » {verbe} {nom}, fermé aux "
        "généraux (R20). Ce dossier n'est lisible que par l'orchestratrice et le Contrôleur."
    )


def _refus_prudence(outil: str, pourquoi: str) -> dict[str, str]:
    return _bloc(
        f"Lecture refusée par prudence : {outil}, {pourquoi} ; le doute vaut dedans pour le "
        "registre personnel et la partie cachée du banc (R20). Écris un chemin absolu lisible."
    )


def juger(
    outil: str,
    args: Any,
    *,
    zones: tuple[tuple[Path, str], ...],
    task_id: str | None = None,
) -> dict[str, str] | None:
    """Le jugement pour un général : None si l'appel passe, sinon le refus."""
    try:
        bruts = chemins_de_l_appel(outil, args)
    except Illisible as e:
        return _refus_prudence(outil, f"chemin illisible : {e}")
    englobant = outil in RECHERCHES
    for brut in bruts:
        formes = _formes(brut, outil, task_id)
        if formes is None:
            return _refus_prudence(
                outil,
                f"« {_ecrit(brut)} » est relatif et la base de la séance ne se lit pas",
            )
        for zone, nom in zones:
            for forme in formes:
                if _dedans(forme, zone):
                    return _refus_zone(outil, brut, nom, englobe=False)
                if englobant and chemins.sous(zone, forme, si_doute=True):
                    return _refus_zone(outil, brut, nom, englobe=True)
    return None


# ---------------------------------------------------------------- les réglages


def zones(reglages: dict[str, Any]) -> tuple[tuple[Path, str], ...]:
    """Les deux zones des réglages (sinon du socle), `~` développé par la maison du processus."""
    vues = []
    for cle in CLES_ZONES:
        brut = config.valeur(reglages, cle, None)
        if not isinstance(brut, str) or not brut.strip():
            brut = config.du_socle(cle)
        vues.append((Path(os.path.expanduser(brut)), NOMS[cle]))
    return tuple(vues)


def exemptes(reglages: dict[str, Any]) -> frozenset[str]:
    """Les profils que la porte ne juge pas : l'orchestratrice et le Contrôleur des réglages."""
    vus = set()
    for cle in CLES_EXEMPTES:
        nom = config.valeur(reglages, cle, None)
        if isinstance(nom, str) and nom.strip():
            vus.add(nom.strip())
    return frozenset(vus)


def du_socle() -> tuple[tuple[tuple[Path, str], ...], frozenset[str]]:
    """Les défauts du socle, fermés : ses zones, et sa seule orchestratrice."""
    return zones({}), frozenset({config.du_socle("profils.orchestrateur")})


class Crochet:
    """Le rappel `pre_tool_call` de la porte de lecture (le plugin `empire`, septième crochet).
    Ses réglages se relisent à chaque appel ; illisibles, les défauts du socle, fermés."""

    def __init__(self, chemin_config: str | None, ctx: Any = None):
        self.source = SourceReglages(chemin_config)
        self.ctx = ctx

    def _regles(self) -> tuple[dict, tuple[tuple[Path, str], ...], frozenset[str]]:
        try:
            reglages = self.source()
            return reglages, zones(reglages), exemptes(reglages)
        except Exception as e:  # réglages illisibles : le socle, fermé
            logger.error(
                "zones : réglages illisibles, socle fermé (%s)", type(e).__name__
            )
            return {}, *du_socle()

    def pre_tool_call(
        self, tool_name: str = "", args: Any = None, task_id: Any = None, **_charge: Any
    ) -> dict | None:
        outil = str(tool_name or "")
        tache = task_id if isinstance(task_id, str) else None
        try:
            reglages, ses_zones, ses_exemptes = self._regles()
            try:
                profil = profil_de_l_appel(reglages, self.ctx)
            except Exception:  # profil illisible : un général
                profil = None
            if profil is not None and profil in ses_exemptes:
                return None
            return juger(outil, args, zones=ses_zones, task_id=tache)
        except Exception as e:  # la porte ne lève jamais
            logger.error("zones : %s non jugé (%s)", outil, type(e).__name__)
            return self._apres_panne(outil, args)

    @staticmethod
    def _apres_panne(outil: str, args: Any) -> dict | None:
        try:
            if outil not in OUTILS_A_CHEMIN and not _libres(args):
                return None
        except Exception:
            pass
        return _refus_prudence(outil, "la porte de lecture n'a pas pu juger cet appel")

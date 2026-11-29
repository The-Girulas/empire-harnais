"""Le diagnostic branché à chaque écriture (J3, C11 ; R74).

Le plugin `empire` enregistre les deux rappels d'une même instance de `Crochet` :
`pre_tool_call` lit le contenu d'avant des fichiers que `write_file` ou `patch` va écrire ;
`transform_tool_result` joint le texte de `formater` au résultat de l'outil, sous la clé
`diagnostics_empire`, comme Hermes range ses propres diagnostics sous `lsp_diagnostics`
(tools/file_operations_common.py:50-53). Doc : `docs/diagnostics.md`, « Le branchement à
chaque écriture ».

Ce que fixe Hermes v0.22.5 :
- un rappel `pre_tool_call` qui lève ou qui tarde refuse l'outil
  (hermes_cli/plugins_dispatch.py:277, 290-293) : celui-ci rend toujours None et ne lève
  jamais. Le diagnostic est un avis joint, jamais un refus ;
- un rappel `transform_tool_result` qui lève ou qui tarde est sauté, le premier texte rendu
  remplace le résultat (model_tools.py:849-866 ; plugins_dispatch.py:256-294). Il ne part que
  si l'outil a tourné (model_tools.py:942-960) : un appel refusé par un autre crochet laisse
  son contenu d'avant en attente, d'où la borne ATTENTE_MAX ;
- les deux rappels d'un appel portent le même `session_id` et le même `tool_call_id`
  (model_tools.py:643-653) ; ils tournent sur des fils (plugins_dispatch.py:382), d'où le
  verrou de l'attente.

Aucune URL n'est sondée : le rappel est borné par un délai, et une sonde lente ferait perdre
tous les avis de l'écriture. Le crochet n'écrit rien : ni fichier, ni dossier, ni ligne au
flux. Il n'ouvre jamais un fichier sous `chemins.hermes`, ni avant l'écriture ni après : un tel
fichier n'est pas jugé (intégration de J3, controleur-c11.json, mineure 1).
"""

from __future__ import annotations

import io
import json
import logging
import os
import stat
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.irreversible.ecriture import EN_TETE_V4A, profil_de_l_appel
from empire_harnais.portes.crochet import SourceReglages
from empire_harnais.registres.resolution import Resolveur

from . import apres_ecriture, eclaireur, formater, juriste, tresorier, zones_interdites

logger = logging.getLogger(__name__)

CLE = "diagnostics_empire"
OUTILS = frozenset({"write_file", "patch"})
# Le profil qui écrit donne son domaine ; son clone d'essai, le même (C11-4).
DOMAINE_DU_PROFIL = {
    "juriste": "juriste",
    "tresorier": "tresorier",
    "eclaireur": "eclaireur",
}
CLE_SUFFIXE = "profils.suffixe_essai"
CLE_MOTIFS = "secrets.motifs"
# Aucun fichier sous `chemins.hermes` n'est ouvert ni jugé (intégration de J3,
# controleur-c11.json, mineure 1).
CLE_HERMES = "chemins.hermes"
# La lecture d'un fichier jugé sur son texte : au-delà, ni ouvert ni diagnostiqué (C11-6). Un
# journal du Trésorier de plusieurs années y tient ; le rappel reste loin de son délai.
OCTETS_MAX = 1_048_576
# Les appels dont le contenu d'avant attend son `transform_tool_result` (C11-7). Au-delà, le
# plus ancien est oublié : la mémoire de la passerelle reste bornée.
ATTENTE_MAX = 32
NOM_DU_COFFRE = ".obsidian"


@dataclass(frozen=True)
class Fichier:
    """Un fichier d'une écriture jugée : son chemin plein et son contenu d'avant (None : neuf)."""

    chemin: str
    avant: str | None


@dataclass(frozen=True)
class Attente:
    """Ce qu'un `pre_tool_call` garde pour le `transform_tool_result` du même appel. `zones` :
    celles que le parcours des liens évite ; `exclus` : ces zones et `chemins.hermes`, où aucun
    fichier écrit n'est ouvert."""

    domaine: str
    motifs: tuple[str, ...]
    zones: tuple[str, ...]
    fichiers: tuple[Fichier, ...]
    exclus: tuple[str, ...] = ()


# ---------------------------------------------------------------- le domaine, les fichiers


def domaine_du_profil(profil: Any, reglages: dict[str, Any]) -> str | None:
    """Le domaine du profil qui écrit, ou None : un profil d'un domaine, ou ce profil suivi de
    `profils.suffixe_essai` (défaut du socle `-essai`)."""
    if not isinstance(profil, str):
        return None
    if profil in DOMAINE_DU_PROFIL:
        return DOMAINE_DU_PROFIL[profil]
    suffixe = config.valeur(reglages, CLE_SUFFIXE, config.du_socle(CLE_SUFFIXE))
    if isinstance(suffixe, str) and suffixe and profil.endswith(suffixe):
        return DOMAINE_DU_PROFIL.get(profil[: -len(suffixe)])
    return None


def chemins_bruts(outil: str, args: Any) -> list[str]:
    """Les chemins tels qu'écrits : `path` pour `write_file` et pour `patch` hors du mode
    `patch` (le mode vaut `replace` s'il manque) ; en mode `patch`, chaque en-tête V4A Update et
    Add, dans l'ordre du texte, lus comme Hermes les lit (tools/file_tools.py:151-152). Delete
    et Move ne donnent rien. Un argument illisible ne donne rien."""
    if not isinstance(args, dict):
        return []
    if outil == "patch" and args.get("mode", "replace") == "patch":
        texte = args.get("patch")
        if not isinstance(texte, str):
            return []
        bruts = [
            c.strip() for sorte, c in EN_TETE_V4A.findall(texte) if sorte != "Delete"
        ]
    else:
        brut = args.get("path")
        bruts = [brut] if isinstance(brut, str) else []
    return [b for b in dict.fromkeys(bruts) if b.strip()]


def _concerne(domaine: str, chemin: str) -> bool:
    """Le fichier est-il du domaine (C6-1) ?"""
    return {
        "juriste": juriste.concerne,
        "tresorier": tresorier.concerne,
        "eclaireur": eclaireur.concerne,
    }[domaine](chemin)


def _lit_le_texte(domaine: str, chemin: str) -> bool:
    """Le domaine lit-il le texte du fichier, ou son seul nom (une pièce du Juriste) ?"""
    if domaine == "juriste":
        return juriste.lit_le_texte(chemin)
    return _concerne(domaine, chemin)


def _dans_une_zone(chemin: str, zones: tuple[str, ...]) -> bool:
    """Sous une zone, sur le volume réel ; le doute vaut dedans (C11-8)."""
    return any(chemins.sous(chemin, zone, si_doute=True) for zone in zones)


def racine_hermes(reglages: dict[str, Any]) -> str:
    """`chemins.hermes` des réglages, `~` développé ; à défaut, celle du socle."""
    brut = config.valeur(reglages, CLE_HERMES, config.du_socle(CLE_HERMES))
    return os.path.expanduser(str(brut))


def racine_des_liens(chemin: str) -> str:
    """Le plus proche dossier qui porte un dossier `.obsidian`, du dossier du fichier jusqu'à la
    racine du volume ; sans lui, le dossier du fichier. Rien n'est listé ni ouvert."""
    dossier = os.path.dirname(chemin)
    courant = dossier
    while True:
        if os.path.isdir(os.path.join(courant, NOM_DU_COFFRE)):
            return courant
        parent = os.path.dirname(courant)
        if parent == courant:
            return dossier
        courant = parent


# ---------------------------------------------------------------- le contenu d'avant


class _Illisible(Exception):
    """Un fichier sans avis : illisible, dossier, ou plus gros que OCTETS_MAX."""


def _etat(chemin: str) -> os.stat_result | None:
    """L'état du fichier, None s'il est absent ; `_Illisible` s'il ne se lit pas ou n'est pas
    un fichier ordinaire."""
    try:
        etat = os.stat(chemin)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        raise _Illisible(type(e).__name__) from None
    if not stat.S_ISREG(etat.st_mode):
        raise _Illisible("pas un fichier ordinaire")
    return etat


def lire_avant(domaine: str, chemin: str) -> str | None:
    """Le contenu d'avant (C11-6) : le texte en UTF-8, un octet invalide remplacé, si le
    domaine le lit ; sinon `""` pour un fichier en place, sans l'ouvrir. None : fichier absent.
    `_Illisible` : aucun avis pour ce fichier."""
    etat = _etat(chemin)
    if etat is None:
        return None
    if not _lit_le_texte(domaine, chemin):
        return ""
    if etat.st_size > OCTETS_MAX:
        raise _Illisible("trop gros")
    try:
        with open(chemin, "rb") as f:
            octets = f.read(OCTETS_MAX + 1)
    except (OSError, ValueError) as e:
        raise _Illisible(type(e).__name__) from None
    if len(octets) > OCTETS_MAX:
        raise _Illisible("trop gros")
    # Le décodage même d'`apres_ecriture` (texte, UTF-8, fins de ligne universelles).
    flux = io.TextIOWrapper(io.BytesIO(octets), encoding="utf-8", errors="replace")
    return flux.read()


def _apres_lisible(domaine: str, chemin: str) -> bool:
    """Le fichier écrit se juge-t-il ? En place, ordinaire, et sous OCTETS_MAX s'il est lu."""
    try:
        etat = _etat(chemin)
    except _Illisible:
        return False
    if etat is None:
        return False
    return not (_lit_le_texte(domaine, chemin) and etat.st_size > OCTETS_MAX)


# ---------------------------------------------------------------- le crochet


def _cle(session_id: Any, tool_call_id: Any) -> tuple[str, str] | None:
    """La clé d'un appel ; None si `tool_call_id` est vide ou illisible : rien n'est gardé."""
    if not isinstance(tool_call_id, str) or not tool_call_id:
        return None
    if session_id is None:
        session_id = ""
    if not isinstance(session_id, str):
        return None
    return (session_id, tool_call_id)


def _panne(rappel: str, charge: dict[str, Any], erreur: Exception) -> None:
    """Une panne du diagnostic se dit au journal, sans contenu : un avis manqué, jamais un
    refus ni une levée."""
    logger.warning(
        "diagnostic : %s de %s en panne (%s)",
        rappel,
        charge.get("tool_name"),
        type(erreur).__name__,
    )


class Crochet:
    """Les deux rappels du diagnostic, réglés par l'`empire.yaml` que le plugin nomme au
    harnais (`chemin_config`) et le `ctx` de `register`."""

    def __init__(self, chemin_config: str | os.PathLike | None, ctx: Any = None):
        self.source = SourceReglages(chemin_config)
        self.ctx = ctx
        self._attente: OrderedDict[tuple[str, str], Attente] = OrderedDict()
        self._verrou = threading.Lock()

    # ------------------------------------------------------------ pre_tool_call

    def pre_tool_call(self, **charge: Any) -> None:
        """Garde le contenu d'avant des fichiers de l'écriture jugée. Rend toujours None et ne
        lève jamais."""
        try:
            self._pre(charge)
        except Exception as e:
            _panne("pre_tool_call", charge, e)
        return None

    def _pre(self, charge: dict[str, Any]) -> None:
        outil = charge.get("tool_name")
        if outil not in OUTILS:
            return
        cle = _cle(charge.get("session_id"), charge.get("tool_call_id"))
        if cle is None:
            return
        attente = self._preparer(outil, charge.get("args"), charge.get("task_id"))
        if attente is not None:
            self._garder(cle, attente)

    def _preparer(self, outil: str, args: Any, task_id: Any) -> Attente | None:
        reglages = self.source()
        domaine = domaine_du_profil(profil_de_l_appel(reglages, self.ctx), reglages)
        if domaine is None:
            return None  # aucun diagnostic, aucun coût
        bruts = chemins_bruts(outil, args)
        if not bruts:
            return None
        zones = tuple(zones_interdites(reglages))
        exclus = (*zones, racine_hermes(reglages))
        motifs = config.valeur(reglages, CLE_MOTIFS, config.du_socle(CLE_MOTIFS))
        resolveur = Resolveur(task_id=task_id if isinstance(task_id, str) else None)
        fichiers: dict[str, Fichier] = {}
        for brut in bruts:
            fichier = self._fichier(domaine, brut, resolveur, exclus)
            if fichier is not None and fichier.chemin not in fichiers:
                fichiers[fichier.chemin] = fichier
        if not fichiers:
            return None
        return Attente(
            domaine,
            tuple(str(m) for m in motifs),
            zones,
            tuple(fichiers.values()),
            exclus,
        )

    def _fichier(
        self, domaine: str, brut: str, resolveur: Resolveur, exclus: tuple[str, ...]
    ) -> Fichier | None:
        """Le fichier d'un chemin écrit, avec son contenu d'avant ; None s'il n'est pas jugé,
        dont un fichier sous une zone ou sous `chemins.hermes` (`exclus`), jamais ouvert."""
        try:
            if not resolveur.lisible(brut):
                return None  # un chemin relatif dont la base ne se lit pas d'ici
            chemin = str(resolveur.plein(brut))
            if not _concerne(domaine, chemin) or _dans_une_zone(chemin, exclus):
                return None
            return Fichier(chemin, lire_avant(domaine, chemin))
        except Exception:  # illisible : aucun avis pour ce fichier
            return None

    def _garder(self, cle: tuple[str, str], attente: Attente) -> None:
        with self._verrou:
            self._attente.pop(cle, None)
            self._attente[cle] = attente
            while len(self._attente) > ATTENTE_MAX:
                self._attente.popitem(last=False)

    def _prendre(self, cle: tuple[str, str]) -> Attente | None:
        with self._verrou:
            return self._attente.pop(cle, None)

    # ------------------------------------------------------------ transform_tool_result

    def transform_tool_result(self, **charge: Any) -> str | None:
        """Le résultat de l'outil, plus la clé `diagnostics_empire`, ou None : rien à joindre.
        Ne lève jamais."""
        try:
            return self._transform(charge)
        except Exception as e:
            _panne("transform_tool_result", charge, e)
            return None

    def _transform(self, charge: dict[str, Any]) -> str | None:
        if charge.get("tool_name") not in OUTILS:
            return None
        cle = _cle(charge.get("session_id"), charge.get("tool_call_id"))
        attente = self._prendre(cle) if cle is not None else None
        if attente is None or charge.get("status") != "ok":
            return None
        resultat = charge.get("result")
        if not isinstance(resultat, str):
            return None
        try:
            objet = json.loads(resultat)
        except ValueError:
            return None
        if not isinstance(objet, dict):
            return None
        avis = (self._avis(attente, fichier) for fichier in attente.fichiers)
        textes = [texte for texte in avis if texte is not None]
        if not textes:
            return None
        return json.dumps({**objet, CLE: "\n\n".join(textes)}, ensure_ascii=False)

    def _avis(self, attente: Attente, fichier: Fichier) -> str | None:
        """Le texte de `formater` pour un fichier écrit, ou None (rien à dire, ou panne)."""
        try:
            if _dans_une_zone(fichier.chemin, attente.exclus or attente.zones):
                return None
            if not _apres_lisible(attente.domaine, fichier.chemin):
                return None
            resultat = apres_ecriture(
                attente.domaine,
                fichier.chemin,
                fichier.avant,
                racine=racine_des_liens(fichier.chemin),
                sonde=None,
                motifs=attente.motifs,
                interdits=attente.zones,
            )
            return formater(resultat)
        except Exception as e:  # un diagnostic en panne : aucun avis pour ce fichier
            logger.warning("diagnostic : un fichier non jugé (%s)", type(e).__name__)
            return None

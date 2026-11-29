"""empire : les portes de l'Empire (B1), l'irréversible (B5), l'observateur de fin de carte
(B4), la carte née du classement (R64b), la relance d'une carte refusée et le crochet d'écriture
de l'orchestrateur (C2, J3), tenus par des crochets de Hermes.

Plugin général de Hermes v0.22.5 : un dossier avec `plugin.yaml` et `register(ctx)`
(website/docs/user-guide/features/plugins.md:19-91), activé par profil dans `plugins.enabled`
(plugins.md:169-209). Le code reste mince : toute la logique est dans le harnais. C'est le seul
plugin qui enregistre ces crochets (docs/INTERFACES.md, § 8) ; le branchement des fonctions de B4
et B5 est celui de l'intégration I2, sans toucher leur logique :
- `pre_tool_call` des portes (`empire_harnais.portes.Portes`), enregistré le premier, enveloppé
  par la relance (`empire_harnais.irreversible.relance.Crochet`, C2) : un refus de clôture de la
  porte, ou un `kanban_request_changes` du Contrôleur, est compté sur la carte ; au premier, une
  relance avec la raison ; ensuite, la carte bloquée en `needs_input` et une alerte à la Vigie.
  Portes en panne : leur rappel seul, sans relance ;
- `pre_tool_call` de l'irréversible (`empire_harnais.irreversible.crochets.pre_tool_call`),
  réglé par `crochets.configurer(empire_config)` ;
- `pre_tool_call` du crochet d'écriture (`empire_harnais.irreversible.ecriture.Crochet`, C2) :
  dans le profil orchestrateur, `write_file` et `patch` ne passent que vers sa zone permise
  (`irreversible.zone_ecriture`), jamais vers ses registres ancrés ni les dossiers toujours
  refusés ; harnais en panne, `PanneEcriture` les refuse ;
- `kanban_task_completed` de la fin de carte, un seul rappel (`FinDeCarte`) qui appelle
  l'observateur (`empire_harnais.observateur.crochets`), réglé de même, puis le branchement de
  la carte née du classement (`empire_harnais.irreversible.branchement`, R64b) : à la fin d'une
  carte d'étape 1 du patron, chaque acte `irreversibles` de sa fiche a sa carte pour le
  Monarque. Il lit les réglages de l'irréversible ;
- `pre_tool_call` puis `transform_tool_result` du diagnostic à chaque écriture, deux rappels
  d'une même instance (`empire_harnais.diagnostics.crochet.Crochet`, C11) : le premier lit le
  contenu d'avant de `write_file` et `patch`, le second joint l'avis du domaine au résultat,
  sous la clé `diagnostics_empire`. Il ne refuse rien et ne lève jamais ; en panne,
  `PanneDiagnostic` ne joint rien et laisse tout passer, sans toucher les autres crochets ;
- `pre_tool_call` de la porte de lecture (`empire_harnais.portes.zones.Crochet`, C12, R20),
  le dernier des sept de J3 : pour un général (tout profil sauf `profils.orchestrateur` et
  `profils.controleur`), tout outil qui prend un chemin est refusé quand ce chemin, résolu, est
  sous `chemins.personnel` ou `chemins.banc_cache`. En panne (harnais introuvable, réglage
  refusé, module absent, `Crochet` qui lève), `PanneZones` tient les défauts du socle, fermés :
  zones `~/empire/Prive` et `~/empire/Banc-secret`, seule exemptée l'orchestratrice du socle
  (`default`). Sa panne ne touche aucun autre crochet, et celle d'un autre ne la touche pas ;
- `pre_tool_call` de la porte du go (`empire_harnais.adverse.crochet.Crochet`, fin R, R36),
  ajouté après les sept de J3 pour qu'aucun ne change de rang : pour le seul `kanban_block`, une
  carte sensible ne demande le go qu'après sa revue adverse, sur dossier. En panne,
  `PanneAdverse` refuse le seul blocage `needs_input`, qui porte une décision ;
- `post_api_request` de la veille du budget (`empire_harnais.portes.veille_budget.Veille`, fin
  L2, R81) : après chaque appel de modèle d'un worker, au seuil, un seul commentaire
  d'avertissement sur la carte et `budget_avertissement` au flux. Elle ne bloque rien ; en
  panne, `PanneVeille` ne fait rien et ne lève jamais.
Hermes compte neuf crochets depuis l'intégration de la fin (sept crochets depuis C12, six depuis
C11, quatre depuis C2), vingt depuis l'intégration de la vague 2 : les gardes (V2-2, un
`pre_tool_call` en dixième et un `post_tool_call` qui compte les actions de la carte du worker ;
`PanneGardes` refuse `skill_manage`, `kanban_request_review` et `kanban_block` sans nature) ; la
garde de la config de Hermes (V2-10, `pre_tool_call` ; `PanneGardeConfig` refuse `write_file` et
`patch` sous la racine de Hermes hors des espaces du Kanban) ; les rappels du patron (V2-1,
`pre_tool_call` et `post_tool_call`, `empire_harnais.patron.crochet` : contrat de fin, fiche de
classement complète avant une carte fille, métadonnées de clôture, brief des délégations d'une
carte au patron) ; la coordination (V2-7, `post_tool_call`) ; le coût (V2-3,
`post_auxiliary_call` et `post_gateway_admission`) ; la relecture du carnet (V2-6,
`post_compaction`, `transform_tool_result`, `pre_llm_call`). Vingt-deux depuis la correction de
la vague 2 : la sortie de crise vers le rang 0 à l'approbation native de Hermes (V25-6,
`pre_tool_call` qui rend `{"action": "approve"}`, `empire_harnais.crise.approbation` ; en panne,
`PanneRedescente` demande l'accord pour toute redescente) ; la vérification d'un registre de
faits écrit (PI-9 E3, `transform_tool_result`, `empire_harnais.citations.crochet`).
Hermes appelle chaque rappel de `pre_tool_call` et garde le premier blocage valide, dans l'ordre
d'enregistrement (hermes_cli/plugins_dispatch.py:256-294 ; hermes_cli/plugins.py:1941-1992) :
les deux portes jugent chaque appel, chacune écrit son refus au flux, le message des portes passe
le premier. Un rappel `pre_tool_call` qui lève bloque aussi (plugins_dispatch.py:290-293).

Réglages, lus par `ctx.get_config` dans `plugins.entries.empire.settings`
(hermes_cli/plugins.py:265-275), à poser AVANT d'activer le plugin (ils sont lus dans
`register()`, que l'activation lance aussitôt) :
- `harnais_src` : dossier `src` du dépôt empire-harnais, ajouté au chemin d'import si le
  paquet `empire_harnais` n'est pas installé dans l'environnement de la passerelle. Posé, il
  doit être l'origine du harnais du processus (`verifier_origine`) ;
- `empire_config` : chemin ABSOLU de empire.yaml ; absent, l'instance
  `~/.config/empire/empire.yaml`. Jamais `./empire.yaml` du répertoire courant (`chemin_config`).

Une passerelle partagée (V1). Une passerelle multiplexée sert plusieurs profils dans un seul
processus : un gestionnaire de plugins par foyer (hermes_cli/plugins.py:1551-1555), et le module
de ce plugin sous un nom propre à chaque foyer (plugins_loader.py:700-709), mais `sys.path`,
`sys.modules` et les modules du harnais sont communs. Les portes tiennent leurs réglages par
instance (une par `register()`) ; l'irréversible et l'observateur les rangent par foyer
(`irreversible.reglages`, `observateur.crochets`). Le premier `harnais_src` chargé sert tout le
processus : un profil qui en demande un autre est fermé, nommé, plutôt que de tourner en silence
sur le harnais du voisin.

Si le harnais ne se charge pas, si un réglage est refusé ou si `ctx.get_config` lève, les
crochets ferment les portes au lieu de disparaître : un plugin dont `register` échoue
n'enregistre rien (plugins_loader.py:534-561), et Hermes laisserait alors tout passer. Une
carte hors patron ne bloque pourtant jamais : pour `kanban_complete` et `kanban_request_review`,
la carte visée est d'abord lue par Hermes seul (`kanban_db_connect.connect_closing`, puis
`kanban_db.get_task` : la voie de l'outil, tools/kanban_tools.py:312-332). Sans ligne `patron:`
dans son corps, elle passe ; illisible, inconnue ou au patron, elle est refusée. L'irréversible
en panne ne laisse passer que les outils sûrs et ceux que tiennent les approbations de Hermes
(la règle de sa « table inconnue », irreversible/crochets.py) ; l'observateur en panne le dit au
journal à chaque clôture, et le lecteur de task_events (`empire observateur relire`) la rattrape.
Le branchement du classement qui ne se charge pas le dit de même (`PanneClassement`) ; plugin en
panne, `PanneObservateur` reste le seul rappel de fin de carte, et aucune carte ne naît du
classement. Rien ne rattrape une carte du classement non posée (irreversible/branchement.py,
« Limites »).

La taille de ce fichier dépasse la borne de style de 800 lignes, par choix (arbitrage 26 du
pilote, intégration de la vague 2) : chaque panne vit ici, parce qu'elle sert justement quand le
harnais ne se charge pas ; la déplacer dans le harnais la ferait tomber avec lui.
"""

from __future__ import annotations

import fnmatch
import json
import logging
import os
import re
import sys
import threading
import unicodedata
from pathlib import Path

logger = logging.getLogger(__name__)

SRC_DEFAUT = "~/src/empire-harnais/src"
CONFIG_INSTANCE = "~/.config/empire/empire.yaml"
HARNAIS_ABSENT = "le harnais ne se charge pas"
REGLAGE_REFUSE = "un réglage du plugin est refusé"
PLUGIN_EN_PANNE = "le plugin ne se règle pas"
# Les outils gardés quand le harnais manque : ses défauts (portes/defauts.yaml), repris ici
# parce que le harnais, justement, ne se lit pas.
OUTILS_GARDES = frozenset(
    {
        "kanban_complete",
        "kanban_request_review",
        "kanban_request_changes",
        "kanban_create",
        "write_file",
        "patch",
    }
)
OUTILS_DU_WORKER = frozenset({"terminal", "execute_code"})
OUTILS_ECRITS = frozenset({"write_file", "patch"})
OUTILS_DE_CLOTURE = frozenset({"kanban_complete", "kanban_request_review"})
# Une clé `patron` en début de ligne, citée ou non : la marque d'une carte du patron, en-tête ou
# clé égarée (le motif `CLE_EGAREE` du patron, patron/passation.py:38, que le harnais absent ne
# peut pas fournir).
CLE_PATRON = re.compile(r"""^[ \t]*["']?patron["']?[ \t]*:""", re.MULTILINE)
# Ce que l'irréversible laisse passer quand le harnais manque : ses outils sûrs
# (irreversible.outils_surs) et les outils de ses classes natives, que tiennent les approbations
# de Hermes (irreversible.classes, approbateur natif). Repris ici, comme OUTILS_GARDES, parce que
# le harnais, justement, ne se lit pas ; tests/portes/test_branchement.py les compare au harnais.
OUTILS_SURS_EN_PANNE = (
    "read_file", "search_files", "write_file", "patch", "web_search", "web_extract",
    "vision_analyze", "skills_list", "skill_view", "todo_list", "memory", "session_search",
    "clarify", "delegate_task", "process_manage", "kanban_*",
)  # fmt: skip
OUTILS_NATIFS_EN_PANNE = ("terminal", "execute_code", "computer_use", "browser_vault")


NOM_OUTIL_ADVERSE = "empire_adverse"
SCHEMA_ADVERSE = {
    "name": NOM_OUTIL_ADVERSE,
    "description": (
        "Revue adverse d'une carte sensible, pour un profil sans terminal. action=consigne, "
        "role=controleur ou executant : la consigne du rôle. action=dossier : le dossier de "
        "la carte du worker (ou de la carte nommée), à poster tel quel, une fois les tours "
        "finis."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["dossier", "consigne"],
                "description": "dossier ou consigne",
            },
            "role": {
                "type": "string",
                "enum": ["controleur", "executant"],
                "description": "pour consigne : controleur ou executant",
            },
            "carte": {
                "type": "string",
                "description": "pour dossier : la carte (sinon celle du worker)",
            },
        },
        "required": ["action"],
    },
}


class ReglageRefuse(ValueError):
    """Un réglage du plugin refusé, nommé : `empire_config` relatif, vide ou d'un autre type ;
    `harnais_src` autre que l'origine du harnais déjà chargé dans le processus."""


def chemin_config(brut) -> str:
    """Le fichier empire.yaml que le plugin nomme au harnais : `empire_config` absolu (ou
    `~/...`), sinon l'instance `~/.config/empire/empire.yaml`. Jamais `./empire.yaml` du
    répertoire courant : celui d'une passerelle est `Officine`, celui d'un worker le dossier de
    sa carte, où l'agent écrit. Le harnais reçoit toujours un fichier nommé : absent, il lève, et
    la porte se ferme au lieu de tenir les défauts."""
    if brut is None:
        return str(Path(CONFIG_INSTANCE).expanduser())
    if not isinstance(brut, str) or not brut.strip():
        raise ReglageRefuse(f"empire_config refusé, ni chemin ni absent : {brut!r}")
    chemin = Path(os.path.expanduser(brut.strip()))
    if not chemin.is_absolute():
        raise ReglageRefuse(
            f"empire_config relatif refusé : {brut!r} (un chemin absolu, "
            f"ou rien pour {CONFIG_INSTANCE})"
        )
    return str(chemin)


def verifier_origine(demande, origine) -> None:
    """Le harnais du processus vient-il du `harnais_src` demandé ? `sys.modules` est commun à
    tous les profils d'une passerelle : le premier harnais chargé les sert tous."""
    voulu = Path(os.path.expanduser(str(demande))).resolve()
    charge = Path(origine).resolve()
    if voulu != charge:
        raise ReglageRefuse(
            f"harnais déjà chargé dans ce processus depuis {charge} ; "
            f"harnais_src {voulu} refusé (un seul harnais par processus)"
        )


def _harnais(src_demande) -> None:
    """Rend le harnais importable (installé, sinon `harnais_src`, `EMPIRE_HARNAIS_SRC` ou le
    dépôt), puis vérifie qu'un `harnais_src` posé est bien celui du processus."""
    try:
        import empire_harnais
    except ImportError:
        src = src_demande or os.environ.get("EMPIRE_HARNAIS_SRC") or SRC_DEFAUT
        chemin = str(Path(os.path.expanduser(str(src))))
        if chemin not in sys.path:
            sys.path.append(chemin)
        import empire_harnais
    if src_demande:
        verifier_origine(src_demande, Path(empire_harnais.__file__).parent.parent)


def _raison(erreur: BaseException) -> str:
    if isinstance(erreur, ReglageRefuse):
        return REGLAGE_REFUSE
    if isinstance(erreur, ImportError):
        return HARNAIS_ABSENT
    return PLUGIN_EN_PANNE


def _cause(erreur: BaseException) -> str:
    return f"{type(erreur).__name__} : {str(erreur)[:400]}"


def _texte(valeur) -> str | None:
    texte = str(valeur).strip() if valeur is not None else ""
    return texte or None


def carte_hors_patron(args) -> bool:
    """La carte visée (`task_id`, sinon `HERMES_KANBAN_TASK`), lue par Hermes seul, est-elle
    hors patron ? Faux si elle est illisible, inconnue, ou si une ligne y porte `patron:`."""
    args = args if isinstance(args, dict) else {}
    tid = _texte(args.get("task_id")) or _texte(os.environ.get("HERMES_KANBAN_TASK"))
    if tid is None:
        return False
    try:
        from hermes_cli import kanban_db, kanban_db_connect

        # board= tel quel : Hermes le résout lui-même, épinglé en worker (kanban_db.py:553).
        with kanban_db_connect.connect_closing(board=_texte(args.get("board"))) as conn:
            tache = kanban_db.get_task(conn, tid)
    except Exception as e:  # carte illisible : la porte reste fermée
        logger.error("empire : carte %s illisible en panne (%s)", tid, e)
        return False
    return tache is not None and not CLE_PATRON.search(tache.body or "")


class Panne:
    """Le crochet des portes en panne (harnais introuvable, réglage refusé, `get_config` qui
    lève) : les portes se ferment et le disent, avec la cause."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        if tool_name in OUTILS_DE_CLOTURE and carte_hors_patron(args):
            return None  # une carte hors patron ne bloque jamais
        en_worker = bool((os.environ.get("HERMES_KANBAN_TASK") or "").strip())
        if tool_name in OUTILS_GARDES or (en_worker and tool_name in OUTILS_DU_WORKER):
            return {
                "action": "block",
                "message": (
                    f"Porte de l'Empire fermée : {self.raison} ({self.cause}). "
                    f"{tool_name} refusé ; prévenir le pilote."
                ),
            }
        return None


class PanneIrreversible:
    """Le crochet de l'irréversible quand le harnais manque : seuls passent les outils sûrs et
    ceux des classes natives ; tout autre outil est refusé, et le refus le dit."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        nom = str(tool_name or "")
        if nom in OUTILS_NATIFS_EN_PANNE or any(
            fnmatch.fnmatchcase(nom, m) for m in OUTILS_SURS_EN_PANNE
        ):
            return None
        raison = "le harnais de l'Empire ne se charge pas"
        if self.raison != HARNAIS_ABSENT:
            raison = self.raison
        return {
            "action": "block",
            "message": (
                f"Action refusée par prudence : {raison} ({self.cause}), l'irréversible ne "
                f"peut pas juger {nom or 'cet outil'}. Prévenir le pilote ; ne contourne pas "
                "ce refus."
            ),
        }


class PanneObservateur:
    """Le crochet de l'observateur quand le harnais manque : la clôture n'est pas revérifiée,
    le journal le dit ; `empire observateur relire` la rattrapera par task_events."""

    def __init__(self, erreur: BaseException):
        self.cause = _cause(erreur)

    def kanban_task_completed(self, task_id=None, board=None, **_charge) -> None:
        logger.error(
            "empire : clôture de %s/%s non revérifiée, observateur en panne (%s)",
            board, task_id, self.cause,
        )  # fmt: skip
        return None


class PanneClassement:
    """Le branchement du classement quand il ne se charge pas : aucune carte ne naît des
    irréversibles d'une fiche de classement, le journal le dit à chaque clôture."""

    def __init__(self, erreur: BaseException):
        self.cause = _cause(erreur)

    def kanban_task_completed(self, task_id=None, board=None, **_charge) -> None:
        logger.error(
            "empire : irréversibles du classement de %s/%s non posés, branchement en panne (%s)",
            board, task_id, self.cause,
        )  # fmt: skip
        return None


class FinDeCarte:
    """Le rappel de `kanban_task_completed` : l'observateur (B4), puis le branchement de la
    carte née du classement (R64b), chacun avec toute la charge de Hermes. Aucun des deux ne
    lève ; si l'un levait, le journal le dirait et l'autre verrait quand même la clôture."""

    def __init__(self, *rappels):
        self.rappels = rappels

    def kanban_task_completed(self, **charge) -> None:
        for rappel in self.rappels:
            try:
                rappel(**charge)
            except Exception:  # un rappel en panne ne prive pas l'autre de la clôture
                logger.exception(
                    "empire : rappel de fin de carte en panne sur %s/%s",
                    charge.get("board"), charge.get("task_id"),
                )  # fmt: skip
        return None


def _portes(ctx, chemin: str | None, erreur: BaseException | None):
    """Les portes du harnais (B1), réglées par `chemin` ; en panne, `Panne`."""
    if erreur is not None:
        return Panne(erreur)
    try:
        from empire_harnais import portes

        return portes.Portes.depuis_hermes(ctx, chemin)
    except Exception as e:  # le harnais manque ou casse : la porte se ferme
        logger.error("empire : harnais introuvable, portes fermées (%s)", e)
        return Panne(e)


class PanneEcriture:
    """Le crochet d'écriture quand le harnais manque : il ne sait plus quel profil est
    l'orchestrateur ni où est sa zone permise, donc `write_file` et `patch` sont refusés."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        if tool_name not in OUTILS_ECRITS:
            return None
        return {
            "action": "block",
            "message": (
                f"Écriture refusée par prudence : {self.raison} ({self.cause}), le crochet "
                f"d'écriture ne peut pas juger {tool_name}. Prévenir le pilote."
            ),
        }


def _relance(gardien, erreur: BaseException | None, chemin: str | None):
    """Le rappel des portes enveloppé par la relance (`irreversible.relance.Crochet`, C2) ; en
    panne, le rappel des portes seul : la clôture refusée le reste, sans compte ni alerte."""
    if erreur is not None or isinstance(gardien, Panne):
        return gardien.pre_tool_call
    try:
        from empire_harnais.irreversible import relance

        return relance.Crochet(gardien.pre_tool_call, chemin).pre_tool_call
    except Exception as e:  # la relance manque : les portes jugent seules
        logger.error("empire : relance introuvable, refus non comptés (%s)", _cause(e))
        return gardien.pre_tool_call


def _ecriture(ctx, chemin: str | None, erreur: BaseException | None):
    """`irreversible.ecriture.Crochet` (C2), réglé par `chemin` ; en panne, PanneEcriture."""
    if erreur is not None:
        return PanneEcriture(erreur).pre_tool_call
    try:
        from empire_harnais.irreversible import ecriture

        return ecriture.Crochet(chemin, ctx).pre_tool_call
    except Exception as e:  # le harnais casse : l'écriture se ferme
        logger.error(
            "empire : crochet d'écriture introuvable, écritures refusées (%s)", e
        )
        return PanneEcriture(e).pre_tool_call


class PanneDiagnostic:
    """Le diagnostic à chaque écriture quand il ne se charge pas (plugin en panne, module
    introuvable, `Crochet` qui lève) : aucun avis n'est joint, et rien n'est refusé. Les deux
    rappels rendent None pour tout outil, sans ouvrir de fichier : la panne du diagnostic ne
    bloque jamais une écriture (J3, C11-2)."""

    def __init__(self, erreur: BaseException):
        self.cause = _cause(erreur)

    def pre_tool_call(self, **_charge) -> None:
        return None

    def transform_tool_result(self, **_charge) -> None:
        return None


def _diagnostic(ctx, chemin: str | None, erreur: BaseException | None):
    """Les deux rappels du diagnostic (`empire_harnais.diagnostics.crochet.Crochet`, C11), d'une
    même instance réglée par `chemin` ; en panne, ceux de PanneDiagnostic. Sa panne ne touche
    aucun autre crochet."""
    if erreur is None:
        try:
            from empire_harnais.diagnostics import crochet

            diagnostic = crochet.Crochet(chemin, ctx)
            return diagnostic.pre_tool_call, diagnostic.transform_tool_result
        except Exception as e:  # le diagnostic manque : l'écriture passe, sans avis
            logger.error(
                "empire : diagnostic introuvable, aucun avis joint (%s)", _cause(e)
            )
            erreur = e
    panne = PanneDiagnostic(erreur)
    return panne.pre_tool_call, panne.transform_tool_result


# La porte de lecture en panne (C12, R20) : les défauts du socle (config.SOCLE), repris ici
# parce que le harnais, justement, ne se lit pas ; tests/portes/test_c12_panne.py les juge.
ZONES_DU_SOCLE = (
    ("~/empire/Prive", "le registre personnel"),
    ("~/empire/Banc-secret", "la partie cachée du banc"),
)
ORCHESTRATEUR_DU_SOCLE = "default"
RACINE_HERMES_DU_SOCLE = os.path.join("~", ".hermes")
# Les outils à chemin de Hermes v0.22.5 et leurs clés (portes/zones.py, LECTEURS).
CLES_EN_PANNE = {
    "read_file": ("path",),
    "write_file": ("path",),
    "search_files": ("path",),
    "patch": ("path",),
    "vision_analyze": ("image_url",),
    "video_analyze": ("video_url",),
    "image_generate": ("image_url", "reference_image_urls"),
    "video_generate": ("image_url", "reference_image_urls"),
    "text_to_speech": ("output_path",),
    "yb_send_dm": ("media_files",),
    "desktop_project": ("path",),
    "cronjob_manage": ("workdir",),
}
REQUIS_EN_PANNE = frozenset(
    {"read_file", "write_file", "patch", "vision_analyze", "video_analyze"}
)
FICHIERS_EN_PANNE = frozenset({"read_file", "search_files", "write_file", "patch"})
# Les en-têtes V4A, lus comme Hermes les lit (tools/file_tools.py:151-152).
V4A_EN_PANNE = re.compile(
    r"^\*\*\*\s*(?:(?:Update|Add|Delete)\s+File:\s*(.+)"
    r"|Move\s+File:\s*(.+?)\s*->\s*(.+))$",
    re.MULTILINE,
)
SCHEMA_URL = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")


def _profil_en_panne(ctx) -> str | None:
    """Le profil de l'appel, dans l'ordre du crochet d'écriture
    (`irreversible.ecriture.profil_de_l_appel`) : Hermes, HERMES_HOME, les épingles, `ctx`."""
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
    home = (os.environ.get("HERMES_HOME") or "").strip()
    if home:
        chemin = Path(os.path.expanduser(home)).resolve()
        racine = Path(os.path.expanduser(RACINE_HERMES_DU_SOCLE)).resolve()
        if chemin == racine:
            return ORCHESTRATEUR_DU_SOCLE
        if chemin.parent == racine / "profiles":
            return chemin.name
    for variable in ("HERMES_PROFILE_NAME", "HERMES_PROFILE"):
        valeur = (os.environ.get(variable) or "").strip()
        if valeur:
            return valeur
    nom = getattr(ctx, "profile_name", None)
    return nom.strip() if isinstance(nom, str) and nom.strip() else None


def _libres_en_panne(valeur, profondeur: int = 0) -> list[str]:
    """Chaque chaîne qui commence par `/`, `~` ou `file://`, à toute profondeur."""
    if profondeur > 16:
        return []
    if isinstance(valeur, str):
        texte = valeur.strip()
        if texte.startswith(("/", "~")) or texte.lower().startswith("file://"):
            return [texte]
        return []
    if isinstance(valeur, dict):
        return [c for v in valeur.values() for c in _libres_en_panne(v, profondeur + 1)]
    if isinstance(valeur, (list, tuple)):
        return [c for v in valeur for c in _libres_en_panne(v, profondeur + 1)]
    return []


def _local_en_panne(texte: str) -> str | None:
    if texte.lower().startswith("file://"):
        return texte[len("file://") :]
    if texte.startswith("data:") or SCHEMA_URL.match(texte):
        return None
    return texte


def _chemins_en_panne(outil: str, args) -> list[str]:
    """Les chemins de l'appel ; lève ValueError quand celui d'un outil à chemin ne se lit pas."""
    cles = CLES_EN_PANNE.get(outil)
    if cles is None:
        bruts = _libres_en_panne(args)
    else:
        if not isinstance(args, dict):
            raise ValueError("arguments illisibles")
        bruts = []
        for cle in cles:
            valeur = args.get(cle)
            if isinstance(valeur, str) and valeur.strip():
                bruts.append(valeur)
            elif isinstance(valeur, list):
                for item in valeur:
                    item = item.get("path") if isinstance(item, dict) else item
                    if not isinstance(item, str) or not item.strip():
                        raise ValueError(f"{cle} illisible")
                    bruts.append(item)
            elif valeur not in (None, ""):
                raise ValueError(f"{cle} illisible")
        texte = args.get("patch") if outil == "patch" else None
        if isinstance(texte, str):
            for trouve in V4A_EN_PANNE.findall(texte):
                bruts += [c.strip() for c in trouve if c.strip()]
        if outil == "search_files" and not bruts:
            bruts = ["."]
        if outil in REQUIS_EN_PANNE and not bruts:
            raise ValueError("aucun chemin lisible")
    locaux = [_local_en_panne(b.strip()) for b in bruts]
    return [b for b in locaux if b]


def _formes_en_panne(brut: str, outil: str, task_id) -> list[str] | None:
    """Les formes du chemin, en clés comparables (casse et normalisation confondues : le doute
    vaut dedans) ; None pour un chemin relatif dont la base de Hermes ne se lit pas."""
    if "\x00" in brut:
        return None
    textes = [os.path.expanduser(brut)]
    if brut == "~" or brut.startswith("~/"):
        try:
            from hermes_constants import get_subprocess_home

            maison = get_subprocess_home()
            if isinstance(maison, str) and maison:
                textes.append(os.path.join(maison, brut[2:]))
        except Exception:
            pass
    if not os.path.isabs(textes[0]):
        module = sys.modules.get("tools.file_tools_paths")
        hote = os.environ.get("HERMES_PLUGIN_HOST_PROCESS") == "1"
        vers_plein = getattr(module, "_resolve_path_for_task", None)
        vers_entree = getattr(module, "_resolve_entry_for_task", None)
        if hote or not isinstance(task_id, str) or not callable(vers_plein):
            return None
        try:
            textes = [os.fspath(vers_plein(brut, task_id or "default"))]
            if callable(vers_entree):
                textes.append(os.fspath(vers_entree(brut, task_id or "default")))
        except Exception:
            return None
        if outil not in FICHIERS_EN_PANNE:
            textes.append(os.path.abspath(brut))
    formes = []
    for texte in textes:
        parent, nom = os.path.split(texte.rstrip(os.sep) or os.sep)
        formes += [
            os.path.realpath(texte),
            os.path.normpath(texte),
            os.path.join(os.path.realpath(parent or os.sep), nom),
        ]
    return [_cle_en_panne(f) for f in dict.fromkeys(formes)]


def _cle_en_panne(chemin: str) -> str:
    return unicodedata.normalize("NFD", chemin).casefold().rstrip(os.sep) or os.sep


def _sous_en_panne(chemin: str, dossier: str) -> bool:
    return chemin == dossier or dossier == os.sep or chemin.startswith(dossier + os.sep)


class PanneZones:
    """La porte de lecture (C12, R20) quand elle ne se charge pas : harnais introuvable, réglage
    refusé, `ctx.get_config` qui lève, module `zones` absent, `Crochet` qui lève. Elle tient les
    défauts du socle, fermés : zones `~/empire/Prive` et `~/empire/Banc-secret`, seule
    exemptée l'orchestratrice du socle (`default`) ; le socle ne nomme pas de Contrôleur, il est
    donc refusé comme un général. Elle ne lève jamais et n'ouvre aucun fichier."""

    def __init__(self, erreur: BaseException, ctx=None):
        self.cause = _cause(erreur)
        self.ctx = ctx

    def _refus(self, outil: str, pourquoi: str) -> dict:
        return {
            "action": "block",
            "message": (
                f"Lecture refusée : {outil} {pourquoi}, fermé aux généraux (R20). Porte de "
                "lecture en panne, défauts du socle ; prévenir le pilote."
            ),
        }

    def pre_tool_call(self, tool_name: str = "", args=None, task_id=None, **_charge):
        outil = str(tool_name or "")
        try:
            if _profil_en_panne(self.ctx) == ORCHESTRATEUR_DU_SOCLE:
                return None
            zones = [
                (_cle_en_panne(os.path.realpath(os.path.expanduser(z))), nom)
                for z, nom in ZONES_DU_SOCLE
            ]
            englobant = outil == "search_files"
            for brut in _chemins_en_panne(outil, args):
                formes = _formes_en_panne(brut, outil, task_id)
                if formes is None:
                    return self._refus(outil, "sur un chemin relatif sans base lisible")
                for zone, nom in zones:
                    for forme in formes:
                        if _sous_en_panne(forme, zone):
                            return self._refus(outil, f"vise {nom}")
                        if englobant and _sous_en_panne(zone, forme):
                            return self._refus(outil, f"parcourrait {nom}")
            return None
        except Exception:  # la porte ne lève jamais : le doute vaut dedans
            try:
                if outil not in CLES_EN_PANNE and not _libres_en_panne(args):
                    return None
            except Exception:
                pass
            return self._refus(outil, "sur un chemin illisible")


def _zones(ctx, chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.portes.zones.Crochet` (C12, R20), réglé par `chemin` ; en panne,
    PanneZones. Sa panne ne touche aucun autre crochet."""
    if erreur is None:
        try:
            from empire_harnais.portes import zones

            return zones.Crochet(chemin, ctx).pre_tool_call
        except Exception as e:  # la porte manque : les défauts du socle, fermés
            logger.error(
                "empire : porte de lecture introuvable, socle fermé (%s)", _cause(e)
            )
            erreur = e
    return PanneZones(erreur, ctx).pre_tool_call


class PanneAdverse:
    """La porte du go quand elle ne se charge pas (harnais introuvable, réglage refusé, module
    absent, `Crochet` qui lève) : le seul `kanban_block` de genre `needs_input` est refusé, car
    il porte une décision que la revue adverse n'a pas pu juger. Elle ne lève jamais."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        if tool_name != "kanban_block":
            return None
        if not isinstance(args, dict) or args.get("kind") != "needs_input":
            return None
        return {
            "action": "block",
            "message": (
                f"Porte de la revue adverse fermée : {self.raison} ({self.cause}). Le go "
                "attend ; prévenir le pilote."
            ),
        }


def _adverse(chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.adverse.crochet.Crochet` (fin R, R36), réglé par `chemin` ; en panne,
    PanneAdverse. Sa panne ne touche aucun autre crochet."""
    if erreur is None:
        try:
            from empire_harnais.adverse import crochet

            return crochet.Crochet(chemin).pre_tool_call
        except Exception as e:  # la porte du go manque : le go attend
            logger.error("empire : porte du go introuvable, go fermé (%s)", _cause(e))
            erreur = e
    return PanneAdverse(erreur).pre_tool_call


class PanneVeille:
    """La veille du budget quand elle ne se charge pas : rien n'est posé, rien n'est bloqué ;
    la clôture au plafond reste jugée par la porte de clôture."""

    def __init__(self, erreur: BaseException):
        self.cause = _cause(erreur)

    def post_api_request(self, **_charge) -> None:
        return None


def _veille(ctx, chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.portes.veille_budget.Veille` (fin L2, R81), réglée par `chemin` ; en
    panne, PanneVeille. Sa panne ne touche aucun autre crochet."""
    if erreur is None:
        try:
            from empire_harnais.portes import veille_budget

            return veille_budget.Veille(chemin, ctx).post_api_request
        except Exception as e:  # la veille manque : aucun avertissement, rien de bloqué
            logger.error(
                "empire : veille du budget introuvable, aucun avertissement (%s)",
                _cause(e),
            )
            erreur = e
    return PanneVeille(erreur).post_api_request


def _irreversible(chemin: str | None, erreur: BaseException | None):
    """`irreversible.crochets.pre_tool_call` de B5, réglé pour ce foyer ; en panne,
    PanneIrreversible."""
    if erreur is not None:
        return PanneIrreversible(erreur).pre_tool_call
    try:
        from empire_harnais.irreversible import crochets

        crochets.configurer(chemin)
        return crochets.pre_tool_call
    except Exception as e:  # le harnais manque ou casse : l'irréversible se ferme
        logger.error(
            "empire : irréversible introuvable, outils non sûrs refusés (%s)", e
        )
        return PanneIrreversible(e).pre_tool_call


def _observateur(chemin: str | None, erreur: BaseException | None):
    """`observateur.crochets.kanban_task_completed` de B4, réglé pour ce foyer ; en panne,
    PanneObservateur."""
    if erreur is not None:
        return PanneObservateur(erreur).kanban_task_completed
    try:
        from empire_harnais.observateur import crochets

        crochets.configurer(chemin)
        return crochets.kanban_task_completed
    except Exception as e:  # le harnais manque : le lecteur de task_events rattrapera
        logger.error(
            "empire : observateur introuvable, clôtures non revérifiées (%s)", e
        )
        return PanneObservateur(e).kanban_task_completed


def _classement():
    """`irreversible.branchement.kanban_task_completed` (R64b), qui lit les réglages que
    `_irreversible` a posés pour ce foyer ; en panne, PanneClassement."""
    try:
        from empire_harnais.irreversible import branchement

        return branchement.kanban_task_completed
    except Exception as e:  # le harnais casse : aucune carte ne naîtra du classement
        logger.error("empire : branchement du classement introuvable (%s)", e)
        return PanneClassement(e).kanban_task_completed


def _fin_de_carte(chemin: str | None, erreur: BaseException | None):
    """Le rappel de fin de carte : l'observateur, puis le branchement du classement. Plugin en
    panne (`erreur`) : PanneObservateur seul, comme avant R64b ; aucune carte ne naît alors."""
    observateur = _observateur(chemin, erreur)
    if erreur is not None:
        return observateur
    return FinDeCarte(observateur, _classement()).kanban_task_completed


# ---------------------------------------------------------------- l'intégration de la vague 2

# Les natures de blocage de Hermes (gardes.reglages.NATURES_DE_HERMES), reprises ici parce que le
# harnais, justement, ne se lit pas ; tests/portes/test_integ_v2_crochets.py les compare.
NATURES_EN_PANNE = ("dependency", "needs_input", "capability", "transient")
# Les exceptions de la garde de la Forge (gardes_forge.reglages.DEFAUTS), reprises de même.
EXCEPTIONS_EN_PANNE = ("kanban/workspaces", "kanban/boards/*/workspaces")


def lire_carte_hermes(ident: str, board=None):
    """La carte `ident` lue par Hermes seul (la voie de `carte_hors_patron`) ; None si inconnue.
    Lève si la base ne se lit pas : le lecteur qui l'appelle décide."""
    from hermes_cli import kanban_db, kanban_db_connect

    with kanban_db_connect.connect_closing(board=_texte(board)) as conn:
        return kanban_db.get_task(conn, ident)


def _profil_lu(source, ctx):
    """Le profil de l'appel, comme la porte de lecture le lit (`zones.profil_de_l_appel`)."""
    from empire_harnais.portes import zones

    def profil():
        return zones.profil_de_l_appel(source(), ctx)

    return profil


def _ecrire_flux(source):
    from empire_harnais import flux

    def ecrire(evenement):
        return flux.ecrire(evenement, source())

    return ecrire


class PanneGardes:
    """Les gardes de V2-2 quand elles ne se chargent pas : `skill_manage` et
    `kanban_request_review` sont refusés, et `kanban_block` sans l'une des quatre natures de
    Hermes. Le reste passe. Elle ne lève jamais et ne compte rien."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        nom = str(tool_name or "")
        if nom == "kanban_block":
            kind = args.get("kind") if isinstance(args, dict) else None
            if kind in NATURES_EN_PANNE:
                return None
        elif nom not in ("skill_manage", "kanban_request_review"):
            return None
        return {
            "action": "block",
            "message": (
                f"Garde de l'Empire en panne : {self.raison} ({self.cause}). {nom} refusé ; "
                "prévenir le pilote."
            ),
        }

    def post_tool_call(self, **_charge) -> None:
        return None

    @staticmethod
    def actions(_carte) -> int:
        return 0


def _gardes(ctx, chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.gardes.Gardes` (V2-2) : son rappel `pre_tool_call`, son `post_tool_call`
    (le compte des actions) et `actions` ; en panne, ceux de PanneGardes."""
    if erreur is None:
        try:
            from empire_harnais.gardes import Gardes
            from empire_harnais.portes.crochet import SourceReglages

            source = SourceReglages(chemin)
            gardes = Gardes(
                source,
                lire_carte=lire_carte_hermes,
                profil=_profil_lu(source, ctx),
                ecrire_flux=_ecrire_flux(source),
            )
            return gardes.pre_tool_call, gardes.post_tool_call, gardes.actions
        except Exception as e:  # les gardes manquent : leur panne, à part
            logger.error("empire : gardes introuvables, panne (%s)", _cause(e))
            erreur = e
    panne = PanneGardes(erreur)
    return panne.pre_tool_call, panne.post_tool_call, panne.actions


class PanneGardeConfig:
    """La garde de la config de Hermes (V2-10) quand elle ne se charge pas : `write_file` et
    `patch` sont refusés sous la racine de Hermes du socle, hors des espaces de travail du
    Kanban, pour tout profil. Elle ne lève jamais : le doute refuse."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def _refus(self, outil: str) -> dict:
        return {
            "action": "block",
            "message": (
                f"Garde de l'Empire (config_hermes) en panne : {self.raison} ({self.cause}). "
                f"{outil} refusé sous la racine de Hermes ; prévenir le pilote."
            ),
        }

    def pre_tool_call(self, tool_name: str = "", args=None, task_id=None, **_charge):
        outil = str(tool_name or "")
        if outil not in OUTILS_ECRITS:
            return None
        try:
            racine = _cle_en_panne(
                os.path.realpath(os.path.expanduser(RACINE_HERMES_DU_SOCLE))
            )
            permis = [os.path.join(racine, e) for e in EXCEPTIONS_EN_PANNE]
            for brut in _chemins_en_panne(outil, args):
                formes = _formes_en_panne(brut, outil, task_id)
                if formes is None:
                    return self._refus(outil)
                for forme in formes:
                    if not _sous_en_panne(forme, racine):
                        continue
                    if any(
                        fnmatch.fnmatchcase(forme, p)
                        or fnmatch.fnmatchcase(forme, p + "/*")
                        for p in permis
                    ):
                        continue
                    return self._refus(outil)
            return None
        except Exception:  # le doute refuse
            return self._refus(outil)


def _garde_config(ctx, chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.gardes_forge.GardeConfig` (V2-10), qui juge lui-même le profil ; en
    panne, PanneGardeConfig."""
    if erreur is None:
        try:
            from empire_harnais.gardes_forge import GardeConfig
            from empire_harnais.portes.crochet import SourceReglages

            source = SourceReglages(chemin)
            garde = GardeConfig(
                source, profil=_profil_lu(source, ctx), ecrire_flux=_ecrire_flux(source)
            )
            return garde.pre_tool_call
        except Exception as e:  # la garde manque : sa panne, à part
            logger.error("empire : garde de la config introuvable (%s)", _cause(e))
            erreur = e
    return PanneGardeConfig(erreur).pre_tool_call


class PanneMuette:
    """Un rappel de la vague 2 qui ne bloque rien (le patron, la coordination, le coût, la
    relecture après compaction) quand il ne se charge pas : il ne fait rien, ne lève jamais."""

    def __init__(self, erreur: BaseException):
        self.cause = _cause(erreur)

    def rappel(self, **_charge) -> None:
        return None


def lire_runs_hermes(ident: str, board=None) -> list:
    """Les métadonnées des runs clos de la carte `ident`, lues par Hermes seul
    (`kanban_db.list_runs`), du plus ancien au plus récent. Lève si la base ne se lit pas."""
    from hermes_cli import kanban_db, kanban_db_connect

    with kanban_db_connect.connect_closing(board=_texte(board)) as conn:
        runs = kanban_db.list_runs(conn, ident, include_active=False)
    return [r.metadata for r in runs if isinstance(r.metadata, dict)]


def _patron(chemin: str | None, erreur: BaseException | None, actions):
    """`empire_harnais.patron.crochet.Crochet` (V2-1) : `pre_tool_call` et `post_tool_call`.
    En panne, rien : la porte de clôture (1) et les gardes jugent toujours la carte."""
    if erreur is None:
        try:
            from empire_harnais.patron.crochet import Crochet
            from empire_harnais.portes.crochet import SourceReglages

            patron = Crochet(
                lire_carte=lire_carte_hermes,
                actions=actions,
                lire_runs=lire_runs_hermes,
                reglages=SourceReglages(chemin),
            )
            return patron.pre_tool_call, patron.post_tool_call
        except Exception as e:
            logger.error("empire : rappels du patron introuvables (%s)", _cause(e))
            erreur = e
    panne = PanneMuette(erreur)
    return panne.rappel, panne.rappel


class Coordination:
    """V2-7 : à la clôture d'une carte que l'orchestratrice a traitée elle-même, l'événement
    `coordination` (source `marechale`) au flux. Ne lève jamais, ne bloque rien."""

    def __init__(self, source, profil):
        self.source, self.profil = source, profil

    def post_tool_call(self, tool_name: str = "", args=None, **charge) -> None:
        try:
            if tool_name != "kanban_complete" or charge.get("status") == "error":
                return None
            from empire_harnais import flux
            from empire_harnais.organisation.regle import evenement_coordination

            args = args if isinstance(args, dict) else {}
            carte = _texte(args.get("task_id")) or _texte(
                os.environ.get("HERMES_KANBAN_TASK")
            )
            if carte is None:
                return None
            tache = lire_carte_hermes(carte, args.get("board"))
            corps = getattr(tache, "body", None) if tache is not None else None
            reglages = self.source()
            evenement = evenement_coordination(
                corps or "", carte, self.profil() or "", reglages
            )
            if evenement is not None:
                flux.ecrire(evenement, reglages)
        except Exception as e:  # la coordination ne bloque jamais une clôture
            logger.error("empire : coordination non notée (%s)", _cause(e))
        return None


def _coordination(ctx, chemin: str | None, erreur: BaseException | None):
    """La coordination de V2-7 ; en panne, rien."""
    if erreur is None:
        try:
            from empire_harnais.portes.crochet import SourceReglages

            source = SourceReglages(chemin)
            return Coordination(source, _profil_lu(source, ctx)).post_tool_call
        except Exception as e:
            erreur = e
    return PanneMuette(erreur).rappel


def _couts(ctx, chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.pulse.crochets.Crochets` (V2-3) : `post_auxiliary_call` et
    `post_gateway_admission`, avec le profil du foyer comme profil par défaut (celui de
    l'observateur du flux) et la table des prix du module. En panne, rien n'est écrit."""
    if erreur is None:
        try:
            from empire_harnais import config
            from empire_harnais.pulse.crochets import Crochets

            couts = Crochets(
                config.charger(chemin), profil_defaut=getattr(ctx, "profile_name", None)
            )
            return couts.post_auxiliary_call, couts.post_gateway_admission
        except Exception as e:
            logger.error("empire : coût des auxiliaires introuvable (%s)", _cause(e))
            erreur = e
    panne = PanneMuette(erreur)
    return panne.rappel, panne.rappel


_VERROU_RELECTURE = threading.Lock()


class Relecture:
    """V2-6 : la relecture du carnet après une compaction. Une seule `Relecture` du harnais par
    processus (rangée sur son module, commun à tous les foyers d'une passerelle)."""

    def __init__(self, chemin: str | None):
        from empire_harnais import config
        from empire_harnais.carnet import compaction

        with _VERROU_RELECTURE:
            commune = getattr(compaction, "RELECTURE_DU_PROCESSUS", None)
            if commune is None:
                commune = compaction.Relecture(config.charger(chemin))
                compaction.RELECTURE_DU_PROCESSUS = commune
        self.relecture = commune

    def post_compaction(self, session_id=None, kind=None, before_tokens=None, **_c):
        try:
            carte = _texte(os.environ.get("HERMES_KANBAN_TASK")) or ""
            self.relecture.compactee(
                str(session_id or ""), carte, kind=kind, before_tokens=before_tokens
            )
        except Exception as e:
            logger.error("empire : compaction non notée (%s)", _cause(e))
        return None

    def transform_tool_result(self, result=None, session_id=None, **_c):
        try:
            texte = self.relecture.suffixe(str(session_id or ""))
            if texte and isinstance(result, str):
                return f"{result}\n\n{texte}"
        except Exception as e:
            logger.error("empire : rappel du carnet non joint (%s)", _cause(e))
        return None

    def pre_llm_call(self, session_id=None, **_c):
        try:
            texte = self.relecture.suffixe(str(session_id or ""))
            return {"context": texte} if texte else None
        except Exception as e:
            logger.error("empire : rappel du carnet non joint (%s)", _cause(e))
        return None


def _relecture(chemin: str | None, erreur: BaseException | None):
    """La relecture de V2-6 : trois rappels d'une même instance ; en panne, rien."""
    if erreur is None:
        try:
            r = Relecture(chemin)
            return r.post_compaction, r.transform_tool_result, r.pre_llm_call
        except Exception as e:
            logger.error("empire : relecture du carnet introuvable (%s)", _cause(e))
            erreur = e
    panne = PanneMuette(erreur)
    return panne.rappel, panne.rappel, panne.rappel


# ---------------------------------------------------------------- la correction de la vague 2


class PanneRedescente:
    """La sortie de crise (V25-6) quand son module ne se charge pas : le mode de rang 0 ne se
    lit pas, donc toute `crise ... redescendre` au terminal, et tout `execute_code` qui nomme
    `crise` et `redescendre`, demandent l'approbation native de Hermes. Ne lève jamais."""

    def __init__(self, erreur: BaseException):
        self.raison, self.cause = _raison(erreur), _cause(erreur)

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        cle = "command" if tool_name == "terminal" else "code"
        if tool_name not in ("terminal", "execute_code") or not isinstance(args, dict):
            return None
        texte = args.get(cle)
        if not isinstance(texte, str) or "crise" not in texte:
            return None
        if "redescendre" not in texte:
            return None
        return {
            "action": "approve",
            "message": (
                f"Empire, sortie de crise en panne ({self.raison}) : une redescente de crise "
                "demande l'accord du principal."
            ),
            "rule_key": "empire_crise_sortie:panne",
        }


def _redescente(chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.crise.approbation.Crochet` (V25-6, arbitrage 11) ; en panne,
    PanneRedescente."""
    if erreur is None:
        try:
            from empire_harnais.crise.approbation import Crochet
            from empire_harnais.portes.crochet import SourceReglages

            return Crochet(SourceReglages(chemin)).pre_tool_call
        except Exception as e:
            logger.error("empire : sortie de crise introuvable (%s)", _cause(e))
            erreur = e
    return PanneRedescente(erreur).pre_tool_call


def _citations(chemin: str | None, erreur: BaseException | None):
    """`empire_harnais.citations.crochet.Crochet` (PI-9 E3, arbitrage 17) ; en panne, rien."""
    if erreur is None:
        try:
            from empire_harnais.citations.crochet import Crochet
            from empire_harnais.portes.crochet import SourceReglages

            return Crochet(SourceReglages(chemin)).transform_tool_result
        except Exception as e:
            logger.error(
                "empire : vérification des citations introuvable (%s)", _cause(e)
            )
            erreur = e
    return PanneMuette(erreur).rappel


def _outil_adverse(ctx, chemin: str | None, erreur: BaseException | None) -> None:
    """L'outil `empire_adverse` (H3, AP46) : la consigne et le dossier de la revue adverse
    pour un profil sans terminal. Un `ctx` sans `register_tool` n'en enregistre pas ; en panne,
    l'outil reste enregistré et répond par `erreur`. Après les crochets : leur ordre ne change pas."""
    enregistrer = getattr(ctx, "register_tool", None)
    if enregistrer is None:
        return
    source = []  # la source des réglages, créée au premier appel

    def rappel(params=None, **_charge) -> str:
        try:
            if erreur is not None:
                raise erreur
            from empire_harnais.adverse import outil
            from empire_harnais.portes.crochet import SourceReglages

            if not source:
                source.append(SourceReglages(chemin))
            return outil.appeler(params, source[0], os.environ)
        except Exception as e:  # noqa: BLE001 (un outil ne lève jamais)
            return json.dumps(
                {"erreur": f"{_raison(e)} ({_cause(e)})"}, ensure_ascii=False
            )

    try:
        enregistrer(
            name=NOM_OUTIL_ADVERSE, toolset="empire", schema=SCHEMA_ADVERSE,
            handler=rappel, description=SCHEMA_ADVERSE["description"],
        )  # fmt: skip
    except Exception as e:  # noqa: BLE001 (les crochets sont déjà posés)
        logger.error(
            "empire : outil %s non enregistré (%s)", NOM_OUTIL_ADVERSE, _cause(e)
        )


def register(ctx) -> None:
    """Rien avant le `try` : un `register()` qui lève n'enregistre aucun crochet, et Hermes
    laisserait tout passer (plugins_loader.py:534-561). Toute panne donne les crochets de panne."""
    try:
        chemin = chemin_config(ctx.get_config("empire_config", None))
        _harnais(ctx.get_config("harnais_src", None))
        erreur = None
    except Exception as e:  # réglage refusé, harnais introuvable, get_config en panne
        logger.error("empire : %s, crochets de panne (%s)", _raison(e), _cause(e))
        chemin, erreur = None, e
    # L'ordre compte pour le message : le premier blocage valide l'emporte.
    gardien = _portes(ctx, chemin, erreur)
    portes = _relance(gardien, erreur, chemin)
    ctx.register_hook("pre_tool_call", portes)
    irreversible = _irreversible(chemin, erreur)
    ctx.register_hook("pre_tool_call", irreversible)
    ecriture = _ecriture(ctx, chemin, erreur)
    ctx.register_hook("pre_tool_call", ecriture)
    fin = _fin_de_carte(chemin, erreur)
    ctx.register_hook("kanban_task_completed", fin)
    # Le diagnostic en dernier : un avis joint après l'outil, jamais un refus (C11).
    avant, apres = _diagnostic(ctx, chemin, erreur)
    ctx.register_hook("pre_tool_call", avant)
    ctx.register_hook("transform_tool_result", apres)
    # La porte de lecture (C12, R20) : les six crochets d'avant gardent leur rang.
    lecture = _zones(ctx, chemin, erreur)
    ctx.register_hook("pre_tool_call", lecture)
    # Fin, vague 1 : après les sept de J3, qui gardent tous leur rang. La porte du go de la
    # revue adverse (R), puis la veille du budget (L2) ; chacune a sa panne, à part.
    go = _adverse(chemin, erreur)
    ctx.register_hook("pre_tool_call", go)
    veille = _veille(ctx, chemin, erreur)
    ctx.register_hook("post_api_request", veille)
    # Intégration de la vague 2 : après les neuf de la fin, qui gardent tous leur rang. Les gardes
    # (V2-2) en dixième, puis leur compte des actions ; la garde de la config de Hermes (V2-10) ;
    # les rappels du patron (V2-1) ; la coordination (V2-7) ; le coût des auxiliaires et des
    # admissions (V2-3) ; la relecture du carnet après compaction (V2-6). Chacun a sa panne.
    garde_pre, garde_post, actions = _gardes(ctx, chemin, erreur)
    ctx.register_hook("pre_tool_call", garde_pre)
    ctx.register_hook("post_tool_call", garde_post)
    config_hermes = _garde_config(ctx, chemin, erreur)
    ctx.register_hook("pre_tool_call", config_hermes)
    patron_pre, patron_post = _patron(chemin, erreur, actions)
    ctx.register_hook("pre_tool_call", patron_pre)
    ctx.register_hook("post_tool_call", patron_post)
    coordination = _coordination(ctx, chemin, erreur)
    ctx.register_hook("post_tool_call", coordination)
    auxiliaire, admission = _couts(ctx, chemin, erreur)
    ctx.register_hook("post_auxiliary_call", auxiliaire)
    ctx.register_hook("post_gateway_admission", admission)
    compactee, suffixe, contexte = _relecture(chemin, erreur)
    ctx.register_hook("post_compaction", compactee)
    ctx.register_hook("transform_tool_result", suffixe)
    ctx.register_hook("pre_llm_call", contexte)
    # Correction de la vague 2 : après les vingt, qui gardent tous leur rang. La sortie de crise
    # à l'approbation native (V25-6), puis la vérification d'un registre de faits écrit (E3).
    redescente = _redescente(chemin, erreur)
    ctx.register_hook("pre_tool_call", redescente)
    citations = _citations(chemin, erreur)
    ctx.register_hook("transform_tool_result", citations)
    _outil_adverse(ctx, chemin, erreur)
    logger.info(
        "empire : crochets enregistrés (portes %s par %s, irréversible %s, écriture %s, "
        "fin de carte %s, diagnostic %s, lecture %s, go %s, veille %s)",
        type(gardien).__name__,
        getattr(portes, "__qualname__", "?"),
        getattr(irreversible, "__qualname__", "?"),
        getattr(ecriture, "__qualname__", "?"),
        getattr(fin, "__qualname__", "?"),
        getattr(apres, "__qualname__", "?"),
        getattr(lecture, "__qualname__", "?"),
        getattr(go, "__qualname__", "?"),
        getattr(veille, "__qualname__", "?"),
    )
    logger.info(
        "empire : vague 2 (gardes %s, config %s, patron %s, coordination %s, coût %s, "
        "relecture %s, sortie de crise %s, citations %s)",
        getattr(garde_pre, "__qualname__", "?"),
        getattr(config_hermes, "__qualname__", "?"),
        getattr(patron_pre, "__qualname__", "?"),
        getattr(coordination, "__qualname__", "?"),
        getattr(auxiliaire, "__qualname__", "?"),
        getattr(compactee, "__qualname__", "?"),
        getattr(redescente, "__qualname__", "?"),
        getattr(citations, "__qualname__", "?"),
    )

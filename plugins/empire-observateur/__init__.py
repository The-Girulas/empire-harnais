"""empire-observateur : écrit le flux d'événements de l'Empire (paquet A3 du chantier).

Plugin général de Hermes v0.22.5 : un dossier avec `plugin.yaml` et `register(ctx)`
(website/docs/user-guide/features/plugins.md:19-91), activé par profil dans
`plugins.enabled` (plugins.md:169-176). Il ne fait qu'observer : aucun crochet ne rend de
valeur, aucun ne bloque, et chaque erreur est journalisée sans casser la session.

Il est distinct de `flux-empire` (onglet du tableau de bord qui sert `pulse.json`).

Réglages du plugin, lus par `ctx.get_config` dans `plugins.entries.empire-observateur.settings`
(hermes_cli/plugins.py:265-275), à poser AVANT d'activer le plugin (lus dans `register()`) :
- `harnais_src` : dossier `src` du dépôt empire-harnais, ajouté au chemin d'import si le
  paquet `empire_harnais` n'est pas installé dans l'environnement de la passerelle. Posé, il
  doit être l'origine du harnais du processus ;
- `empire_config` : chemin ABSOLU de empire.yaml ; absent, l'instance
  `~/.config/empire/empire.yaml`. Jamais `./empire.yaml` du répertoire courant.
Les mêmes règles que le plugin `empire`, recopiées ici : un plugin ne peut rien importer de
l'autre, et la résolution doit tenir quand le harnais manque
(tests/portes/test_reglages_du_plugin.py les compare).

Une passerelle partagée (V1) : l'observateur du flux est une instance par `register()`, donc
par foyer ; ses réglages sont les siens, jamais ceux du dernier profil chargé.

Le repli. Un `register()` qui lève n'enregistre rien (hermes_cli/plugins_loader.py:534-561) :
rien avant son `try`. Harnais introuvable, réglage refusé ou `get_config` en panne : les sept
crochets de panne (`PanneFlux`) sont enregistrés. Ils ne bloquent rien et n'écrivent rien au
flux ; ils disent la panne au journal, à l'enregistrement puis au premier appel de chaque
crochet. Le flux de cette séance est perdu (rien ne le rattrape, sauf les changements d'état des
cartes, que le prochain tic sain, ou `empire flux kanban`, relit dans task_events).

Le tic (W2). `on_kanban_dispatch_tick` part dans le processus qui fait tourner le dispatcher du
Tableau, une fois par board et par tic (hermes_cli/kanban_db_dispatch.py:2020-2037) : la
passerelle, sous son profil de lancement (`default` en production). Activé sur ce profil, le
plugin fait passer le lecteur de task_events et l'observateur à chaque tic, sans lancement à la
main et sans appel de modèle (empire_harnais/flux/tic.py). Sur un autre profil, ce crochet ne
reçoit rien : un worker ou un profil servi ne tique pas.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

CROCHETS = (
    "post_tool_call",
    "subagent_start",
    "subagent_stop",
    "on_session_finalize",
    # Ajouts de B5 : un appel de modèle (prépare R45), une réponse d'approbation (R23).
    "post_api_request",
    "post_approval_response",
    # Ajout de W2 : le tic du dispatcher fait tourner seuls le lecteur de task_events et
    # l'observateur (R23, R60, R62 ; empire_harnais/flux/tic.py).
    "on_kanban_dispatch_tick",
)
SRC_DEFAUT = "~/src/empire-harnais/src"
CONFIG_INSTANCE = "~/.config/empire/empire.yaml"


class ReglageRefuse(ValueError):
    """Un réglage du plugin refusé, nommé (voir le plugin `empire`)."""


def chemin_config(brut) -> str:
    """`empire_config` absolu (ou `~/...`), sinon l'instance ; relatif, vide ou d'un autre
    type : refusé. Jamais `./empire.yaml` du répertoire courant."""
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
    """Le harnais du processus vient-il du `harnais_src` demandé ?"""
    voulu = Path(os.path.expanduser(str(demande))).resolve()
    charge = Path(origine).resolve()
    if voulu != charge:
        raise ReglageRefuse(
            f"harnais déjà chargé dans ce processus depuis {charge} ; "
            f"harnais_src {voulu} refusé (un seul harnais par processus)"
        )


def _module_crochets(src_demande):
    """Le module des crochets du harnais, installé ou pris dans `harnais_src`."""
    try:
        from empire_harnais.flux import crochets
    except ImportError:
        src = src_demande or os.environ.get("EMPIRE_HARNAIS_SRC") or SRC_DEFAUT
        chemin = str(Path(os.path.expanduser(str(src))))
        if chemin not in sys.path:
            sys.path.append(chemin)
        from empire_harnais.flux import crochets
    if src_demande:
        import empire_harnais

        verifier_origine(src_demande, Path(empire_harnais.__file__).parent.parent)
    return crochets


class PanneFlux:
    """Les crochets du flux quand le plugin ne se règle pas : rien n'est bloqué ni écrit ; la
    panne est dite au journal, une fois par crochet."""

    def __init__(self, erreur: BaseException):
        self.cause = f"{type(erreur).__name__} : {str(erreur)[:400]}"
        self._dits: set[str] = set()
        self._verrou = threading.Lock()

    def _dire(self, crochet: str) -> None:
        with self._verrou:
            if crochet in self._dits:
                return
            self._dits.add(crochet)
        logger.error(
            "empire-observateur en panne : %s non écrit au flux (%s)",
            crochet,
            self.cause,
        )

    def post_tool_call(self, **_charge) -> None:
        self._dire("post_tool_call")

    def subagent_start(self, **_charge) -> None:
        self._dire("subagent_start")

    def subagent_stop(self, **_charge) -> None:
        self._dire("subagent_stop")

    def on_session_finalize(self, **_charge) -> None:
        self._dire("on_session_finalize")

    def post_api_request(self, **_charge) -> None:
        self._dire("post_api_request")

    def post_approval_response(self, **_charge) -> None:
        self._dire("post_approval_response")

    def on_kanban_dispatch_tick(self, **_charge) -> None:
        self._dire("on_kanban_dispatch_tick")


def _observateur(ctx):
    """L'observateur du flux de ce profil, ou ses crochets de panne."""
    try:
        chemin = chemin_config(ctx.get_config("empire_config", None))
        crochets = _module_crochets(ctx.get_config("harnais_src", None))
        return crochets.Observateur.depuis_reglages(
            chemin, profil_defaut=ctx.profile_name
        )
    except Exception as e:  # réglage refusé, harnais introuvable, get_config en panne
        panne = PanneFlux(e)
        logger.error("empire-observateur en panne, flux non écrit (%s)", panne.cause)
        return panne


def register(ctx) -> None:
    try:
        observateur = _observateur(ctx)
    except (
        Exception
    ) as e:  # filet : `_observateur` ne lève pas, mais rien ne doit passer
        observateur = PanneFlux(e)
    for nom in CROCHETS:
        ctx.register_hook(nom, getattr(observateur, nom))
    logger.info(
        "empire-observateur : %d crochets enregistrés (%s)",
        len(CROCHETS),
        type(observateur).__name__,
    )

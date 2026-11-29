"""Les crochets de l'observateur : une charge utile de Hermes devient une ligne du flux.

Seuls des noms et des nombres sortent de la charge : jamais `args`, `result`,
`error_message`, `child_goal`, `child_summary` ni `tool_call_history`. Chaque crochet est
fail-open : une erreur se journalise une fois et ne casse jamais la session Hermes (Hermes
attrape aussi les exceptions des crochets, website/docs/developer-guide/observer-hooks.md:54-55).

Charges utiles (Hermes v0.22.5) :
- post_tool_call : model_tools.py:674-696 (statuts : observer-hooks.md:187-197, où "blocked"
  ne désigne que le blocage par un crochet pre_tool_call, ligne 193 ; model_tools.py:941-944) ;
- subagent_start : tools/delegate_tool.py:352-359 ;
- subagent_stop : tools/delegate_tool_results.py:380-389 ;
- on_session_finalize : hermes_cli/lifecycle.py:81-97 (et non on_session_end, qui part à
  chaque run_conversation, observer-hooks.md:99, 107-109).

Les refus d'approbation. L'outil refusé rend le refus dans son résultat, émis sans statut
(model_tools.py:959 ; agent/tool_executor.py:1389, 1828 par agent/inline_tool_executors.py:46-58) :
Hermes tire alors "error" de la clé `error` du résultat (model_tools.py:656-661, 689-690).
- terminal : seul outil dont le résultat porte "status": "blocked", pour le refus
  d'approbation (tools/terminal_tool.py:1033-1039, 1106), le dossier de travail refusé (1401)
  et la mutation git du dépôt de Hermes (tools/terminal_tool_guards.py:62-64, 368). Cette clé
  seule, comparée à une constante et jamais recopiée, le rend au statut de `blocked`.
- execute_code : {"status": "error", "error": ...} (tools/code_execution_tool.py:530-535,
  775-777), les clés d'une erreur ordinaire (ligne 542). `user_summary` n'y vient que d'un
  refus : ce refus-là s'écrit « bloque » (parade de R23, branchée par B5b,
  `appels.refus_sans_personne`). Il manque au refus du juge automatique sans humain
  (tools/approval.py:786-793) : celui-là porte la marque ci-dessous.
- computer_use : {"error": ..., "action": ...} (tools/computer_use/tool.py:404).
- write_file et patch vers la config SSH : {"error": ...}
  (tools/file_tools_write_guards.py:359-404 ; tools/file_tools.py:877-884, 979-981 ;
  tools/registry.py:1075-1078).
La marque des refus (W2, R23). Ces refus n'ont aucune clé propre, mais chaque gabarit de refus
des portes d'approbation de Hermes s'ouvre par la constante « BLOCKED » : gabarits des portes
(tools/approval.py:712-760), refus sans personne (`block_message`, 618-620 ; `_denied`
d'execute_code, 1250 ; règles de plugins, 1139-1146), juge sans personne (788-793), config SSH
et fichier d'instructions protégé (tools/file_tools_write_guards.py:273, 379). Le préfixe de la
clé `error`, comparé aux constantes de `flux.prefixes_refus` et jamais recopié
(`appels.refus_par_message`), fait écrire « bloque ». Relevé figé dans le code installé par
tests/flux/test_refus_bloque.py (AST), et les vrais refus de computer_use (cron), de write_file
vers la config SSH (-q) et du juge (sans personne) passent par le vrai post_tool_call dans
tests/flux/hermes_reel.py (emettre_vrais_refus_hors_terminal). Reste « erreur », voici pourquoi :
une approbation en attente (`_pending_result`, tools/approval.py:567-600) n'est pas un refus,
l'appel attend une personne, et son message ne porte pas la marque.

Modèle, tokens et coût de la session : seulement en fin de session et de sous-agent, lus dans
state.db ; les sessions de cron n'en ont pas (voir le MANQUE écrit dans sessions.py, et
`empire flux couts-cron`, J2).

Ajouts de B5 et B5b (flux/appels.py) : post_api_request, une ligne par appel de modèle de la
boucle principale, cron compris (modèle, fournisseur, tokens et durée ; Hermes ne donne pas le
coût) ; et post_approval_response, qui écrit en `bloque` le refus d'approbation qu'une
personne (CLI, passerelle) ou le juge automatique prononce : le crochet ne part que là
(émetteurs sourcés dans appels.py). Pour un refus sans personne, ce crochet ne peut rien, voici
pourquoi (impossible) : en cron (HERMES_CRON_SESSION), en -q (chaque worker du Tableau) et sur
une plateforme sans personne, le garde refuse sans émettre aucun crochet, `_denied` pour
execute_code (tools/approval.py:1247-1253), `_blocked` pour les autres (approval.py:1004-1013,
1026) : 0 ligne par post_approval_response (figé par tests/flux/test_hermes_reel.py). La parade
de R23, branchée par B5b dans `_statut_hermes_outil` : `appels.refus_sans_personne` reconnaît le
refus d'execute_code dans le résultat que voit post_tool_call, qui l'écrit alors « bloque ». Les
refus `_blocked` s'écrivent « bloque » par leur marque (W2, ci-dessus).

Ajout de W2 : `on_kanban_dispatch_tick`, le tic du dispatcher, qui fait tourner seuls le lecteur
de task_events et l'observateur (flux/tic.py).

Ajout de J2 (A4-8) : la ligne `appel_modele` reçoit `cout_usd`, calculé par la formule de Hermes
et une table de prix (`empire_harnais.evaluateur`), à partir des seules catégories de `usage`.
La table est celle du module, ou le fichier `prix` donné à l'observateur ; elle ne passe par
aucune clé d'empire.yaml (arbitrage A4). Un modèle sans prix, ou une catégorie non nulle sans
prix : aucun coût, jamais zéro. Une table illisible : aucun coût, et le journal le dit une fois.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any

from empire_harnais import config
from empire_harnais.evaluateur.cout import charger_table, cout_appel
from empire_harnais.flux import appels, contexte
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import ecrire
from empire_harnais.flux.sessions import usage_session
from empire_harnais.flux.tic import Tic

logger = logging.getLogger(__name__)

INCONNU = "inconnu"


def _statut(table: Any, valeur: Any) -> str:
    """Le statut du flux pour une valeur de Hermes ; `inconnu` si elle n'est pas dans la table."""
    if isinstance(table, dict) and isinstance(valeur, str):
        return table.get(valeur, INCONNU)
    return INCONNU


def _refus_d_approbation(resultat: Any) -> bool:
    """Vrai si le résultat de l'outil est un refus du terminal : un objet JSON dont la clé
    `status` vaut "blocked" (tools/terminal_tool.py:1106, 1401 ; terminal_tool_guards.py:368).
    Seule cette clé est lue, comparée à une constante, jamais recopiée ; un résultat illisible
    rend faux, sans lever. Les refus des autres outils n'ont pas cette clé (docstring du module)."""
    if isinstance(resultat, str):
        try:
            resultat = json.loads(resultat)
        except (ValueError, RecursionError):
            return False
    return isinstance(resultat, dict) and resultat.get("status") == "blocked"


def _statut_hermes_outil(charge: dict[str, Any], prefixes: Any = ()) -> Any:
    """Le statut de Hermes, corrigé pour un refus d'approbation : celui-ci arrive en "error",
    car `_tool_result_observer_fields` (model_tools.py:656-661) voit la clé `error` du
    résultat avant sa clé `status` ; on le rend à "blocked". Trois refus se reconnaissent : celui
    du terminal (`status` "blocked"), celui d'execute_code (`user_summary`, parade de R23,
    `appels.refus_sans_personne`) et tout refus marqué (`error` ouvert par un préfixe de
    `flux.prefixes_refus`, W2, `appels.refus_par_message`)."""
    statut = charge.get("status")
    if statut != "error":
        return statut
    resultat = charge.get("result")
    if (
        _refus_d_approbation(resultat)
        or appels.refus_sans_personne(charge.get("tool_name"), resultat)
        or appels.refus_par_message(resultat, prefixes)
    ):
        return "blocked"
    return statut


def depuis_post_tool_call(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    statuts = config.valeur(reglages, "flux.statuts_outil", {})
    prefixes = config.valeur(reglages, "flux.prefixes_refus", [])
    evenement: dict[str, Any] = {
        "type": "outil",
        "statut": _statut(statuts, _statut_hermes_outil(charge, prefixes)),
        "source": "post_tool_call",
    }
    duree = charge.get("duration_ms")
    if isinstance(duree, int) and not isinstance(duree, bool) and duree >= 0:
        evenement["duree_ms"] = duree
    if isinstance(charge.get("tool_name"), str) and charge["tool_name"]:
        evenement["outil"] = charge["tool_name"]
    return evenement


def depuis_subagent_start(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    del (
        charge,
        reglages,
    )  # rien de la charge ne passe : le but de l'enfant est du contenu
    return {"type": "sous_agent", "statut": "demarre", "source": "subagent_start"}


def depuis_subagent_stop(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    statuts = config.valeur(reglages, "flux.statuts_sous_agent", {})
    evenement: dict[str, Any] = {
        "type": "sous_agent",
        "statut": _statut(statuts, charge.get("child_status")),
        "source": "subagent_stop",
    }
    duree = charge.get("duration_ms")
    if isinstance(duree, int) and not isinstance(duree, bool) and duree >= 0:
        evenement["duree_ms"] = duree
    return evenement


def depuis_on_session_finalize(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    del charge, reglages
    return {"type": "session", "statut": "finalisee", "source": "on_session_finalize"}


_NON_LUE = object()


class Observateur:
    """Les crochets du plugin empire-observateur, liés à des réglages."""

    def __init__(
        self,
        reglages: dict[str, Any] | None,
        *,
        profil_defaut: str | None = None,
        prix: str | os.PathLike | None = None,
    ):
        """`reglages=None` : observateur éteint (réglages illisibles), il n'écrit rien.
        `prix` : le chemin d'une table des prix ; None, la table du module (A4-8)."""
        self.reglages = reglages
        self.profil_defaut = profil_defaut
        self._erreurs_vues: set[str] = set()
        self.tic = Tic(reglages)
        self._prix = prix
        self._table: Any = _NON_LUE
        self._verrou_table = threading.Lock()

    @classmethod
    def depuis_reglages(
        cls,
        chemin: str | None = None,
        *,
        profil_defaut: str | None = None,
        prix: str | os.PathLike | None = None,
    ) -> Observateur:
        """Charge empire.yaml ; s'il est illisible ou refusé, l'observateur reste éteint et le
        dit une fois : il n'écrit jamais vers des chemins par défaut à la place des voulus."""
        try:
            reglages = config.charger(chemin)
        except Exception as exc:
            logger.warning("empire-observateur éteint : réglages illisibles (%s)", exc)
            reglages = None
        return cls(reglages, profil_defaut=profil_defaut, prix=prix)

    def _table_des_prix(self) -> Any:
        """La table des prix, lue une fois ; illisible, None, et le journal le dit une fois."""
        with self._verrou_table:
            if self._table is _NON_LUE:
                try:
                    self._table = charger_table(self._prix)
                except Exception as exc:
                    self._table = None
                    logger.warning(
                        "empire-observateur : table des prix illisible, aucun coût au flux (%s)",
                        exc,
                    )
            return self._table

    def _appel_modele(
        self, charge: dict[str, Any], reglages: dict[str, Any]
    ) -> dict[str, Any]:
        """La ligne `appel_modele`, plus `cout_usd` tiré des catégories de `usage` et du
        modèle de la ligne ; rien d'autre de la charge n'est lu (A4-8)."""
        evenement = appels.depuis_post_api_request(charge, reglages)
        if "modele" not in evenement:
            return evenement
        table = self._table_des_prix()
        if table is None:
            return evenement
        cout = cout_appel(
            usage=charge.get("usage"), modele=evenement["modele"], table=table
        )
        if cout is not None:
            evenement["cout_usd"] = cout
        return evenement

    @property
    def actif(self) -> bool:
        return self.reglages is not None

    def _contexte(self) -> dict[str, Any]:
        racine = rg.dossier_hermes(self.reglages)
        champs: dict[str, Any] = {}
        nom = contexte.profil(racine, os.environ, self.profil_defaut)
        if nom:
            champs["profil"] = nom
        champs.update(contexte.carte_et_board(os.environ))
        return champs

    def _usage(self, session_id: Any) -> dict[str, Any]:
        if not config.valeur(self.reglages, "flux.enrichir_sessions", True):
            return {}
        if not isinstance(session_id, str):
            return {}
        state_db = contexte.hermes_home(rg.dossier_hermes(self.reglages)) / "state.db"
        delai = rg.attente_verrou_ms(self.reglages)
        # V2-12 : la base se lit sur une copie privée, réglée par bases.copie.
        return usage_session(state_db, session_id, delai, reglages=self.reglages)

    def _observer(
        self, conversion: Any, charge: dict[str, Any], cle_session: str | None = None
    ) -> None:
        """Convertit, ajoute contexte et usage, écrit ; tout sous un seul `try`, et une erreur
        donnée ne se journalise qu'une fois (un crochet ne casse jamais la session)."""
        if self.reglages is None:
            return
        try:
            complet = {**self._contexte(), **conversion(charge, self.reglages)}
            if cle_session is not None:
                complet.update(self._usage(charge.get(cle_session)))
            ecrire(complet, self.reglages)
        except Exception as exc:
            cle = f"{type(exc).__name__}:{exc}"
            if cle not in self._erreurs_vues:
                self._erreurs_vues.add(cle)
                logger.warning(
                    "empire-observateur : ligne du flux non écrite (%s)", exc
                )

    def post_tool_call(self, **charge: Any) -> None:
        self._observer(depuis_post_tool_call, charge)

    def subagent_start(self, **charge: Any) -> None:
        self._observer(depuis_subagent_start, charge)

    def subagent_stop(self, **charge: Any) -> None:
        self._observer(depuis_subagent_stop, charge, "child_session_id")

    def on_session_finalize(self, **charge: Any) -> None:
        self._observer(depuis_on_session_finalize, charge, "session_id")

    # Ajouts de B5 (flux/appels.py) : un appel de modèle, une réponse d'approbation.
    def post_api_request(self, **charge: Any) -> None:
        if self.reglages is None:
            return
        if not config.valeur(self.reglages, "flux.appels_modele", True):
            return
        self._observer(self._appel_modele, charge)

    def post_approval_response(self, **charge: Any) -> None:
        self._observer(appels.depuis_post_approval_response, charge)

    # Ajout de W2 (flux/tic.py) : le tic du dispatcher fait tourner seuls le lecteur et
    # l'observateur. Rien de la charge n'est écrit ; seuls `board` et `dry_run` sont lus.
    def on_kanban_dispatch_tick(self, **charge: Any) -> None:
        self.tic(**charge)

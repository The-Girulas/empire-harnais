"""Modèle, tokens et coût d'une session, lus dans la state.db de Hermes, en lecture seule.

Aucun crochet du flux ne porte le coût : `on_session_finalize` n'a que session_id, platform
et reason (hermes_cli/lifecycle.py:81-97) ; `subagent_stop` retire `_child_cost_usd` avant
l'appel (tools/delegate_tool_results.py:370-389). La table `sessions` de
`<HERMES_HOME>/state.db` (hermes_state.py:180) tient les totaux par session
(hermes_state_common.py:461-499 : model, input_tokens, output_tokens, cache_read_tokens,
cache_write_tokens, estimated_cost_usd, actual_cost_usd).

MANQUE (écrit ici, à traiter en vague 2) : le coût des sessions de cron n'atteint pas le flux.
- Le modèle, les tokens et le coût ne s'ajoutent qu'à `on_session_finalize` et `subagent_stop`.
  Or aucun fichier de `cron/` n'appelle `finalize_session` ni n'émet `on_session_finalize`
  (relevé dans le code installé : tests/flux/test_sessions.py). Les émetteurs sont la
  passerelle (gateway/run_shutdown_session_end.py:66-68), la CLI, la TUI
  (tui_gateway/session_lifecycle.py:476) et oneshot (hermes_cli/oneshot.py:647-649), tous
  par hermes_cli/lifecycle.py:81-97.
- Le cron fait l'essentiel des sessions : 1052 des 1164 de la table `sessions` (relevé le
  28 octobre 2026 sur une copie de ~/.hermes/state.db, colonne `source`). Leurs modèle,
  tokens et coût restent dans state.db et n'arrivent jamais au flux.
- `post_api_request` porte `model` et `usage` à chaque appel de modèle
  (agent/turn_response_intake.py:67-97), mais aussi du contenu (`response`,
  `assistant_message`) : un crochet qui ne lirait que `model` et `usage` est pour la vague 2
  (décision du pilote, R45). Il n'est pas branché ici.
- Le plugin `costtrack` (~/.hermes/plugins/costtrack/dashboard/plugin_api.py:4, 10) n'est
  qu'un onglet du tableau de bord : il lit ~/.hermes/cost-log.jsonl, des totaux agrégés
  (key_usage, burn_15m), sans session, sans modèle. Il ne peut pas nourrir le flux.

Ce que J2 en fait (A4-8, A4-9) : le crochet `post_api_request` est branché (flux/appels.py) et
l'observateur donne à chaque appel, cron compris, un `cout_usd` tiré de la table des prix ; le
coût des sessions de cron se lit dans la state.db par `empire flux couts-cron`
(`empire_harnais.evaluateur.sessions_cron`), sans passer par le flux.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from empire_harnais.cartes.commun import hermes, lire_copie

REQUETE = (
    "SELECT model, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, "
    "estimated_cost_usd, actual_cost_usd FROM sessions WHERE id = ?"
)


def ouvrir_lecture_seule(chemin: Path, delai_ms: int) -> sqlite3.Connection:
    """Connexion SQLite en mode `ro` : la base n'est jamais ouverte en écriture."""
    uri = f"file:{chemin}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=max(delai_ms, 0) / 1000)
    con.execute(f"PRAGMA busy_timeout = {int(max(delai_ms, 0))}")
    return con


def _entier(valeur: Any) -> int:
    return int(valeur) if isinstance(valeur, (int, float)) and valeur > 0 else 0


def usage_session(
    state_db: Path,
    session_id: str | None,
    delai_ms: int = 200,
    *,
    reglages: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Champs du flux tirés de la session ; vide si la base ou la ligne manque.

    tokens_entree suit `CanonicalUsage.prompt_tokens` (entrée, plus cache lu et écrit,
    agent/usage_pricing.py:75-77) ; le coût réel l'emporte sur l'estimé.

    La base se lit par copie privée hors de `chemins.hermes` (cartes/commun.py, `copie_privee`),
    jamais en place : le `-shm` d'une base en WAL n'est ni créé ni récrit. Une copie refusée
    (plafond, réglage fautif, dossier temporaire sous Hermes) rend `{}`.
    """
    if not session_id or not state_db.is_file():
        return {}
    try:
        garde = hermes(reglages) if reglages is not None else state_db.parent
        with lire_copie(
            state_db, delai_ms, reglages, prefixe="empire-usage-", garde=garde
        ) as con:
            ligne = con.execute(REQUETE, (session_id,)).fetchone()
    except (sqlite3.Error, OSError):
        return {}
    if ligne is None:
        return {}
    modele, entree, sortie, cache_lu, cache_ecrit, estime, reel = ligne
    champs: dict[str, Any] = {}
    if modele:
        champs["modele"] = str(modele)
    champs["tokens_entree"] = _entier(entree) + _entier(cache_lu) + _entier(cache_ecrit)
    champs["tokens_sortie"] = _entier(sortie)
    cout = reel if reel is not None else estime
    if isinstance(cout, (int, float)) and cout >= 0:
        champs["cout_usd"] = float(cout)
    return champs

"""Les sessions de cron d'une state.db de Hermes, lue en lecture seule : leur coût (J2, A4-9),
leurs heures, leur raison de fin et leur routine (J3, C4-1 à C4-3).

Le flux ne porte pas le coût d'une session de cron : aucun fichier de `cron/` n'émet
`on_session_finalize` (le manque écrit en J1, flux/sessions.py:10-23). La state.db le garde
par session : la table `sessions` (hermes_state_common.py:461-499 du Hermes installé) tient
`model` et les quatre comptes de jetons. Une session de cron a `source` à `cron`
(cron/scheduler.py:2531, `platform="cron"` ; agent/session_source.py:27-35).

Dix colonnes de `sessions` sont lues : `id`, `source`, `model`, `input_tokens`,
`output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `started_at`, `ended_at` et
`end_reason` (hermes_state_common.py:480-482). Dans `session_admissions`
(hermes_state_common.py:591-614), trois : `principal_id`, `request_id` et `target_session_id`.
Aucune autre table, hors le catalogue de SQLite ; jamais le prompt, le titre, les messages,
`payload_json`, `lineage_json`, ni `estimated_cost_usd` : le coût se refait par la formule et la
table d'A4-8. La base s'ouvre en `mode=ro` (flux/sessions.py:41-46) : elle n'est jamais écrite,
ni créée si elle manque.

Les heures : `started_at` et `ended_at` sont des secondes depuis l'époque, posées par
`time.time()` (hermes_state_sessions.py:475-481). `end_reason` vaut `cron_complete`, ou
`cron_incomplete_no_output` quand l'agent n'a rendu aucune réponse finale
(cron/scheduler.py:2182-2203).

La routine se tire par les deux voies de Hermes v0.22.5. La voie ancienne : l'identifiant
`cron_<routine>_<AAAAMMJJ>_<HHMMSS>` (hermes_state_keys.py:17, :55-58). La voie unifiée : la
ligne d'admission du principal `cron-owner`, dont `request_id` vaut `cron:<routine>:<exécution>`
avec un seul `:` après `cron:` (hermes_state_keys.py:15-22, :36-52). Une base sans table
`session_admissions` se lit par la seule voie ancienne.
"""

from __future__ import annotations

import math
import os
import re
import sqlite3
from datetime import UTC, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any

from empire_harnais.evaluateur.cout import Table, charger_table, cout_appel
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.sessions import ouvrir_lecture_seule

# La valeur de la colonne `source` d'une session de cron (et non une source du flux).
ORIGINE_CRON = "cron"
COMPTES = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")
REQUETE = (
    "SELECT id, source, model, input_tokens, output_tokens, cache_read_tokens, "
    "cache_write_tokens, started_at, ended_at, end_reason FROM sessions "
    "WHERE source = ? ORDER BY id"
)

# La voie unifiée (hermes_state_keys.py:15-16) ; la table peut manquer à une base ancienne.
PRINCIPAL_CRON = "cron-owner"
PREFIXE_REQUETE = "cron:"
TABLE_ADMISSIONS = "session_admissions"
REQUETE_TABLE = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?"
REQUETE_ADMISSIONS = (
    "SELECT request_id, target_session_id FROM session_admissions "
    "WHERE principal_id = ?"
)

# Le motif de Hermes, tel quel (hermes_state_keys.py:17).
IDENTIFIANT_ANCIEN = re.compile(r"^cron_(.+)_\d{8}_\d{6}$")
# Une raison de fin n'est recopiée qu'à la forme d'un identifiant : jamais un texte libre.
RAISON_FIN = re.compile(r"[a-z0-9_]{1,64}")
MILLIEME = Decimal("0.001")


def _date(valeur: Any) -> datetime | None:
    """Un horodatage de Hermes en date UTC ; None s'il manque ou ne se lit pas."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    if not math.isfinite(valeur):
        return None
    try:
        return datetime.fromtimestamp(valeur, UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _heures(debut: Any, fin: Any, raison: Any) -> dict[str, Any]:
    """`debut`, `fin`, `duree_s` et `raison_fin` d'une session (C4-1). `fin` et `duree_s`
    manquent si `ended_at` est nul ou antérieur à `started_at`."""
    heures: dict[str, Any] = {}
    date_debut = _date(debut)
    if date_debut is not None:
        heures["debut"] = date_debut.isoformat(timespec="seconds")
        date_fin = _date(fin)
        if date_fin is not None and fin >= debut:
            heures["fin"] = date_fin.isoformat(timespec="seconds")
            duree = (Decimal(str(fin)) - Decimal(str(debut))).quantize(
                MILLIEME, rounding=ROUND_HALF_EVEN
            )
            heures["duree_s"] = float(duree)
    if isinstance(raison, str) and RAISON_FIN.fullmatch(raison):
        heures["raison_fin"] = raison
    return heures


def routine_ancienne(ident: Any) -> str | None:
    """La routine d'un identifiant `cron_<routine>_<AAAAMMJJ>_<HHMMSS>`, sinon None."""
    trouve = IDENTIFIANT_ANCIEN.match(str(ident or ""))
    return trouve.group(1) if trouve else None


def routine_de_requete(requete: Any) -> str | None:
    """La routine d'un `request_id` `cron:<routine>:<exécution>` ; None s'il porte plus d'un
    `:` après `cron:`, ou une routine ou une exécution vide (hermes_state_keys.py:36-52)."""
    if not isinstance(requete, str) or not requete.startswith(PREFIXE_REQUETE):
        return None
    reste = requete[len(PREFIXE_REQUETE) :]
    if reste.count(":") != 1:
        return None
    routine, _, execution = reste.partition(":")
    return routine if routine and execution else None


def _routines_admises(con: sqlite3.Connection) -> dict[str, str]:
    """La routine de chaque session admise par le principal des routines (C4-2, voie unifiée).
    Une session dont les lignes nomment deux routines différentes n'en reçoit aucune."""
    if con.execute(REQUETE_TABLE, (TABLE_ADMISSIONS,)).fetchone() is None:
        return {}
    vues: dict[str, set[str]] = {}
    for requete, cible in con.execute(REQUETE_ADMISSIONS, (PRINCIPAL_CRON,)):
        routine = routine_de_requete(requete)
        if routine is not None and isinstance(cible, str):
            vues.setdefault(cible, set()).add(routine)
    return {cible: min(lot) for cible, lot in vues.items() if len(lot) == 1}


def _session(
    ligne: tuple[Any, ...], admises: dict[str, str], prix: Table
) -> dict[str, Any]:
    ident, _source, modele, *reste = ligne
    comptes = dict(zip(COMPTES, reste[: len(COMPTES)], strict=True))
    debut, fin, raison = reste[len(COMPTES) :]
    session: dict[str, Any] = {"id": ident, "modele": modele, **comptes}
    cout = cout_appel(usage=comptes, modele=modele, table=prix)
    if cout is not None:
        session["cout_usd"] = cout
    session.update(_heures(debut, fin, raison))
    routine = routine_ancienne(ident)
    if routine is None:
        routine = admises.get(ident)
    if routine is not None:
        session["routine"] = routine
    return session


def sessions_cron(
    state_db: str | os.PathLike,
    table: Table | None = None,
    *,
    attente_ms: int | None = None,
) -> list[dict[str, Any]]:
    """Les sessions de cron de la base, une par ligne : identifiant, modèle, les quatre comptes,
    `cout_usd` (absent si le coût est inconnu), `debut`, `fin`, `duree_s`, `raison_fin` et
    `routine` (chacune absente si elle ne se tire pas). `table=None` : la table du module ;
    `attente_ms=None` : le socle `bases.attente_verrou_ms`. Une base absente lève
    FileNotFoundError, sans la créer."""
    chemin = Path(state_db).expanduser()
    if not chemin.is_file():
        raise FileNotFoundError(f"base absente : {chemin}")
    prix = table if table is not None else charger_table()
    attente = attente_ms if attente_ms is not None else rg.attente_verrou_ms(None)
    con = ouvrir_lecture_seule(chemin, attente)
    try:
        lignes = con.execute(REQUETE, (ORIGINE_CRON,)).fetchall()
        admises = _routines_admises(con)
    finally:
        con.close()
    return [_session(ligne, admises, prix) for ligne in lignes]

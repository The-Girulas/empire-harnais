"""R-7 et R-8 : la porte du go, au `pre_tool_call` de `kanban_block`."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.controle._commun import masquer, motifs
from empire_harnais.flux.ecrire import IDENTIFIANT, ecrire

from .commun import Refus, norme
from .dossier import premiere_ligne
from .etat import dernier_retour, etat


class _Illisible(Exception):
    pass


def _flux(reglages: dict, sorte: str, statut: str, carte: Any) -> None:
    evt = {"type": sorte, "statut": statut, "source": "adverse"}
    if isinstance(carte, str) and IDENTIFIANT.fullmatch(carte):
        evt["carte"] = carte
    try:
        ecrire(evt, reglages)
    except Exception:  # noqa: BLE001 (le flux ne change jamais le jugement)
        pass


def _charge(brute: Any) -> Any:
    if brute is None:
        return None
    try:
        return json.loads(brute)
    except (TypeError, ValueError):
        return None


def _lire(base: Path, carte: str, delai: int) -> dict:
    if not base.is_file():
        raise _Illisible(f"revue adverse : Tableau absent : {base}")
    try:
        con = sqlite3.connect(
            f"file:{base}?mode=ro", uri=True, timeout=max(delai, 0) / 1000
        )
        try:
            tache = con.execute(
                "SELECT id, body, assignee FROM tasks WHERE id = ?", (carte,)
            ).fetchone()
            if tache is None:
                raise _Illisible(
                    f"revue adverse : carte {carte} absente du Tableau {base}"
                )
            coms = con.execute(
                "SELECT author, body, created_at FROM task_comments WHERE task_id = ? "
                "ORDER BY created_at, id",
                (carte,),
            ).fetchall()
            evts = con.execute(
                "SELECT kind, payload, created_at, run_id FROM task_events WHERE task_id = ? "
                "ORDER BY created_at, id",
                (carte,),
            ).fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise _Illisible(f"revue adverse : Tableau illisible ({e}) : {base}") from None
    return {
        "task": {"id": tache[0], "body": tache[1], "assignee": tache[2]},
        "comments": [{"author": a, "body": b, "created_at": t} for a, b, t in coms],
        "events": [
            {"kind": k, "payload": _charge(p), "created_at": t, "run_id": r}
            for k, p, t, r in evts
        ],
    }


def lire_carte(reglages: dict, base: Any, carte: str) -> dict:
    """La carte `carte` de la base du Tableau, en lecture seule, à la forme de `show` ; lève
    une erreur qui dit pourquoi si la base ou la carte manque."""
    if base is None:
        raise _Illisible("revue adverse : base du Tableau introuvable")
    delai = config.valeur(reglages, "bases.attente_verrou_ms", 200)
    return _lire(Path(base), carte, int(delai) if isinstance(delai, int) else 200)


def _juger(reglages: dict, base: Path, carte: str, arguments: dict) -> str | None:
    delai = config.valeur(reglages, "bases.attente_verrou_ms", 200)
    try:
        show = _lire(base, carte, int(delai) if isinstance(delai, int) else 200)
    except _Illisible as e:
        return str(e)
    try:
        e = etat(show, reglages, raisons=[arguments.get("reason")])
    except Refus as refus:
        _flux(reglages, "adverse_refus", "refuse", carte)
        return f"revue adverse : {refus}"
    if not e["sensible"]:
        return None
    if e["phase"] != "dossier":
        _flux(reglages, "adverse_refus", "refuse", carte)
        return f"revue adverse : phase {e['phase']} ; le go attend la fin des tours et le dossier"
    attendu = masquer(premiere_ligne(e), motifs(reglages))
    depuis = dernier_retour(show, reglages) or 0
    exe = norme(e["executant"])
    poste = any(
        norme(c.get("author")) == exe
        and (c.get("created_at") or 0) >= depuis
        and str(c.get("body") or "").splitlines()[:1] == [attendu]
        for c in show["comments"]
    )
    if not poste:
        _flux(reglages, "adverse_refus", "refuse", carte)
        return f"revue adverse : dossier absent ou périmé ; poster d'abord : {attendu}"
    _flux(reglages, "adverse_go", "transmis", carte)
    return None


def juger_blocage(
    reglages: dict[str, Any], base: Any, carte: str, arguments: Any
) -> str | None:
    try:
        if not isinstance(arguments, dict) or arguments.get("kind") != "needs_input":
            return None
        return _juger(reglages, Path(base), carte, arguments)
    except Exception as e:  # noqa: BLE001 (un rappel qui lève bloquerait sans motif)
        return (
            f"revue adverse : jugement impossible ({type(e).__name__}) ; le go attend"
        )

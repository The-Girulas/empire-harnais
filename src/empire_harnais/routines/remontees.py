"""L'alerte N1 ou N2 d'un général, portée une fois par carte à la Vigie (PI-1).

Un général qui doit alerter bloque sa carte (`kanban_block`) avec un motif qui s'ouvre par
`[N1]` ou `[N2]` ; sur une carte au goal mode, `kind: needs_input` (`tools/kanban_tools.py:451`).
Le motif est dans la charge de l'événement `blocked` ou `block_loop_detected`, `{"reason": ...}`
(`hermes_cli/kanban_db.py:3235-3240`). L'alerte nomme la carte, le board, l'assigné et le niveau ;
elle ne porte rien du motif au-delà de sa marque.
"""

from __future__ import annotations

import json
from typing import Any

from . import etat as E
from . import lectures
from . import reglages as R
from .tableau import Board

SORTE = "alerte_general"
MARQUES = ("[N1]", "[N2]")
REQUETE = (
    "SELECT task_id, payload FROM task_events "
    "WHERE kind IN ('blocked', 'block_loop_detected') "
    "AND (payload LIKE '%[N1]%' OR payload LIKE '%[N2]%') ORDER BY id"
)


def _niveau(payload: Any) -> str | None:
    try:
        charge = json.loads(payload) if isinstance(payload, str) else None
    except ValueError:
        return None
    motif = charge.get("reason") if isinstance(charge, dict) else None
    if not isinstance(motif, str):
        return None
    debut = motif.lstrip()[:4]
    return debut[1:3] if debut in MARQUES else None


def _lire(reglages: dict[str, Any], board: str) -> tuple[list[tuple[str, str]], dict]:
    with lectures.ouvrir(reglages, board) as con:
        if con is None:
            return [], {}
        trouves = [(str(c), _niveau(p)) for c, p in con.execute(REQUETE)]
        assignes = {str(i): a for i, a in con.execute("SELECT id, assignee FROM tasks")}
    return [(c, n) for c, n in trouves if n is not None], assignes


def motifs(reglages: dict[str, Any], board: str) -> list[tuple[str, str]]:
    """(carte, niveau) de chaque blocage dont le motif s'ouvre par `[N1]` ou `[N2]`, dans
    l'ordre des événements."""
    return _lire(reglages, board)[0]


def porter(
    reglages: dict[str, Any], lus: list[tuple[Board, bool]], memoire: dict[str, str]
) -> tuple[list[dict], dict[str, str]]:
    """Les alertes de la première remontée de chaque carte, ou d'une remontée de plus haut
    niveau ; la mémoire est `{"<board>:<carte>": niveau}`."""
    from .suivi import SOURCE_SUIVI

    vue = dict(memoire)
    alertes = []
    for board, _campagne in lus:
        trouvees, assignes = _lire(reglages, board.nom)
        for carte, niveau in trouvees:
            ici = f"{board.nom}:{carte}"
            if ici in vue and R.NIVEAUX.index(niveau) >= R.NIVEAUX.index(vue[ici]):
                continue
            vue[ici] = niveau
            qui = assignes.get(carte) or "personne"
            texte = (
                f"Alerte {niveau} d'un général : la carte {carte} ({board.nom}), "
                f"confiée à {qui}, remonte une alerte {niveau}."
            )
            alerte = {"niveau": niveau, "texte": texte, "source": SOURCE_SUIVI}
            alerte |= {"carte": carte, "board": board.nom, "sorte": SORTE}
            alertes.append(E.alerte_valide(alerte))
    return alertes, vue

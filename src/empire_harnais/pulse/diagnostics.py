"""`kanban diagnostics`, lu par Pulse à chaque relevé et noté au rapport (W2, R62).

La commande (lecture seule) : `hermes kanban --board <b> diagnostics --json`
(hermes_cli/kanban_parser.py:268-273 ; hermes_cli/kanban.py:629-689). Elle rend une ligne par
carte signalée, `{task_id, title, status, assignee, diagnostics: [...]}`, puis une ligne de queue
sans carte (`task_id` null, `dispatch_profiles`, kanban.py:683-688). Un diagnostic porte `kind`,
`severity`, `title`, `detail`, `actions`, `count`, `data`… (hermes_cli/kanban_diagnostics.py:48-64).

Pulse ne garde que la carte, son statut, le type, la gravité et le compte : le titre de la carte,
le texte et les actions des diagnostics sont du contenu, jamais gardés. Ce relevé est une note,
pas un écart : il ne change ni le compte des écarts ni le code de sortie.

Limite, voici pourquoi : `diagnostics` ne signale pas une carte qui boucle en « stale » (essai de
liveness du 28/10, [source privée] : rien sur A ni B). Ce cas est tenu par le
disjoncteur de l'observateur (observateur.stale_max), qui tourne au tic du dispatcher.
"""

from __future__ import annotations

import json
import re
from typing import Any

# Un identifiant de carte ou de board, un statut, un type, une gravité : rien d'autre ne passe.
JETON = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
PREFIXE = "diagnostics-"
SUFFIXE = ".txt"


class SortieIllisible(ValueError):
    """La sortie de `kanban diagnostics --json` n'a pas la forme attendue."""


def nom_du_fichier(board: str) -> str:
    return f"{PREFIXE}{board}{SUFFIXE}"


def board_du_fichier(nom: str) -> str | None:
    if nom.startswith(PREFIXE) and nom.endswith(SUFFIXE):
        board = nom[len(PREFIXE) : -len(SUFFIXE)]
        return board if JETON.fullmatch(board) else None
    return None


def _jeton(valeur: Any) -> str | None:
    return valeur if isinstance(valeur, str) and JETON.fullmatch(valeur) else None


def _signalements(ligne: dict[str, Any]) -> list[dict[str, Any]]:
    carte = ligne.get("task_id")
    if carte is None:
        return []  # la ligne de queue (dispatch_profiles), sans carte
    if _jeton(carte) is None or not isinstance(ligne.get("diagnostics"), list):
        raise SortieIllisible(
            "ligne de carte sans identifiant ou sans liste de diagnostics"
        )
    sortie = []
    for d in ligne["diagnostics"]:
        if not isinstance(d, dict) or _jeton(d.get("kind")) is None:
            raise SortieIllisible("diagnostic sans type")
        nombre = d.get("count")
        sortie.append({
            "carte": carte,
            "statut": _jeton(ligne.get("status")) or "inconnu",
            "kind": d["kind"],
            "severite": _jeton(d.get("severity")) or "inconnue",
            "nombre": nombre if isinstance(nombre, int) and not isinstance(nombre, bool) else 1,
        })  # fmt: skip
    return sortie


def reduire(texte: str) -> str:
    """La sortie JSON de Hermes, réduite à des jetons ; lève `SortieIllisible`."""
    try:
        lignes = json.loads(texte)
    except (ValueError, RecursionError) as exc:
        raise SortieIllisible("JSON illisible") from exc
    if not isinstance(lignes, list) or not all(isinstance(x, dict) for x in lignes):
        raise SortieIllisible("une liste d'objets était attendue")
    gardes = [s for ligne in lignes for s in _signalements(ligne)]
    return json.dumps(gardes, ensure_ascii=False) + "\n"


def lire(texte: str) -> list[dict[str, Any]]:
    """Un fichier de relevé déjà réduit ; lève `SortieIllisible`."""
    try:
        donnees = json.loads(texte)
    except (ValueError, RecursionError) as exc:
        raise SortieIllisible("JSON illisible") from exc
    if not isinstance(donnees, list):
        raise SortieIllisible("une liste était attendue")
    return donnees


def resumer(releve: dict[str, Any]) -> dict[str, Any]:
    """Ce que le rapport des écarts note : les boards lus, le compte, les signalements."""
    par_board = dict(sorted((releve.get("diagnostics") or {}).items()))
    return {
        "lus": list(par_board),
        "signalements": sum(len(v) for v in par_board.values()),
        "par_board": par_board,
    }


def ligne(resume: dict[str, Any]) -> str:
    """Une ligne pour la sortie de `empire pulse ecarts` et `empire pulse releve`."""
    lus = resume.get("lus") or []
    if not lus:
        return "diagnostics du Tableau : non relevés"
    n = resume.get("signalements", 0)
    boards = (
        f"{len(lus)} board{'s' if len(lus) > 1 else ''} lu{'s' if len(lus) > 1 else ''}"
    )
    if not n:
        return f"diagnostics du Tableau : aucun signalement ({boards})"
    detail = "; ".join(
        f"{b} : " + ", ".join(f"{s['kind']} {s['carte']}" for s in v)
        for b, v in resume["par_board"].items()
        if v
    )
    return f"diagnostics du Tableau : {n} signalement{'s' if n > 1 else ''} sur {boards} ({detail})"


def rendre(resume: dict[str, Any]) -> list[str]:
    """La section du rapport en Markdown."""
    sortie = ["", "## Diagnostics du Tableau (kanban diagnostics)", ""]
    if not resume.get("lus"):
        return sortie + ["Diagnostics non relevés."]
    lignes = [
        f"| {b} | {s['carte']} | {s['statut']} | {s['kind']} | {s['severite']} | {s['nombre']} |"
        for b, v in resume["par_board"].items()
        for s in v
    ]
    if not lignes:
        return sortie + [f"Aucun signalement sur {', '.join(resume['lus'])}."]
    entete = [
        "| Board | Carte | Statut | Type | Gravité | Nombre |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    return sortie + entete + lignes

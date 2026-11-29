"""M3-6 · La décision de continuer, jugée sur la signature relue (R69) (`continuation`).

La signature est le dernier commentaire de la carte dont le corps se lit comme un objet JSON
qui porte `choix` et `criteres`. Le signataire est l'auteur du commentaire (`author`) ; la date
est son `created_at`, en ISO 8601 UTC, suffixe `Z`. Le texte d'un commentaire vit dans
`task_comments`, pas dans `task_events` : il se lit dans le fichier `show`.
`decision.suivi.juger_continuation` rend le verdict.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from empire_harnais.decision.durees import iso, lire_iso
from empire_harnais.decision.suivi import juger_continuation

from .commun import ErreurUsage, objet_json


def date_iso(valeur: Any) -> str | None:
    """`created_at` (secondes depuis l'époque) en ISO 8601 UTC, suffixe Z ; None illisible."""
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, (int, float)):
        try:
            return iso(datetime.fromtimestamp(valeur, timezone.utc))
        except (OverflowError, OSError, ValueError):
            return None
    moment = lire_iso(valeur)
    return iso(moment) if moment is not None else None


def signature(show: dict[str, Any]) -> dict[str, Any]:
    """La dernière signature de la carte ; aucune : une erreur d'usage (code 2)."""
    commentaires = show.get("comments")
    if not isinstance(commentaires, list):
        raise ErreurUsage(
            "--show : la liste comments manque (hermes kanban show <id> --json)"
        )
    for commentaire in reversed(commentaires):
        if not isinstance(commentaire, dict):
            continue
        corps = objet_json(commentaire.get("body"))
        if corps is not None and "choix" in corps and "criteres" in corps:
            return {
                "choix": corps["choix"],
                "criteres": corps["criteres"],
                "signataire": commentaire.get("author"),
                "date": date_iso(commentaire.get("created_at")),
            }
    raise ErreurUsage(
        "aucune signature : aucun commentaire dont le corps est un objet JSON qui porte "
        "choix et criteres"
    )


def juger(
    fiche: dict[str, Any], p3: dict[str, Any], show: dict[str, Any]
) -> tuple[int, dict[str, Any]]:
    signee = signature(show)
    jugement = juger_continuation(fiche, p3, signee)
    rendu = {
        "verdict": jugement["verdict"],
        "motifs": jugement["motifs"],
        "signataire": signee["signataire"],
        "date": signee["date"],
    }
    return (0 if jugement["verdict"] == "acceptée" else 1), rendu

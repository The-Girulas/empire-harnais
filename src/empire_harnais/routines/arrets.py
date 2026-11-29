"""La pile d'arrêt (EX-452) : six règles dans un ordre, dont chacune cède à celles d'avant.

Hermes envoie au triage une carte au second blocage de même sorte (`BLOCK_RECURRENCE_LIMIT = 2`,
`hermes_cli/kanban_db.py:114`) : avec `enlisement.repetitions: 3`, la redirection de l'enlisement
ne voit jamais trois blocages d'une même sorte. `conflits` nomme les réglages qui se bloquent.
Une carte est tenue par la première règle de `PILE` qui l'a prise ; les règles suivantes ne
l'ont pas à reprendre. La mémoire lue est celle du suivi (`suivi.<section>`).
"""

from __future__ import annotations

from typing import Any

from . import cles
from . import reglages as R

PILE = (
    "alerte_general",
    "enlisement_arret",
    "enlisement_reconception",
    "enlisement_releve",
    "contexte_releve",
    "relance",
)


def _section(memoire: dict[str, Any], nom: str) -> dict[str, Any]:
    section = memoire.get(nom) if isinstance(memoire, dict) else None
    return section if isinstance(section, dict) else {}


def tenue_par(
    board: str, carte: str, memoire_suivi: dict[str, Any] | None
) -> str | None:
    """Le premier nom de `PILE` qui tient la carte, ou None."""
    memoire = memoire_suivi or {}
    ici = f"{board}:{carte}"
    if _section(memoire, "remontees").get(ici) in ("N1", "N2"):
        return "alerte_general"
    enl = _section(memoire, "enlisement")
    faits = set(enl.get("faits") or [])
    releves = enl.get("releves") if isinstance(enl.get("releves"), dict) else {}
    lieu = releves.get(ici, carte)
    if f"enlisement-arret:{ici}" in faits:
        return "enlisement_arret"
    if f"enlisement-reconception:{board}:{lieu}" in faits:
        return "enlisement_reconception"
    if f"enlisement-releve:{ici}" in faits:
        return "enlisement_releve"
    if f"contexte-releve:{ici}" in set(
        _section(memoire, "contexte").get("faits") or []
    ):
        return "contexte_releve"
    if ici in _section(memoire, "relance").get("faites", {}):
        return "relance"
    return None


def libre_pour(regle: str, board: str, carte: str, memoire_suivi: dict | None) -> bool:
    """Vrai si aucune règle placée avant `regle` dans `PILE` ne tient la carte."""
    tenue = tenue_par(board, carte, memoire_suivi)
    return tenue is None or PILE.index(tenue) >= PILE.index(regle)


def conflits(reglages: dict[str, Any]) -> list[str]:
    """Une ligne par conflit de réglages, chacune nommant ses deux clés ; vide sinon."""
    seuils = R.enlisement(reglages)
    boucle = cles.boucle_blocage(reglages)
    releve = cles.compactions_avant_releve(reglages)
    compression = cles.compression(reglages)
    lignes = []
    if seuils["repetitions"] > boucle:
        lignes.append(
            f"{R.CLE_REPETITIONS} ({seuils['repetitions']}) plus grand que "
            f"{cles.CLE_BOUCLE} ({boucle}) : Hermes envoie la carte au triage au "
            "blocage de ce rang, la redirection ne part jamais"
        )
    if seuils["echecs"] >= seuils["reconception"]:
        lignes.append(
            f"{R.CLE_ECHECS} ({seuils['echecs']}) au moins égal à {R.CLE_RECONCEPTION} "
            f"({seuils['reconception']}) : la relève ne part jamais"
        )
    if seuils["refus_consecutifs"] > seuils["refus_total"]:
        lignes.append(
            f"{R.CLE_REFUS}.consecutifs ({seuils['refus_consecutifs']}) plus grand que "
            f"{R.CLE_REFUS}.total ({seuils['refus_total']}) : les refus de suite arrêtent la carte avant le total"
        )
    if compression["compression.enabled"] is False:
        lignes.append(
            f"{cles.CLE_COMPRESSION} faux face à {cles.CLE_COMPACTIONS} ({releve}) : "
            "aucune compaction, aucune relève de contexte"
        )
    return lignes

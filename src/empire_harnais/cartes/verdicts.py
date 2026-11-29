"""M3-2 · Les verdicts des cartes du banc, lus sur une copie de la base (`verdicts-banc`).

Une carte du banc porte la clé `<cas>:<empreinte>` (`banc/plan.py`), l'empreinte étant
`banc.cas.empreinte_dossier(<version>)`. Le verdict d'une carte close est le premier objet JSON
qui porte `statut` : `metadata` de sa dernière exécution `completed` (ordre started_at, id),
puis `tasks.result`, puis `summary` de cette exécution. La grille du Contrôleur ne nomme pas le
champ : les trois sont lus, dans cet ordre (arbitrage AB7). Sa valeur vient de
`controle.verdict.lot_du_verdict` : `passe` donne `accepte`, `ecarts` donne `refuse`.
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from typing import Any

from empire_harnais.controle._commun import RefusControle
from empire_harnais.controle.verdict import lot_du_verdict

from .commun import Refus, derniere_completee_base, lire_base, premier_porteur

COMPTES = (
    "lues",
    "verdicts",
    "sans_verdict",
    "illisibles",
    "autres_versions",
    "ouvertes",
)
CLE_DU_BANC = re.compile(r"(?P<cas>.+):(?P<empreinte>[0-9a-f]{64})")


def lire_verdicts(
    con: sqlite3.Connection, empreinte: str, reglages: dict[str, Any]
) -> tuple[dict[str, int], dict[str, str]]:
    """Les comptes, et les verdicts de la version, un cas vers `accepte` ou `refuse`. Deux
    cartes closes du même cas et de la même version : un refus, sans identifiant."""
    comptes = dict.fromkeys(COMPTES, 0)
    closes: dict[str, list[tuple[str, Any]]] = defaultdict(list)
    rangees = lire_base(
        con,
        "SELECT id, status, result, idempotency_key FROM tasks "
        "WHERE idempotency_key IS NOT NULL ORDER BY id",
    )
    for ident, statut, resultat, cle in rangees:
        forme = CLE_DU_BANC.fullmatch(str(cle))
        if forme is None:
            continue
        comptes["lues"] += 1
        if forme["empreinte"] != empreinte:
            comptes["autres_versions"] += 1
        elif statut != "done":
            comptes["ouvertes"] += 1
        else:
            closes[forme["cas"]].append((ident, resultat))
    doubles = sum(1 for cartes in closes.values() if len(cartes) > 1)
    if doubles:
        raise Refus(
            f"{doubles} cas en double : deux cartes closes du même cas et de la même "
            "version ; rien d'écrit"
        )
    verdicts: dict[str, str] = {}
    for cas, [(ident, resultat)] in closes.items():
        metadata, resume = derniere_completee_base(con, ident)
        verdict = premier_porteur((metadata, resultat, resume), "statut")
        if verdict is None:
            comptes["sans_verdict"] += 1
            continue
        try:
            lot = lot_du_verdict(verdict, reglages)
        except RefusControle:
            comptes["illisibles"] += 1
            continue
        if lot is None:
            comptes["sans_verdict"] += 1
            continue
        verdicts[cas] = lot
    comptes["verdicts"] = len(verdicts)
    return comptes, verdicts

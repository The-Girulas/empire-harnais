"""Une demande lancée depuis orion devient une carte assignée à l'orchestrateur (A1-10 à A1-12)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from empire_harnais import config

from . import commun as C

CLES = {"titre", "texte", "jeton", "souhaits"}


def _carte_native(*, board: str, **champs: Any) -> str:
    from hermes_cli import kanban_db, kanban_db_connect

    with kanban_db_connect.connect_closing(board=board) as conn:
        return kanban_db.create_task(conn, board=board, **champs)


def _souhaits(reg: dict, brut: Any, titre_max: int) -> list[str]:
    """Les souhaits nettoyés (EX-556) ; une liste vide ou l'absence rend []."""
    if brut is None or brut == []:
        return []
    maximum = C.entier(reg, "demande.souhaits_max")
    if not isinstance(brut, list) or len(brut) > maximum:
        raise ValueError("souhaits : une liste de textes, en nombre borné")
    nets = []
    for s in brut:
        if not isinstance(s, str) or not s.strip() or len(s.strip()) > titre_max:
            raise ValueError("souhait vide, trop long ou invalide")
        nets.append(s.strip())
    if any(m.search(s) for m in C.motifs(reg) for s in nets):
        raise ValueError("un souhait porte une valeur à forme de secret : refusé")
    return nets


def creer(reg: dict, corps: Any, *, creer_carte=None) -> dict:
    titre_max = C.entier(reg, "demande.titre_max")
    corps_max = C.entier(reg, "demande.corps_max")
    C.entier(reg, "demande.souhaits_max")
    if not isinstance(corps, dict) or set(corps) - CLES:
        raise ValueError("la demande est une table de titre, texte, jeton et souhaits")
    t, x, j = corps.get("titre"), corps.get("texte", ""), corps.get("jeton", "")
    if not isinstance(t, str) or not t.strip() or not isinstance(x, str):
        raise ValueError("titre absent ou texte invalide")
    if not isinstance(j, str) or len(j) > 128:
        raise ValueError("jeton invalide")
    t, x = t.strip(), x.strip()
    if len(t) > titre_max or len(x) > corps_max:
        raise ValueError("demande trop longue")
    if any(m.search(t) or m.search(x) for m in C.motifs(reg)):
        raise ValueError("la demande porte une valeur à forme de secret : refusée")
    souhaits = _souhaits(reg, corps.get("souhaits"), titre_max)
    cles = {"titre": t, "texte": x, "jeton": j}
    if souhaits:
        cles["souhaits"] = souhaits
    brut = json.dumps(cles, sort_keys=True, ensure_ascii=False)
    cle = "orion:" + hashlib.sha256(brut.encode("utf-8")).hexdigest()[:32]
    board = (
        C.lire(reg, "demande.board")
        or C.boards(
            {
                "boards": {
                    "production": config.valeur(
                        reg, "boards.production", config.du_socle("boards.production")
                    )
                }
            }
        )[0]
    )
    assigne = config.valeur(
        reg, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
    )
    origine = f"Origine : orion, clé {cle}"
    blocs = [x] if x else []
    if souhaits:
        blocs.append("Souhaits :\n" + "\n".join(f"- {s}" for s in souhaits))
    body = "\n\n".join(blocs + [origine])
    fabrique = creer_carte or _carte_native
    ident = fabrique(
        board=board,
        title=t,
        body=body,
        assignee=assigne,
        created_by="orion",
        idempotency_key=cle,
    )
    return {"carte": str(ident), "cle": cle, "board": board, "assigne": assigne}

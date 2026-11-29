"""HQ · La sortie jointe (R28) lue après la clôture : le test d'acceptation A5, pour le tableau
des routines (l'observateur et le branchement : tests/irreversible/test_hq_copie_jointe.py).

Spécification : `[source privée]` de la campagne. Les mêmes mots :

- HQ-2. Pour toute clôture que la porte accepte, l'observateur, sur l'état d'après la clôture
  (espace effacé, pièces jointes copiées par Hermes), rend zéro manque : il lit la copie jointe.
  De même pour les autres lecteurs d'après clôture qui lisent la sortie
  (`irreversible/branchement.py`, `routines/tableau.py`).
- A5 (HQ-2) : pour une clôture jointe, le chemin de sortie tiré des métadonnées du run clos vise
  la pièce jointe, dans l'observateur, le branchement et le tableau des routines.

L'état d'après la clôture est écrit comme Hermes v0.22.5 l'écrit : l'espace `scratch` géré
effacé (`hermes_cli/kanban_db_workspace.py:362-408`), la copie dans
`<kanban_home>/kanban/attachments/<carte>/`, sous le nom d'origine ou, ce nom déjà pris par la
copie d'une revue antérieure (`request_review`, `hermes_cli/kanban_db.py:3363-3369`), sous
`<nom>_<n><suffixe>` (`_unique_attachment_path`, :3035-3044) ; `metadata["artifacts"]` réécrit
avec les copies, `metadata.patron.sortie` intact (:2917-2995). La base du board est celle des
essais d'A2 (`tests/routines/tableau.py`), lue par `routines.tableau.lire_board`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais.routines.tableau import estimation, lire_board

from .tableau import T0

CAS = pytest.mark.parametrize("cas", ["meme_nom", "renommee"])


def joindre_comme_hermes(
    kanban_home: Path, carte: str, nom: str, texte: str, cas: str, ancien: str
) -> dict:
    """L'état d'après une clôture jointe ; rend les métadonnées du run clos. Cas « renommee » :
    une copie antérieure (texte `ancien`) tient déjà le nom d'origine."""
    espace = kanban_home / "kanban" / "workspaces" / carte
    assert not espace.exists()
    pieces = kanban_home / "kanban" / "attachments" / carte
    pieces.mkdir(parents=True, exist_ok=True)
    if cas == "renommee":
        (pieces / nom).write_text(ancien, encoding="utf-8")
        copie_ = pieces / f"{Path(nom).stem}_1{Path(nom).suffix}"
    else:
        copie_ = pieces / nom
    copie_.write_text(texte, encoding="utf-8")
    return {
        "patron": {"sortie": str(espace / nom)},
        "artifacts": [str(copie_.resolve())],
        "worker_session_id": f"seance-{carte}",
    }


def sortie_impossible(estimation_courante: str) -> str:
    """Une sortie « impossible » de l'étape 9, qui porte son `estimation_courante`."""
    entete = {
        "etape": 9,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "impossible": {
            "raison": "aucun outil du Tableau ne réécrit le corps d'une carte",
            "preuve": "la liste des quinze outils kanban, relue",
        },
        "estimation_courante": estimation_courante,
    }
    return f"---\n{yaml.safe_dump(entete, allow_unicode=True, sort_keys=False)}---\nNotes.\n"


@CAS
def test_a5_le_tableau_des_routines_lit_la_copie_jointe(scene, cas):
    """A5, le tableau des routines : la carte close par un run dont les métadonnées sont celles
    d'une clôture jointe. `estimation` lit l'`estimation_courante` de la copie de cette clôture,
    avec la fin de son run ; jamais celle de la copie antérieure (cas renommé)."""
    t = scene.tableau()
    t.carte("t_hq", statut="done", abonnee=False)
    meta = joindre_comme_hermes(
        scene.hermes, "t_hq", "impossible.md",
        sortie_impossible("repere-copie-de-cette-cloture"), cas,
        sortie_impossible("repere-copie-anterieure"),
    )  # fmt: skip
    t.run(
        "t_hq", statut="done", issue="completed", debut=T0, fin=T0 + 60, metadata=meta
    )
    board = lire_board(scene.reglages, "default")
    assert board is not None
    assert estimation(board, "t_hq") == ("repere-copie-de-cette-cloture", T0 + 60)

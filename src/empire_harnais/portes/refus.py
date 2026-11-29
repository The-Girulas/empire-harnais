"""Un refus de porte : le message de blocage, l'inscription sur la carte, la ligne du flux.

- Le message devient le résultat de l'outil (`{"action": "block", "message"}`,
  hermes_cli/plugins.py:1962-1987) : la porte, la carte, la liste de ce qui manque.
- L'inscription est un commentaire natif (`add_comment`, hermes_cli/kanban_db.py:1670-1685) :
  il reste sur la carte (`hermes kanban show`), entre dans le contexte du prochain worker
  (`build_worker_context`, 3899-3903) et dans la séance en cours (`inject_new_comments_from_env`,
  tools/kanban_tools.py:617-660, qui saute les seuls commentaires du profil lui-même).
- La ligne du flux ne porte que des noms (INTERFACES § 6) : jamais ce qui manque.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from empire_harnais.flux import valider

TYPE_FLUX = "porte"
STATUT_FLUX = "bloque"
SOURCE_FLUX = "pre_tool_call"


@dataclass(frozen=True)
class Refus:
    porte: str  # P0..P9, patron, tableau, garde, redacteur, panne
    manques: tuple[str, ...]
    carte: str | None = None
    board: str | None = None  # le slug, pour le flux
    board_arg: str | None = None  # le board= de l'appel, pour l'inscription
    etape: int | None = None

    def titre(self) -> str:
        if self.etape is not None:
            return f"Porte {self.porte} (étape {self.etape})"
        return f"Porte {self.porte}"


def message(refus: list[Refus], outil: str, note: str = "") -> str:
    """Le message de blocage : chaque porte qui retient l'appel, puis tout ce qui manque."""
    blocs = []
    for r in refus:
        sur = f" (carte {r.carte})" if r.carte else ""
        lignes = [f"{r.titre()} : {outil} refusé{sur}."] + [f"- {m}" for m in r.manques]
        blocs.append("\n".join(lignes))
    texte = "\n\n".join(blocs)
    return f"{texte}\n\n{note}" if note else texte


def commentaire(r: Refus, outil: str, lignes_max: int) -> str:
    """Le texte inscrit sur la carte : la porte qui la retient et ce qui manque."""
    gardes = list(r.manques[:lignes_max])
    reste = len(r.manques) - len(gardes)
    lignes = [f"{r.titre()} : {outil} refusé par le plugin empire."]
    lignes += [f"- {m}" for m in gardes]
    if reste > 0:
        lignes.append(f"- et {reste} autre(s), dans le message de blocage")
    return "\n".join(lignes)


def evenement(
    r: Refus, outil: str, profil: str | None, reglages: dict[str, Any]
) -> dict[str, Any]:
    """La ligne du flux, sans contenu ; un champ que le flux refuserait est retiré, pas forcé."""
    brut = {
        "profil": profil,
        "board": r.board,
        "carte": r.carte,
        "etape": r.etape,
        "porte": r.porte,
        "type": TYPE_FLUX,
        "statut": STATUT_FLUX,
        "outil": outil,
        "source": SOURCE_FLUX,
    }
    ligne = {k: v for k, v in brut.items() if v is not None}
    fautifs = {raison.split(" : ", 1)[0] for raison in valider(ligne, reglages)}
    return {
        k: v for k, v in ligne.items() if k not in fautifs or k in ("type", "source")
    }

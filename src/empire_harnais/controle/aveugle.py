"""A3-9 · La sélection à l'aveugle (R30), quand deux versions existent.

Les deux versions, avec la demande et les sources, sont présentées sous deux étiquettes neutres,
tirées d'une graine. Le paquet ne porte que le livrable de chaque version : ni l'auteur, ni le
profil, ni le modèle, ni la trajectoire (EX-156). La correspondance entre étiquette et version
est rendue à part, jamais dans le paquet.

Le départage suit l'ordre fixe de `controle.selection_aveugle` : la version retenue gagne le
premier critère non égal ; tous égaux, « égal ». Le paquet et le verdict se consignent comme
le paquet de revue (`consigner`).
"""

from __future__ import annotations

import copy
import random
from typing import Any

from ._commun import RefusControle, reglage

ETIQUETTES = ("A", "B")
EGAL = "égal"


def presenter(
    demande: Any, sources: list[Any], versions: list[dict[str, Any]], graine: int
) -> tuple[dict[str, Any], dict[str, int]]:
    """Le paquet anonyme et, à part, la correspondance étiquette vers indice de la version."""
    if not isinstance(versions, list) or len(versions) != 2:
        raise RefusControle("versions : exactement deux versions attendues")
    for i, version in enumerate(versions):
        if not isinstance(version, dict) or "livrable" not in version:
            raise RefusControle(f"versions[{i}] : une table avec livrable attendue")
    ordre = [0, 1]
    random.Random(graine).shuffle(ordre)
    correspondance = dict(zip(ETIQUETTES, ordre))
    paquet = {
        "demande": copy.deepcopy(demande),
        "sources": copy.deepcopy(list(sources)),
        "versions": {
            etiquette: copy.deepcopy(versions[indice]["livrable"])
            for etiquette, indice in correspondance.items()
        },
    }
    return paquet, correspondance


def departager(jugements: dict[str, str], reglages: dict[str, Any]) -> str:
    """L'étiquette qui gagne le premier critère non égal de l'ordre, ou « égal »."""
    ordre = reglage(reglages, "controle.selection_aveugle")
    manquants = [c for c in ordre if c not in jugements]
    if manquants:
        raise RefusControle(
            f"critère sans jugement : {', '.join(manquants)} (controle.selection_aveugle)"
        )
    for critere in ordre:
        if jugements[critere] not in (*ETIQUETTES, EGAL):
            raise RefusControle(
                f"jugement de {critere} « {jugements[critere]} » : "
                f"{', '.join(ETIQUETTES)} ou {EGAL} attendu"
            )
    return next((jugements[c] for c in ordre if jugements[c] != EGAL), EGAL)

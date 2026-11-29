"""Les réglages du carnet de marche : empire.yaml d'abord, puis les défauts du module.

Les défauts vivent ici tant que la clé racine `carnet` n'est pas au schéma ; ils pourront alors
passer dans `defauts.yaml`. `lire` rend la valeur de l'utilisateur si elle est posée, sinon le
défaut. Un réglage absent ou vide (`None`) vaut les défauts.
"""

from __future__ import annotations

import copy
from typing import Any

from empire_harnais import config
from empire_harnais.config import Erreur, ReglagesInvalides

DEFAUTS: dict[str, Any] = {
    "carnet": {
        "dossier": None,
        "marque_hypothese": "Hypothèse :",
        "origines": ["autre_dossier", "memoire", "compte_rendu", "tiers"],
        "tete_max": 2000,
        "flux": True,
        "rappel_max": 2000,
        "fumee_delai_s": 60,
    }
}
MINIMUMS = {"carnet.rappel_max": 200, "carnet.fumee_delai_s": 1}


def lire(reglages: dict[str, Any] | None, cle: str) -> Any:
    """Valeur de la clé pointée (`carnet.tete_max`), sinon celle de `DEFAUTS`."""
    defaut = copy.deepcopy(config.valeur(DEFAUTS, cle, None))
    if not reglages:
        return defaut
    return config.valeur(reglages, cle, defaut)


def entier(reglages: dict[str, Any] | None, cle: str) -> int:
    """Un réglage entier du carnet (`carnet.rappel_max`, `carnet.fumee_delai_s`) : au moins son
    minimum ; sinon `config.ReglagesInvalides`, dont le motif nomme la clé."""
    valeur = lire(reglages, cle)
    minimum = MINIMUMS[cle]
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < minimum:
        attendu = f"un entier, au moins {minimum}"
        raise ReglagesInvalides([Erreur(cle, valeur, attendu)])
    return valeur

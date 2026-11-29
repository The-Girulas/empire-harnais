"""Le banc de l'orchestrateur : les cinq cas de référence du classement, leur note, leur plan, le
cas figé d'une mission passée, la comparaison avant et après, et le rejeu d'une version de
doctrine (V2-8 ; R66, EX-017, EX-082, EX-108).

Le module se découpe en quatre fichiers, tous importables d'ici :

- `orchestrateur_base` : constantes, `CasClassement`, `charger_cas` (la forme d'un cas) ;
- `orchestrateur_note` : `noter` (en k essais sur k) et `comparer` ;
- `orchestrateur_plan` : `planifier` (le plan des essais) et `figer` (une mission passée) ;
- `orchestrateur_rejeu` : `rejouer`.

Les clés de réglage, lues par `config.valeur` avec leur défaut dans le code :
`banc.orchestrateur.essais` (3), `.champs`, `.formes`, `.dossier_instance`, `.rejeux`, et
`playbooks.source`. Rien ici ne lance un sous-processus ni ne lit une base de Hermes.
"""

from __future__ import annotations

from .orchestrateur_base import (
    ARME,
    ATTENDU,
    CHAMPS_DEFAUT,
    ESSAIS_DEFAUT,
    FORMES_DEFAUT,
    CasClassement,
    charger_cas,
)
from .orchestrateur_note import comparer, noter
from .orchestrateur_plan import figer, planifier
from .orchestrateur_rejeu import rejouer

__all__ = [
    "ARME",
    "ATTENDU",
    "CHAMPS_DEFAUT",
    "ESSAIS_DEFAUT",
    "FORMES_DEFAUT",
    "CasClassement",
    "charger_cas",
    "comparer",
    "figer",
    "noter",
    "planifier",
    "rejouer",
]

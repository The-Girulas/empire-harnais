"""Le Contrôleur (A3) : intensité, passage, échantillon, revue, paquets, verdict, sélection.

Les fonctions prennent les réglages par un dictionnaire (l'exemple `empire.yaml`, ou
`config.charger()`). Tout refus lève `ValueError` (`RefusControle`), dont le message nomme ce
qui est refusé et jamais une valeur secrète. La doc est `docs/controle.md`.
"""

from __future__ import annotations

from ._commun import RefusControle
from .aveugle import EGAL, ETIQUETTES, departager, presenter
from .audit import auditer, lire_trace
from .echantillon import tirer
from .intensite import NON_JUSTIFIEE, FicheInvalide, intensite, lire_fiche
from .paquet import consigner, paquet_recette, paquet_revue, serialiser
from .jugement import completer_paquet, skills_de_la_revue, trancher
from .observation import intensite_observee, lire_releves
from .passage import ETATS, ajouter_lot, etat, lire_historique, passer
from .pieces import GRILLE, skills_du_controleur, verifier_skills
from .rapport import commit_du_harnais, rapport_harnais
from .revue import consolider, couches_actives, famille, plan_revue, verifier_familles
from .verdict import HUMAIN_REQUIS, lot_du_verdict, vers_etape_10

__all__ = [
    "EGAL",
    "ETATS",
    "ETIQUETTES",
    "GRILLE",
    "HUMAIN_REQUIS",
    "NON_JUSTIFIEE",
    "FicheInvalide",
    "RefusControle",
    "ajouter_lot",
    "auditer",
    "commit_du_harnais",
    "completer_paquet",
    "consigner",
    "consolider",
    "couches_actives",
    "departager",
    "etat",
    "famille",
    "intensite",
    "intensite_observee",
    "lire_fiche",
    "lire_historique",
    "lire_releves",
    "lire_trace",
    "lot_du_verdict",
    "paquet_recette",
    "paquet_revue",
    "passer",
    "plan_revue",
    "presenter",
    "rapport_harnais",
    "serialiser",
    "skills_de_la_revue",
    "skills_du_controleur",
    "tirer",
    "trancher",
    "verifier_familles",
    "verifier_skills",
    "vers_etape_10",
]

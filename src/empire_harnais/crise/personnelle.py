"""Le lieu d'une crise personnelle (V25-9, EX-607).

Le contexte est un jeu de réglages dérivé : les fonctions de K et de V2-5 qui le reçoivent
écrivent sous le dossier personnel de crise, et leurs événements, aux seize champs du flux,
vont à un journal propre sous ce dossier. Rien de Prive/ ne va au flux (EX-174).
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.crise import _journal
from empire_harnais.crise.modes import ActeRefuse
from empire_harnais.flux import reglages as flux_reglages

DOSSIER = "Crise"


def dossier_personnel(reglages: dict[str, Any]) -> Path:
    """`crise.personnelle.dossier`, sinon `<chemins.personnel>/Crise`."""
    brut = config.valeur(reglages, "crise.personnelle.dossier", None)
    if brut:
        return Path(os.path.expanduser(str(brut)))
    return flux_reglages.dossier_personnel(reglages) / DOSSIER


def contexte(reglages: dict[str, Any]) -> dict[str, Any]:
    """Des réglages dérivés pour une crise personnelle ; les réglages reçus ne changent pas."""
    if config.valeur(reglages, "personnel.actif", None) is not True:
        raise ActeRefuse(["personnel.actif : le module personnel n'est pas actif"])
    ctx = copy.deepcopy(reglages)
    dossier = dossier_personnel(reglages)
    ctx.setdefault("crise", {})["dossier"] = str(dossier)
    ctx.setdefault("chemins", {})["flux"] = str(dossier / "journal")
    ctx[_journal.MARQUE_PERSONNELLE] = True
    return ctx

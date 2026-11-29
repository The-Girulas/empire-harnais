"""Les réglages de la relève, lus dans les réglages chargés (empire_harnais.config).

Les clés `releve.*` sont garanties par le chargeur (defauts.yaml du module). Deux clés d'autres
sections se lisent ici : `profils.suffixe_essai` (le profil d'essai, `<nom>-essai`), clé du socle
partagée avec le garde (docs/INTERFACES.md, § 2), et `controle.observation.apres_releve.duree`
(48 h avant la suppression du profil d'essai, la spécification J1 § 2, étape 6), avec sa valeur d'exemple
en défaut, car aucun module ne la porte.
"""

from __future__ import annotations

import datetime as dt
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.garde import zones
from empire_harnais.releve.secrets_unis import Regles, regles_depot
from empire_harnais.garde.reglages import Reglages as ReglagesGarde
from empire_harnais.garde.reglages import construire as construire_garde
from empire_harnais.garde.reglages import normaliser_profil

# Les unités du $defs `duree` du schéma (empire.schema.json).
_UNITES = {
    "s": 1, "min": 60, "h": 3600, "j": 86400, "sem": 7 * 86400,
    "mois": 30 * 86400, "an": 365 * 86400, "ans": 365 * 86400,
}  # fmt: skip
_DUREE = re.compile(r"^([0-9]+)(s|min|h|j|sem|mois|an|ans)$")


def duree(texte: str) -> dt.timedelta:
    """« 48h » vaut 48 heures ; lève ValueError hors de la forme du schéma."""
    m = _DUREE.match(str(texte).strip())
    if not m:
        raise ValueError(f"durée illisible : {texte!r}")
    return dt.timedelta(seconds=int(m.group(1)) * _UNITES[m.group(2)])


def _absolu(chemin: Any) -> Path:
    return Path(os.path.realpath(os.path.expanduser(os.path.expandvars(str(chemin)))))


@dataclass(frozen=True)
class Reglages:
    racine: Path  # chemins.hermes
    dossier: Path  # releve.dossier
    suivis: tuple[str, ...]
    reecrits: tuple[str, ...]
    secrets: tuple[str, ...]
    delai_s: float
    verrou_routines_s: float
    suffixe_essai: str
    observation: dt.timedelta
    observation_texte: str
    garde: ReglagesGarde
    regles_secrets: Regles = (frozenset(), ())  # secrets_unis : la règle du dépôt, unie

    def dossier_profil(self, profil: str) -> Path:
        """`default` est la racine ; les autres vivent sous profiles/ (lu par le garde)."""
        return Path(zones.dossier_profil(profil, self.garde))

    def dossier_releve(self, profil: str) -> Path:
        return self.dossier / normaliser_profil(profil)

    def profil_essai(self, profil: str) -> str:
        return normaliser_profil(profil) + self.suffixe_essai


def construire(reglages: dict[str, Any]) -> Reglages:
    v = config.valeur
    obs = str(v(reglages, "controle.observation.apres_releve.duree", "48h"))
    return Reglages(
        racine=_absolu(v(reglages, "chemins.hermes")),
        dossier=_absolu(v(reglages, "releve.dossier")),
        suivis=tuple(v(reglages, "releve.suivis")),
        reecrits=tuple(v(reglages, "releve.reecrits_par_hermes")),
        secrets=tuple(v(reglages, "releve.secrets_non_lus")),
        delai_s=float(v(reglages, "releve.delai_commande_s")),
        verrou_routines_s=float(v(reglages, "releve.verrou_routines_s")),
        suffixe_essai=str(
            v(
                reglages,
                "profils.suffixe_essai",
                config.du_socle("profils.suffixe_essai"),
            )
        ),
        observation=duree(obs),
        observation_texte=obs,
        garde=construire_garde(reglages),
        regles_secrets=regles_depot(reglages),
    )

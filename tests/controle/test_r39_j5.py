"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés `controle.observation` et
`generaux.*.outils_permanents_max`, lues par le module `controle`."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from empire_harnais.controle import generaux_outils

from .aides import avec
from .test_c7_montage import ENSEMBLES_POSTE, releve_outils

MAINTENANT = dt.datetime(2026, 11, 20, 12, 0, tzinfo=dt.timezone.utc)


def test_r39_controle__observation(controle, reglages):
    # Lecteurs : src/empire_harnais/controle/observation.py:116, :117 et :118.
    releves = [
        {
            "profil": "poste",
            "reprise_le": (MAINTENANT - dt.timedelta(days=3)).isoformat(),
        }
    ]

    def etat_observe(observation: dict) -> tuple:
        r = avec(reglages, "controle.observation", observation)
        return controle.intensite_observee("chasseur", "reduit", releves, r, MAINTENANT)

    base = {"apres_releve": {"duree": "48h", "intensite": "renforce"}}
    cran_un = {**base, "apres_derniere_releve": {"duree": "1sem", "cran_intensite": 1}}
    cran_zero = {
        **base,
        "apres_derniere_releve": {"duree": "1sem", "cran_intensite": 0},
    }
    assert etat_observe(cran_un)[0] == "normal"
    assert etat_observe(cran_zero) == ("reduit", None)


def test_r39_generaux__outils_permanents_max(tmp_path: Path):
    # Lecteur : src/empire_harnais/controle/generaux_outils.py:36 (le champ lu en
    # `generaux.<général>.outils_permanents_max`).
    dossier = tmp_path / "releve"
    releve_outils(dossier, "poste", "telegram", ENSEMBLES_POSTE)  # 5 ensembles

    def tient(plafond: int) -> bool:
        reglages = {
            "organisation": {
                "outils_permanents_max": 9,
                "outils_noyau": ["demander", "bloquer", "escalader", "alerter"],
            },
            "generaux": {"poste": {"outils_permanents_max": plafond}},
        }
        rapport = generaux_outils.juger(reglages, str(dossier), None, ["poste"])
        return rapport["profils"][0]["tient"]

    assert tient(3) is False
    assert tient(9) is True

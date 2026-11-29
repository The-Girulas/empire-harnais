"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés `generaux.*.boites`,
`generaux.*.compte_rendu` et `generaux.*.intervalle_releve`, lues par la Poste."""

from __future__ import annotations

import yaml

from empire_harnais import config
from empire_harnais.poste import rendu

from .aides_c13 import InstancePoste


def _rendus(poste: InstancePoste) -> dict[str, dict]:
    fichiers = rendu.rendre(config.charger(poste.config))
    return {nom: yaml.safe_load(octets) for nom, octets in fichiers.items()}


def test_r39_generaux__boites(tmp_path, monkeypatch, capsys):
    # Lecteur : src/empire_harnais/poste/reglages.py:30 (`generaux.<profil>.boites`).
    def hotes_lus(boites: list[str]) -> set[str]:
        poste = InstancePoste(tmp_path / "-".join(boites))
        for nom in boites:
            poste.ajouter_boite(nom)
        passage = poste.releve(monkeypatch, capsys)
        assert passage.code == 0, passage.tout()
        return poste.reseau.hotes_tentes()

    assert hotes_lus(["principale"]) == {"imap.principale.invalid"}
    assert hotes_lus(["principale", "secours"]) == {
        "imap.principale.invalid",
        "imap.secours.invalid",
    }


def test_r39_generaux__compte_rendu(tmp_path):
    # Lecteur : src/empire_harnais/poste/reglages.py:37 (`generaux.<profil>.compte_rendu`).
    def plannings(heures: list[str]) -> dict[str, str]:
        poste = InstancePoste(tmp_path / "-".join(heures).replace(":", ""))
        poste.regler(compte_rendu=heures)
        return {
            nom: d["schedule"]
            for nom, d in _rendus(poste).items()
            if nom.startswith("poste-compte-rendu")
        }

    assert plannings(["08:30"]) == {"poste-compte-rendu-0830.yaml": "30 8 * * *"}
    assert plannings(["07:00", "19:15"]) == {
        "poste-compte-rendu-0700.yaml": "0 7 * * *",
        "poste-compte-rendu-1915.yaml": "15 19 * * *",
    }


def test_r39_generaux__intervalle_releve(tmp_path):
    # Lecteur : src/empire_harnais/poste/reglages.py:38 (`generaux.<profil>.intervalle_releve`).
    def planning(intervalle: str) -> str:
        poste = InstancePoste(tmp_path / intervalle)
        poste.regler(intervalle_releve=intervalle)
        return _rendus(poste)["poste-releve.yaml"]["schedule"]

    assert planning("5min") == "every 5m"
    assert planning("2h") == "every 2h"

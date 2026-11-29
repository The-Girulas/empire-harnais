"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par `gardes_forge`.

Les réglages passent par un dictionnaire ; seule la valeur de la clé change entre deux passages.
"""

from __future__ import annotations

import time

import pytest

from empire_harnais.releve import approbations

from .montage_v2_10 import (
    ATELIER,
    FORGE,
    ORCH,
    Flux,
    Lieux,
    ecrire,
    garde,
    module,
    permis,
    refuse,
    reglages_base,
)


@pytest.fixture
def lieux(tmp_path) -> Lieux:
    return Lieux.poser(tmp_path)


def test_r39_gardes_forge__catastrophiques(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/deny.py:60 (`gardes_forge.catastrophiques`), posés
    # sous `approvals.deny` de l'orchestratrice par src/empire_harnais/releve/approbations.py:71.
    a = reglages_base(lieux, {"catastrophiques": ["alpha-interdit *"]})
    b = reglages_base(lieux, {"catastrophiques": ["beta-interdit *"]})
    motifs_a = approbations.motifs(a, ORCH)
    motifs_b = approbations.motifs(b, ORCH)
    assert motifs_a == ["alpha-interdit *"]
    assert motifs_b == ["beta-interdit *"]


def test_r39_gardes_forge__sous_commandes(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/deny.py:45 (`gardes_forge.sous_commandes`).
    m = module()
    a = m.motifs_deny(reglages_base(lieux, {"sous_commandes": ["config"]}))
    b = m.motifs_deny(reglages_base(lieux, {"sous_commandes": ["cron"]}))
    assert a == [
        "hermes config",
        "hermes config *",
        "hermes * config",
        "hermes * config *",
    ]
    assert b == ["hermes cron", "hermes cron *", "hermes * cron", "hermes * cron *"]


def test_r39_gardes_forge__general(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/reglages.py:140 (`gardes_forge.general`).
    cible = lieux.hermes / "config.yaml"
    forge = garde(reglages_base(lieux, {"general": FORGE}), profil=FORGE)
    atelier = garde(reglages_base(lieux, {"general": ATELIER}), profil=FORGE)
    refuse(ecrire(forge, cible))
    permis(ecrire(atelier, cible))


def test_r39_gardes_forge__profils(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/reglages.py:142 (`gardes_forge.profils`).
    cible = lieux.hermes / "config.yaml"
    gardee = garde(reglages_base(lieux, {"profils": [FORGE]}), profil=FORGE)
    autre = garde(reglages_base(lieux, {"profils": [ATELIER]}), profil=FORGE)
    refuse(ecrire(gardee, cible))
    permis(ecrire(autre, cible))


def test_r39_gardes_forge__exceptions(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/garde.py:117 (`gardes_forge.exceptions`).
    cible = lieux.hermes / "cron" / "jobs.json"
    sans = garde(reglages_base(lieux, {"exceptions": []}))
    avec = garde(reglages_base(lieux, {"exceptions": ["cron"]}))
    refuse(ecrire(sans, cible))
    permis(ecrire(avec, cible))


def test_r39_gardes_forge__delai_s(lieux):
    # Lecteur : src/empire_harnais/gardes_forge/garde.py:121 (`gardes_forge.delai_s`, l'attente du flux).
    cible = lieux.hermes / "config.yaml"

    def lent(flux: Flux):
        def ecrire_flux(evenement):
            time.sleep(0.6)
            flux(evenement)

        return ecrire_flux

    long = Flux()
    refuse(ecrire(garde(reglages_base(lieux, {"delai_s": 5}), flux=lent(long)), cible))
    court = Flux()
    refuse(
        ecrire(garde(reglages_base(lieux, {"delai_s": 0.1}), flux=lent(court)), cible)
    )
    assert [e["statut"] for e in long.evenements] == ["bloque"]
    assert court.evenements == []

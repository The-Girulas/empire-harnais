"""R39, part de J5 (lot L1) : l'essai à deux valeurs de `garde.profils_en_service`, lue par la
garde des cartes d'essai des lanceurs."""

from __future__ import annotations

import pytest

from empire_harnais.lanceurs import commun


def test_r39_garde__profils_en_service():
    # Lecteur : src/empire_harnais/lanceurs/commun.py:100 (`garde.profils_en_service`).
    def garde(en_service: list[str]) -> None:
        reglages = {"garde": {"profils_en_service": en_service}}
        commun.garder("poste-essai", "chasseur", reglages)

    garde(["default", "poste"])  # le profil visé n'est pas en service : rien à garder
    with pytest.raises(commun.Arret, match="garde.profils_en_service"):
        garde(["default", "chasseur"])

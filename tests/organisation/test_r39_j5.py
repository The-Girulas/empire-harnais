"""R39, part de J5 (lot L1) : l'essai à deux valeurs de `generaux.*.chef`.

Ce dossier n'a pas de `__init__.py` : le fichier s'importe comme module de premier rang.
"""

from __future__ import annotations

from empire_harnais.organisation import structure


def test_r39_generaux__chef():
    # Lecteur : src/empire_harnais/organisation/structure.py:31 (`generaux.<profil>.chef`).
    def envergure(chef: str) -> dict[str, list[str]]:
        reglages = {
            "profils": {"orchestrateur": "default"},
            "generaux": {"chasseur": {}, "juriste": {"chef": chef}},
        }
        return structure.envergure(reglages)

    assert envergure("chasseur") == {"default": ["chasseur"], "chasseur": ["juriste"]}
    assert envergure("default") == {"default": ["chasseur", "juriste"]}

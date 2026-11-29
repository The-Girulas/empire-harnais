"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés `bases.*` lues par `cartes`."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.cartes import commun

from .aides import creer_base


def _reglages(tmp_path: Path, bases: dict) -> dict:
    return {"chemins": {"hermes": str(tmp_path / "hermes")}, "bases": bases}


def test_r39_bases__attente_verrou_ms(tmp_path):
    # Lecteur : src/empire_harnais/cartes/commun.py:138 (le délai de la connexion rendue).
    base = creer_base(tmp_path / "kanban.db")

    def delai(attente: int) -> int:
        with commun.ouvrir_copie(
            base, _reglages(tmp_path, {"attente_verrou_ms": attente})
        ) as con:
            return con.execute("PRAGMA busy_timeout").fetchone()[0]

    assert delai(250) == 250
    assert delai(4000) == 4000


def test_r39_bases__copie(tmp_path):
    # Lecteurs : src/empire_harnais/cartes/commun.py:163 et :164 (`bases.copie.*`).
    base = creer_base(tmp_path / "kanban.db")
    taille = base.stat().st_size
    assert taille > 1

    def copier(plafond: int):
        reglages = _reglages(
            tmp_path, {"copie": {"plafond_octets": plafond, "clonage": False}}
        )
        with commun.copie_privee(
            base, reglages, prefixe="r39-", garde=tmp_path / "hermes"
        ) as privee:
            return privee.stat().st_size

    with pytest.raises(commun.CopieRefusee, match="bases.copie.plafond_octets"):
        copier(taille - 1)
    assert copier(taille + 1) == taille

"""Essais du soldat de C12 : ce que la porte de lecture reprend du crochet d'écriture.

`empire_harnais.portes.zones` ne tire pas `irreversible` : le harnais réduit de
tests/portes/test_hermes_reel.py copie `portes` et ce qu'il importe, et l'irréversible y
changerait les crochets éprouvés (voir la docstring du module). Ces essais gardent la reprise
fidèle à l'original : la lecture du profil, les noms des zones, les en-têtes V4A, les formes
d'un chemin.
"""

from __future__ import annotations

import pytest
from installation.copie_reduite import SOCLE, fermeture

from empire_harnais.irreversible import ecriture
from empire_harnais.portes import zones

# Les modules de la copie réduite de test_hermes_reel.py.
REDUIT = (*SOCLE, "patron", "garde", "registres", "flux", "portes", "schema")


def test_c12_soldat_la_copie_reduite_ne_tire_pas_l_irreversible():
    copies = fermeture(REDUIT)
    assert "irreversible" not in copies and "observateur" not in copies, copies


def test_c12_soldat_les_noms_des_zones_sont_ceux_du_crochet_d_ecriture():
    interdits = dict(ecriture.INTERDITS)
    for cle in zones.CLES_ZONES:
        assert zones.NOMS[cle] == interdits[cle]


def test_c12_soldat_les_en_tetes_v4a_sont_ceux_du_crochet_d_ecriture():
    assert zones.EN_TETE_V4A.pattern == ecriture.EN_TETE_V4A.pattern
    assert zones.EN_TETE_V4A.flags == ecriture.EN_TETE_V4A.flags
    assert zones.DEPLACEMENT_V4A.pattern == ecriture.DEPLACEMENT_V4A.pattern
    assert zones.DEPLACEMENT_V4A.flags == ecriture.DEPLACEMENT_V4A.flags


class _Ctx:
    def __init__(self, nom):
        self.profile_name = nom


@pytest.mark.parametrize(
    "home, epingle, ctx",
    [
        (None, None, None),
        (None, None, "juriste"),
        (None, "poste", "juriste"),
        ("racine", None, "juriste"),
        ("profil", "poste", None),
        ("ailleurs", None, "chasseur"),
    ],
)
def test_c12_soldat_le_profil_se_lit_comme_le_crochet_d_ecriture(
    tmp_path, monkeypatch, home, epingle, ctx
):
    racine = tmp_path / "hermes"
    (racine / "profiles" / "juriste-essai").mkdir(parents=True)
    reglages = {"chemins": {"hermes": str(racine)}}
    for variable in ("HERMES_HOME", "HERMES_PROFILE", "HERMES_PROFILE_NAME"):
        monkeypatch.delenv(variable, raising=False)
    maisons = {
        "racine": racine,
        "profil": racine / "profiles" / "juriste-essai",
        "ailleurs": tmp_path / "ailleurs",
    }
    if home is not None:
        monkeypatch.setenv("HERMES_HOME", str(maisons[home]))
    if epingle is not None:
        monkeypatch.setenv("HERMES_PROFILE", epingle)
    contexte = _Ctx(ctx)
    assert zones.profil_de_l_appel(reglages, contexte) == ecriture.profil_de_l_appel(
        reglages, contexte
    )


@pytest.mark.parametrize(
    "brut",
    ["~/empire/Prive/note.md", "~", "/a/b/../c", "/tmp/c12-lien", "relatif/x.md"],
)
def test_c12_soldat_les_formes_sont_celles_du_crochet_d_ecriture(brut):
    for tache in (None, "", "sess-c12"):
        assert zones.formes(brut, tache) == ecriture.formes(brut, tache)

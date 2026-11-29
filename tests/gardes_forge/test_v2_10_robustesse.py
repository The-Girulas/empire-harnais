"""V2-10, la robustesse : V210-6 (vite, sans jamais lever), V210-7 (la panne), V210-8 (le flux).

Spécification : [source privée].
"""

from __future__ import annotations

import json
import os
import time

import pytest

from .montage_v2_10 import (
    MARQUE,
    ORCH,
    Flux,
    Lieux,
    ecrire,
    garde,
    permis,
    refuse,
    reglages_base,
    v4a,
)


@pytest.fixture
def lieux(tmp_path) -> Lieux:
    return Lieux.poser(tmp_path)


# ------------------------------------------------------------------ V210-6, sans jamais lever


CHARGES_FAUSSES = [
    {},
    {"tool_name": None},
    {"tool_name": 3},
    {"tool_name": ["write_file"]},
    {"tool_name": "write_file"},
    {"tool_name": "write_file", "args": None},
    {"tool_name": "write_file", "args": ["path", "x"]},
    {"tool_name": "write_file", "args": "path=x"},
    {"tool_name": "write_file", "args": {"path": ["x"]}},
    {"tool_name": "write_file", "args": {"path": b"/x"}},
    {"tool_name": "patch", "args": {"patch": 5}},
    {"tool_name": "patch", "args": {"patch": None, "path": None}},
    {"tool_name": "patch", "args": {"patch": "*** Move File: a ->"}},
    {"tool_name": "patch", "args": {"patch": "*** Update File:"}},
    {"tool_name": "terminal", "args": {"command": None}},
]


@pytest.mark.parametrize("charge", CHARGES_FAUSSES)
def test_v210_6_aucune_entree_ne_fait_lever(lieux, charge):
    g = garde(reglages_base(lieux))
    r = g.pre_tool_call(**charge)
    assert r is None or (isinstance(r, dict) and r.get("action") == "block")


@pytest.mark.parametrize("nom", [None, 3, ["write_file"]])
def test_v210_6_tool_name_absent_ou_non_texte_rend_none(lieux, nom):
    g = garde(reglages_base(lieux))
    assert g.pre_tool_call(args={"path": str(lieux.hermes / "config.yaml")}) is None
    assert g.pre_tool_call(tool_name=nom, args={"path": str(lieux.hermes)}) is None


def _leve(*_a, **_k):
    raise RuntimeError("panne injectée")


def test_v210_6_pannes_injectees_sans_lever(lieux):
    cible = str(lieux.hermes / "config.yaml")
    for g in (
        garde(_leve),
        garde(reglages_base(lieux), profil=_leve),
        garde(reglages_base(lieux), flux=_leve),
    ):
        r = g.pre_tool_call(tool_name="write_file", args={"path": cible})
        assert isinstance(r, dict) and r.get("action") == "block"


class EnvironQuiLeve(dict):
    def get(self, *_a, **_k):
        raise RuntimeError("environ illisible")

    def __getitem__(self, _k):
        raise RuntimeError("environ illisible")

    def __contains__(self, _k):
        raise RuntimeError("environ illisible")


def test_v210_6_environ_qui_leve(lieux):
    g = garde(reglages_base(lieux), environ=EnvironQuiLeve())
    refuse(ecrire(g, lieux.hermes / "config.yaml"), panne=None)
    r = ecrire(g, "relatif.txt")
    assert r is None or (isinstance(r, dict) and r.get("action") == "block")


def test_v210_6_une_exception_interne_vaut_refus_de_panne(lieux, monkeypatch):
    def boum(*_a, **_k):
        raise RuntimeError("boum")

    g = garde(reglages_base(lieux))
    monkeypatch.setattr(os.path, "realpath", boum)
    refuse(ecrire(g, lieux.atelier / "a.txt"), panne=True)
    permis(ecrire(g, lieux.atelier / "a.txt", outil="read_file"))


def _lent(duree: float, flux: Flux):
    def ecrire_flux(evenement):
        time.sleep(duree)
        flux(evenement)

    return ecrire_flux


def test_v210_6_essai_delai_5_puis_0_3(lieux):
    cible = lieux.hermes / "config.yaml"
    attendu = Flux()
    g = garde(reglages_base(lieux, {"delai_s": 5}), flux=_lent(2.0, attendu))
    debut = time.monotonic()
    refuse(ecrire(g, cible))
    assert time.monotonic() - debut >= 1.9
    assert len(attendu.evenements) == 1

    abandonne = Flux()
    g = garde(reglages_base(lieux, {"delai_s": 0.3}), flux=_lent(2.0, abandonne))
    debut = time.monotonic()
    refuse(ecrire(g, cible))
    assert time.monotonic() - debut < 1.3
    assert abandonne.evenements == []


def test_v210_6_mille_appels_en_moins_de_deux_secondes(lieux):
    g = garde(reglages_base(lieux))
    dedans = str(lieux.hermes / "config.yaml")
    dehors = str(lieux.atelier / "a.txt")
    espace = str(lieux.hermes / "kanban" / "workspaces" / "t_1" / "a.txt")
    debut = time.monotonic()
    for i in range(250):
        g.pre_tool_call(tool_name="write_file", args={"path": dedans, "content": "x"})
        g.pre_tool_call(tool_name="write_file", args={"path": dehors, "content": "x"})
        g.pre_tool_call(tool_name="patch", args={"path": espace, "mode": "replace"})
        g.pre_tool_call(tool_name="read_file", args={"path": dedans})
    assert time.monotonic() - debut < 2.0


# ------------------------------------------------------------------ V210-7, la panne


def test_v210_7_un_reglage_refuse_juge_en_panne(lieux):
    g = garde(reglages_base(lieux, {"delai_s": 0}))
    message = refuse(ecrire(g, lieux.hermes / "config.yaml"), panne=True)
    assert "gardes_forge.delai_s" in message
    permis(ecrire(g, lieux.atelier / "a.txt"))


def test_v210_7_en_panne_tout_profil_est_juge(lieux):
    g = garde(reglages_base(lieux, {"outils": "write_file"}), profil=ORCH)
    refuse(ecrire(g, lieux.hermes / "config.yaml"), panne=True)
    permis(ecrire(g, lieux.atelier / "a.txt"))


def test_v210_7_en_panne_les_outils_et_exceptions_par_defaut(lieux):
    g = garde(reglages_base(lieux, {"outils": ["autre"], "inconnue": 1}))
    refuse(
        ecrire(g, lieux.hermes / "config.yaml", outil="patch", mode="replace"),
        panne=True,
    )
    permis(ecrire(g, lieux.hermes / "config.yaml", outil="autre"))
    permis(ecrire(g, lieux.hermes / "kanban" / "workspaces" / "t_1" / "a.txt"))


def test_v210_7_le_general_absent_juge_en_panne(lieux):
    reglages = reglages_base(lieux)
    reglages["generaux"] = {"autre": {}}
    g = garde(reglages)
    message = refuse(ecrire(g, lieux.hermes / "config.yaml"), panne=True)
    assert "gardes_forge.general" in message
    permis(ecrire(g, lieux.atelier / "a.txt"))


def test_v210_7_reglages_illisibles_tout_ecrit_refuse(lieux):
    def illisibles():
        raise RuntimeError("cause-x")

    g = garde(illisibles)
    message = refuse(ecrire(g, lieux.atelier / "a.txt"), panne=True)
    assert "cause-x" in message
    permis(ecrire(g, lieux.atelier / "a.txt", outil="read_file"))


@pytest.mark.parametrize("chemins", [{}, {"hermes": None}, {"hermes": 3}, None])
def test_v210_7_racine_illisible_tout_ecrit_refuse(lieux, chemins):
    reglages = reglages_base(lieux, {"delai_s": "x"}, chemins=chemins)
    if chemins is None:
        del reglages["chemins"]
    g = garde(reglages)
    refuse(ecrire(g, lieux.atelier / "a.txt"), panne=True)


# ------------------------------------------------------------------ V210-8, le flux


def test_v210_8_un_refus_un_evenement_sans_valeur(lieux):
    flux = Flux()
    g = garde(reglages_base(lieux), flux=flux)
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    assert flux.evenements == [
        {
            "source": "gardes_forge",
            "type": "config_hermes",
            "statut": "bloque",
            "outil": "write_file",
            "profil": "forge",
        }
    ]
    texte = json.dumps(flux.evenements, ensure_ascii=False)
    assert MARQUE not in texte
    assert str(lieux.hermes) not in texte
    assert "config.yaml" not in texte


def test_v210_8_un_patch_refuse_ne_verse_pas_son_corps(lieux):
    flux = Flux()
    g = garde(reglages_base(lieux), flux=flux)
    corps = v4a(f"*** Add File: {lieux.hermes / 'neuf.txt'}")
    refuse(ecrire(g, outil="patch", mode="patch", patch=corps))
    assert len(flux.evenements) == 1
    assert MARQUE not in json.dumps(flux.evenements, ensure_ascii=False)
    assert flux.evenements[0]["outil"] == "patch"


def test_v210_8_la_panne_au_flux(lieux):
    flux = Flux()
    g = garde(reglages_base(lieux, {"delai_s": 0}), flux=flux)
    refuse(ecrire(g, lieux.hermes / "config.yaml"), panne=True)
    assert [e["statut"] for e in flux.evenements] == ["panne"]


def test_v210_8_profil_inconnu_sans_cle_profil(lieux):
    flux = Flux()
    g = garde(reglages_base(lieux), profil=None, flux=flux)
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    assert len(flux.evenements) == 1
    assert "profil" not in flux.evenements[0]
    assert set(flux.evenements[0]) == {"source", "type", "statut", "outil"}


def test_v210_8_un_appel_permis_n_ecrit_rien(lieux):
    flux = Flux()
    g = garde(reglages_base(lieux), flux=flux)
    permis(ecrire(g, lieux.atelier / "a.txt"))
    permis(ecrire(g, lieux.hermes / "config.yaml", outil="read_file"))
    permis(ecrire(garde(reglages_base(lieux), profil=ORCH, flux=flux), lieux.hermes))
    assert flux.evenements == []


def test_v210_8_essai_flux_vrai_puis_faux(lieux):
    cible = lieux.hermes / "config.yaml"
    flux = Flux()
    refuse(ecrire(garde(reglages_base(lieux, {"flux": True}), flux=flux), cible))
    assert len(flux.evenements) == 1
    flux = Flux()
    refuse(ecrire(garde(reglages_base(lieux, {"flux": False}), flux=flux), cible))
    assert flux.evenements == []


def test_v210_8_un_ecrivain_qui_leve_ne_change_pas_le_verdict(lieux):
    g = garde(reglages_base(lieux), flux=_leve)
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    permis(ecrire(g, lieux.atelier / "a.txt"))

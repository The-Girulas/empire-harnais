"""Les défauts du module flux passent le chargeur du harnais (A1), et empire.yaml les remplace.

Le chargeur réel est appelé avec le schéma réel du dépôt et les seuls défauts de ce module
(`dossier_modules`), pour que ce test ne dépende pas de l'état des autres modules.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.flux import reglages as rg

SCHEMA = config.SCHEMA  # ressource du paquet (I1), lue par importlib.resources


@pytest.fixture
def modules_flux(tmp_path) -> Path:
    dossier = tmp_path / "modules" / "flux"
    dossier.mkdir(parents=True)
    shutil.copy(config.PAQUET / "flux" / "defauts.yaml", dossier / "defauts.yaml")
    return dossier.parent


@pytest.mark.skipif(
    not SCHEMA.is_file(), reason="schéma du harnais (A1) pas encore livré"
)
def test_les_defauts_du_flux_sont_acceptes_et_l_utilisateur_gagne(
    tmp_path, modules_flux
):
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(
        yaml.safe_dump(
            {"chemins": {"empire": str(tmp_path / "E")}, "flux": {"kanban": {"lot": 7}}}
        ),
        encoding="utf-8",
    )
    resultat = config.charger_detail(fichier, dossier_modules=modules_flux)
    assert [e.ligne() for e in resultat.erreurs] == []
    assert config.valeur(resultat.reglages, "flux.kanban.lot") == 7
    assert config.valeur(resultat.reglages, "flux.statuts_outil.blocked") == "bloque"
    assert rg.dossier_flux(resultat.reglages) == tmp_path / "E" / "Flux"


def test_le_jeton_chemins_empire_et_les_chemins_par_defaut():
    reglages = {"chemins": {"empire": "/a/Empire", "flux": "<chemins.empire>/Flux"}}
    assert rg.dossier_flux(reglages) == Path("/a/Empire/Flux")
    assert rg.dossier_flux({}) == Path("~/empire/Bibliotheque/Flux").expanduser()
    assert rg.dossier_hermes({}) == Path("~/.hermes").expanduser()


def test_les_curseurs_vivent_hors_du_vault(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "etat"))
    assert rg.dossier_curseurs({}) == tmp_path / "etat" / "empire-harnais" / "flux"
    monkeypatch.delenv("XDG_STATE_HOME")
    assert (
        rg.dossier_curseurs({})
        == Path("~/.local/state/empire-harnais/flux").expanduser()
    )

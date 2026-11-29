"""Le fichier de réglages de l'observateur, rangé par foyer Hermes (paquet V1, R02, R60).

`configurer()` range le chemin d'empire.yaml sous le foyer courant ; `kanban_task_completed` le
reprend sous le foyer de l'appel. Dans une passerelle multiplexée, deux profils réglés chacun sur
leur empire.yaml écrivent donc chacun à leur flux et à leur état, jamais à ceux du dernier réglé.
Un foyer jamais réglé, dans Hermes, ne lit pas `./empire.yaml` : rien n'est écrit, le journal le
dit, et le lecteur de task_events (`empire observateur relire`) rattrapera la clôture.

Éprouvé dans le vrai Hermes (tests/portes/multi_profil_reel.py, mode `modules`), une clôture hors
agent (sans worker ni run) : l'observateur la journalise au flux du profil.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.irreversible import reglages as reglages_irreversible
from empire_harnais.observateur import crochets

_SPEC = importlib.util.spec_from_file_location(
    "hermes_isole_observateur", Path(__file__).parents[1] / "portes" / "hermes_isole.py"
)
hi = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(hi)

SCRIPT = hi.ICI / "multi_profil_reel.py"
A, B, C = "a-essai", "b-essai", "c-essai"


def _empire(dossier: Path, racine: Path) -> Path:
    for sous in ("Empire/Flux", "etat"):
        (dossier / sous).mkdir(parents=True, exist_ok=True)
    donnees = {
        "chemins": {
            "empire": str(dossier / "Empire"),
            "flux": str(dossier / "Empire" / "Flux"),
            "personnel": str(dossier / "Prive"),
            "banc_cache": str(dossier / "Banc-secret"),
            "hermes": str(racine),
        },
        "flux": {"kanban": {"curseurs": str(dossier / "etat" / "flux")}},
        "observateur": {"etat": str(dossier / "etat" / "observateur")},
        "irreversible": {
            "classes_instance": [],
            "verrou_plafonds": str(dossier / "etat" / "plafonds.lock"),
        },
        "garde": {
            "journal": str(dossier / "garde.jsonl"),
            "dossier_autorisations": str(dossier / "autorisations"),
        },
    }
    fichier = dossier / "empire.yaml"
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    config.charger(fichier)
    return fichier


def _flux(dossier: Path) -> list[dict]:
    return hi.lignes_du_flux(dossier / "Empire" / "Flux")


def test_hors_de_hermes_une_seule_cle(tmp_path, monkeypatch):
    """Hors de Hermes, `configurer()` puis un autre HERMES_HOME : le fichier réglé reste lu."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    fichier = _empire(tmp_path / "a", tmp_path / "hermes")
    try:
        crochets.configurer(str(fichier))
        monkeypatch.setenv("HERMES_HOME", str(tmp_path / "ailleurs"))
        assert reglages_irreversible.foyer() == reglages_irreversible.HORS_HERMES
        assert crochets.chemin_configure() == str(fichier)
    finally:
        crochets.configurer(None)


@hi.exige_hermes
@pytest.mark.parametrize("ordre", [[A, B], [B, A]], ids=["a-puis-b", "b-puis-a"])
def test_chaque_foyer_ecrit_a_son_flux(tmp_path, ordre):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    for nom in (A, B, C):
        (racine / "profiles" / nom).mkdir(parents=True)
    fichiers = {A: _empire(tmp_path / "a", racine), B: _empire(tmp_path / "b", racine)}
    # Le répertoire courant porte un empire.yaml : un foyer jamais réglé ne doit pas le lire.
    courant = _empire(tmp_path / "courant", racine).parent
    plan = {
        "mode": "modules",
        "ordre": ordre,
        "jamais_regle": C,
        "harnais_src": str(src),
        "config": {nom: str(f) for nom, f in fichiers.items()},
    }
    (tmp_path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    rapport = hi.lancer(
        SCRIPT,
        str(tmp_path / "plan.json"),
        racine=racine,
        maison=tmp_path / "maison",
        cwd=courant,
    )

    carte = rapport["carte"]
    for dossier in (tmp_path / "a", tmp_path / "b"):
        (ligne,) = _flux(dossier)
        assert (ligne["source"], ligne["type"], ligne["statut"], ligne["carte"]) == (
            "observateur",
            "cloture",
            "cloture_humaine_sans_artefact",
            carte,
        )
    # Le foyer jamais réglé : rien au flux du répertoire courant, la panne dite au journal.
    assert _flux(courant) == []
    assert any("non réglé" in x for x in rapport["journal"]), rapport["journal"]

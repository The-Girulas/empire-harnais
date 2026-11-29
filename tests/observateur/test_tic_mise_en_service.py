"""La mise en service au tic (fiche C2 de W2) : `flux.tic.observateur_initialise` suffit-il pour
l'observateur ? Oui, pour chaque board qui a déjà une histoire au moment de l'activation : son
premier tic pose le curseur de l'observateur en fin de table et ne traite rien (flux/tic.py,
`_observer` ; observateur/lecteur.py, `curseur_present`). Le flux, lui, n'a pas ce repli : sans
`empire flux kanban --initialiser`, son premier tic écrit toute l'histoire du board.

Le Tableau est écrit par le vrai Hermes (scénario « tout » : clôtures sans artefact, clôtures
humaines, cartes en « stale ») ; le tic est appelé avec la charge de Hermes."""

from __future__ import annotations

from pathlib import Path

from empire_harnais.flux.tic import Tic

from .conftest import lignes_du_flux, registre_de
from .hermes_reel import exige_hermes

pytestmark = exige_hermes


def charge(board: str) -> dict:
    return {"board": board, "profile_name": "default", "dry_run": False,
            "outcome": "idle", "result": object()}  # fmt: skip


def tic_de(reglages: dict) -> Tic:
    reglages["flux"]["tic"] = {**reglages["flux"]["tic"], "fond": False}
    return Tic(reglages)


def test_le_premier_tic_pose_le_curseur_de_l_observateur_sans_rien_rejouer(tableau):
    reglages, _ = tableau
    tic = tic_de(reglages)
    for board in ("default", "chantier"):
        tic(**charge(board))
    observateur = [x for x in lignes_du_flux(reglages) if x["source"] == "observateur"]
    assert observateur == [] and "P-OBS" not in registre_de(reglages)
    etat = Path(reglages["observateur"]["etat"])
    assert {f.name for f in etat.glob("curseur-*.json")} == {
        "curseur-default.json",
        "curseur-chantier.json",
    }


def test_sans_initialisation_le_premier_tic_du_flux_ecrit_toute_l_histoire(tableau):
    """D'où la commande de la fiche C2 avant l'activation : `empire flux kanban --initialiser`."""
    reglages, _ = tableau
    tic_de(reglages)(**charge("default"))
    assert (
        len([x for x in lignes_du_flux(reglages) if x["source"] == "task_events"]) > 0
    )


def test_apres_l_initialisation_du_flux_le_premier_tic_n_ecrit_rien(tableau):
    from empire_harnais.flux.kanban import synchroniser

    reglages, _ = tableau
    synchroniser(reglages, initialiser=True)
    tic = tic_de(reglages)
    for board in ("default", "chantier"):
        tic(**charge(board))
    assert lignes_du_flux(reglages) == []

"""Le rattrapage par task_events : toutes les clôtures et tous les « stale », lus en lecture seule
avec un curseur ; une seconde lecture ne double rien."""

from __future__ import annotations

import shutil
from collections import Counter
from pathlib import Path

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.lecteur import relire

from .conftest import lignes_du_flux, registre_de
from .hermes_reel import exige_hermes

pytestmark = exige_hermes


def statuts(reglages: dict) -> Counter:
    return Counter(
        (ligne["type"], ligne["statut"]) for ligne in lignes_du_flux(reglages)
    )


def actions(rapports) -> Counter:
    total: Counter = Counter()
    for rapport in rapports:
        total.update(rapport.actions)
    return total


def test_une_lecture_rattrape_chaque_voie(tableau):
    reglages, rapport = tableau
    rapports = relire(reglages)
    assert {r.board for r in rapports} == {"default", "chantier"}
    assert all(r.anomalie is None and r.erreurs == [] for r in rapports)
    assert actions(rapports)["reprise"] == 1
    # Desktop et terminal, sur des cartes jamais prises. W2 : l'appel direct de `complete_task`
    # sur « une », pendant le run de son worker, est une clôture hors outil (hors patron : rien).
    assert actions(rapports)["journalisee"] == 2
    assert actions(rapports)["hors_patron"] >= 1
    # « trois » et « triage » (3 stale de suite) bloquées ; « deux » (2) et « une » sous le seuil
    assert actions(rapports)["bloquee"] == 2 and "non_bloquee" not in actions(rapports)
    assert actions(rapports)["sous_le_seuil"] > 0
    assert statuts(reglages) == Counter(
        {
            ("cloture", "sans_artefact"): 1,
            ("cloture", "cloture_humaine_sans_artefact"): 2,
            ("stale", "bloquee"): 2,
        }
    )
    ids = rapport["clotures"]["ids"]
    assert f"P-OBS-default-{ids['agent_sans']}" in registre_de(reglages)


def test_une_seconde_lecture_ne_double_rien(tableau):
    reglages, _ = tableau
    relire(reglages)
    avant = (registre_de(reglages), lignes_du_flux(reglages))
    seconde = relire(reglages)
    assert sum(r.lus for r in seconde) == 0
    assert (registre_de(reglages), lignes_du_flux(reglages)) == avant


def test_curseur_perdu_rien_ne_double(tableau):
    """Sans curseur, tout est relu ; l'état local tient l'idempotence."""
    reglages, _ = tableau
    relire(reglages)
    avant = (registre_de(reglages), lignes_du_flux(reglages))
    for fichier in Path(reglages["observateur"]["etat"]).glob("curseur-*.json"):
        fichier.unlink()
    relue = relire(reglages)
    assert sum(r.lus for r in relue) > 0
    assert (registre_de(reglages), lignes_du_flux(reglages)) == avant


def test_initialiser_part_de_la_fin_sans_rien_traiter(tableau):
    reglages, _ = tableau
    rapports = relire(reglages, initialiser=True)
    assert all(r.curseur > 0 for r in rapports)
    assert lignes_du_flux(reglages) == [] and "P-OBS" not in registre_de(reglages)
    assert sum(r.lus for r in relire(reglages)) == 0


def test_un_curseur_d_une_autre_base_est_une_anomalie(tableau, tmp_path):
    reglages, _ = tableau
    db = K.chemin_db(reglages, "default")
    relire(reglages, board="default", db=db)
    autre = tmp_path / "autre.db"
    shutil.copy(db, autre)
    (rapport,) = relire(reglages, board="default", db=autre)
    assert rapport.anomalie and "autre base" in rapport.anomalie
    assert rapport.lus == 0

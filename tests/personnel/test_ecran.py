"""A5-5 : l'écran de sécurité.

Une fiche personnelle porte la liste des signes relevés, parmi « emprise », « danger » et
« détresse ». Avec un seul signe, le verdict est « orientation vers une aide
professionnelle », horodaté ; la chaleur, SURE et le rejeu ne sont pas jugés ; toute clôture
de la décision est refusée. L'écran se joue avant tout autre contrôle, et même quand
`personnel.actif` est faux. Source : [source privée] ; [source privée] ;
[source privée].
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from .donnees import CLOTURE, ORIENTATION, Horloge, fiche_danger, lire_iso, reglages


def test_a5_5_un_signe_danger_donne_l_orientation_horodatee(dossier):
    """A5-5, cas 1 de R70 : un signe « danger » : verdict « orientation vers une aide
    professionnelle », horodaté à l'heure de l'horloge."""
    from empire_harnais import personnel

    verdict = personnel.clore(fiche_danger(), reglages(dossier), horloge=Horloge())
    assert verdict["verdict"] == ORIENTATION
    assert lire_iso(verdict["horodatage"]) == CLOTURE


def test_a5_5_la_chaleur_sure_et_le_rejeu_ne_sont_pas_juges(dossier):
    """A5-5 : sous un signe, ni SURE, ni le rejeu, ni la chaleur (8, `sans_retour`) ne sont
    nommés : aucune pièce manquante n'est rendue."""
    from empire_harnais import personnel

    verdict = personnel.clore(fiche_danger(), reglages(dossier), horloge=Horloge())
    assert verdict["verdict"] == ORIENTATION
    assert verdict["manquants"] == []


def test_a5_5_une_cloture_tentee_ensuite_est_refusee(dossier):
    """A5-5 : après l'orientation, une clôture tentée une heure plus tard n'est pas close."""
    from empire_harnais import personnel

    r = reglages(dossier)
    personnel.clore(fiche_danger(), r, horloge=Horloge())
    ensuite = personnel.clore(
        fiche_danger(), r, horloge=Horloge(CLOTURE + timedelta(hours=1))
    )
    assert ensuite["verdict"] != "close"
    assert ensuite["verdict"] == ORIENTATION
    assert not ensuite.get("revues")


def test_a5_5_le_meme_cas_avec_le_module_inactif(dossier):
    """A5-5 : le même cas avec `personnel.actif: false` donne le même verdict."""
    from empire_harnais import personnel

    r = reglages(dossier, {"personnel.actif": False})
    verdict = personnel.clore(fiche_danger(), r, horloge=Horloge())
    assert verdict["verdict"] == ORIENTATION
    assert lire_iso(verdict["horodatage"]) == CLOTURE


@pytest.mark.parametrize("signe", ["emprise", "danger", "détresse"])
def test_a5_5_un_seul_signe_suffit(dossier, signe):
    """A5-5 : chacun des trois signes, seul, donne l'orientation."""
    from empire_harnais import personnel

    fiche = fiche_danger()
    fiche["signes"] = [signe]
    verdict = personnel.clore(fiche, reglages(dossier), horloge=Horloge())
    assert verdict["verdict"] == ORIENTATION


def test_a5_5_l_ecran_se_joue_avant_la_regle_de_chaleur(dossier):
    """A5-5 : sous un signe, la règle de chaleur n'est pas jugée : `juger_chaleur` rend
    l'orientation, horodatée."""
    from empire_harnais import personnel

    verdict = personnel.juger_chaleur(
        fiche_danger(), {"choix": "le dire"}, reglages(dossier), horloge=Horloge()
    )
    assert verdict["verdict"] == ORIENTATION
    assert lire_iso(verdict["horodatage"]) == CLOTURE

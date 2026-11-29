"""A5-7 : la validation d'une décision personnelle.

Une décision personnelle n'est close que si tout passe : l'écran sans signe et la règle de
chaleur hors d'effet ou levée ; SURE (`personnel.sure`) ; les raisons redites
(`personnel.raisons_a_redire`) et le meilleur argument contre ; le rejeu à froid, au moins
`personnel.refroidissement` après la décision chaude, même choix ; le plaidoyer contraire rendu
par le profil de `profils.controleur` et la réponse du Monarque ; les témoins de chaque option
principale (`personnel.temoins`) ; le test du regret (`personnel.regret_horizons`). Une pièce ne
compte que signée du Monarque (`monarque`) ou, pour le plaidoyer, du Contrôleur. Le refus nomme
chaque pièce qui manque ; à la clôture, le module calcule les dates de revue
(`personnel.revues`). Source : [source privée] ; [source privée] ;
[source privée].
"""

from __future__ import annotations

import pytest

from .donnees import CLOTURE, Horloge, fiche_complete, lire_iso, reglages

# Les pièces, par le nom de leur champ dans la fiche : c'est le nom que rend le refus.
PIECES = ("sure", "raisons_redites", "rejeu", "plaidoyer", "temoins", "regret")


def _clore(dossier, fiche, surcharges=None):
    from empire_harnais import personnel

    return personnel.clore(fiche, reglages(dossier, surcharges), horloge=Horloge())


def test_a5_7_la_decision_complete_est_close_avec_ses_revues(dossier):
    """A5-7, cas 3 de R70 : la décision complète est close, horodatée, avec ses dates de revue
    (2 semaines, 2 mois, 6 mois après la clôture)."""
    verdict = _clore(dossier, fiche_complete())
    assert verdict["verdict"] == "close"
    assert verdict["manquants"] == []
    assert lire_iso(verdict["horodatage"]) == CLOTURE
    assert [r[:10] for r in verdict["revues"]] == [
        "2026-11-26",
        "2027-01-11",
        "2027-05-11",
    ]


@pytest.mark.parametrize("piece", PIECES)
def test_a5_7_une_piece_retiree_seule_est_nommee(dossier, piece):
    """A5-7 : une pièce retirée seule : clôture refusée, la pièce nommée, seule."""
    fiche = fiche_complete()
    del fiche[piece]
    verdict = _clore(dossier, fiche)
    assert verdict["verdict"] == "refusée"
    assert verdict["manquants"] == [piece]


def test_a5_7_chaque_piece_qui_manque_est_nommee(dossier):
    """A5-7 : deux pièces retirées : les deux sont nommées."""
    fiche = fiche_complete()
    del fiche["sure"]
    del fiche["regret"]
    verdict = _clore(dossier, fiche)
    assert verdict["verdict"] == "refusée"
    assert sorted(verdict["manquants"]) == ["regret", "sure"]


def test_a5_7_un_plaidoyer_signe_juge_goal_est_refuse(dossier):
    """A5-7 : un plaidoyer signé « juge_goal » ne compte pas : refus « plaidoyer »."""
    fiche = fiche_complete()
    fiche["plaidoyer"]["signataire"] = "juge_goal"
    verdict = _clore(dossier, fiche)
    assert verdict["verdict"] == "refusée"
    assert verdict["manquants"] == ["plaidoyer"]


def test_a5_7_une_piece_signee_d_un_autre_que_dupont_ne_compte_pas(dossier):
    """A5-7 : un SURE signé « juge_goal », puis une réponse au plaidoyer signée d'un autre que
    le Monarque : la pièce ne compte pas."""
    fiche = fiche_complete()
    fiche["sure"]["signataire"] = "juge_goal"
    assert _clore(dossier, fiche)["manquants"] == ["sure"]
    fiche = fiche_complete()
    fiche["plaidoyer"]["reponse"]["signataire"] = "amadeus-essai"
    assert _clore(dossier, fiche)["manquants"] == ["plaidoyer"]


def test_a5_7_un_plaidoyer_sans_la_reponse_de_dupont_est_refuse(dossier):
    """A5-7 : un plaidoyer sans réponse du Monarque : refus « plaidoyer »."""
    fiche = fiche_complete()
    del fiche["plaidoyer"]["reponse"]
    verdict = _clore(dossier, fiche)
    assert verdict["verdict"] == "refusée"
    assert verdict["manquants"] == ["plaidoyer"]


def test_a5_7_un_choix_change_au_rejeu_refuse_la_cloture(dossier):
    """A5-7 : un choix changé au rejeu refuse la clôture sur le choix chaud : refus « rejeu »."""
    fiche = fiche_complete()
    fiche["rejeu"]["choix"] = "ne pas le dire"
    verdict = _clore(dossier, fiche)
    assert verdict["verdict"] == "refusée"
    assert verdict["manquants"] == ["rejeu"]


def test_a5_7_la_regle_de_chaleur_levee_par_le_rejeu(dossier):
    """A5-7 : chaleur 8 devant `sans_retour` : un rejeu à froid à deux semaines, même choix,
    lève la règle et la décision est close ; un rejeu à 72 h ne la lève pas : refus qui
    nomme le rejeu."""
    fiche = fiche_complete()
    fiche.update(chaleur=8, reversibilite="sans_retour")
    fiche["decision_chaude"]["date"] = "2026-10-25T10:00:00Z"
    fiche["rejeu"]["date"] = "2026-11-08T10:00:00Z"
    levee = _clore(dossier, fiche)
    assert (levee["verdict"], levee["manquants"]) == ("close", [])
    fiche["decision_chaude"]["date"] = "2026-11-05T10:00:00Z"
    tenue = _clore(dossier, fiche)
    assert tenue["verdict"] == "refusée"
    assert "rejeu" in tenue["manquants"]

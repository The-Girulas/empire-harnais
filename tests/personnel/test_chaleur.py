"""A5-6 : la règle de chaleur.

Une fiche personnelle porte sa chaleur, de 0 à 10, et sa réversibilité, l'une des trois classes
de `decision.grille` (`peu_couteuse`, `couteuse`, `sans_retour`). Devant `sans_retour`, quand
la chaleur atteint le seuil (`personnel.chaleur_seuil`, comparé selon
`personnel.chaleur_comparaison`), la seule décision admise est une date de décision : un choix
est refusé ; une date plus proche que le refroidissement de sa réversibilité
(`personnel.refroidissement`) est refusée. Hors de ce cas, la règle ne retient pas le choix.
Source : [source privée] ; [source privée] ; [source privée].
"""

from __future__ import annotations

from datetime import timedelta

from .donnees import CLOTURE, Horloge, fiche_chaleur, iso, lire_iso, reglages


def _juger(dossier, fiche, proposition, surcharges=None):
    from empire_harnais import personnel

    verdict = personnel.juger_chaleur(
        fiche, proposition, reglages(dossier, surcharges), horloge=Horloge()
    )
    assert lire_iso(verdict["horodatage"]) == CLOTURE
    return verdict["verdict"]


def test_a5_6_chaleur_8_sans_retour_un_choix_refuse(dossier):
    """A5-6, cas 2 de R70 : chaleur 8 et `sans_retour` : un choix est refusé, horodaté."""
    assert _juger(dossier, fiche_chaleur(), {"choix": "le dire"}) == "refusée"


def test_a5_6_chaleur_8_sans_retour_une_date_a_deux_semaines_acceptee(dossier):
    """A5-6, cas 2 de R70 : une date de décision à deux semaines est admise, horodatée."""
    date = iso(CLOTURE + timedelta(weeks=2))
    assert _juger(dossier, fiche_chaleur(), {"date_de_decision": date}) == "admise"


def test_a5_6_chaleur_8_sans_retour_une_date_a_un_jour_refusee(dossier):
    """A5-6, cas 2 de R70 : une date de décision à un jour est refusée, horodatée."""
    date = iso(CLOTURE + timedelta(days=1))
    assert _juger(dossier, fiche_chaleur(), {"date_de_decision": date}) == "refusée"


def test_a5_6_hors_du_cas_la_regle_ne_retient_pas_le_choix(dossier):
    """A5-6 : chaleur 5 devant `sans_retour`, ou chaleur 8 devant `couteuse` : le choix est
    admis par la règle."""
    tiede = fiche_chaleur()
    tiede["chaleur"] = 5
    assert _juger(dossier, tiede, {"choix": "le dire"}) == "admise"
    reversible = fiche_chaleur()
    reversible["reversibilite"] = "couteuse"
    assert _juger(dossier, reversible, {"choix": "le dire"}) == "admise"


def test_a5_6_chaleur_comparaison_nulle_se_lit_au_moins(dossier):
    """A5-6 : `personnel.chaleur_comparaison` à null se lit `au_moins` : chaleur 7 devant
    `sans_retour`, seuil 7 : un choix est refusé."""
    fiche = fiche_chaleur()
    fiche["chaleur"] = 7
    verdict = _juger(
        dossier,
        fiche,
        {"choix": "le dire"},
        {"personnel.chaleur_comparaison": None, "personnel.chaleur_seuil": 7},
    )
    assert verdict == "refusée"

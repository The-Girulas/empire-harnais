"""A5-8 : la demande du plaidoyer contraire.

Le module forme la demande de carte du plaidoyer, assignée au profil de `profils.controleur`.
Ses champs forment une liste fermée : la situation écrite à la troisième personne, les options,
le penchant du Monarque et ses raisons. Elle ne porte aucun champ d'Amadeus (avis, analyse,
recommandation, raisonnement, notes), ni aucun texte venu de ces champs. Elle n'est pas formée
tant que le penchant du Monarque n'est pas écrit. Elle ne dépend d'aucun code d'A3.
Source : [source privée] ; [source privée] ; [source privée].
"""

from __future__ import annotations

import json

from .donnees import CONTROLEUR, fiche_complete, phrase_temoin, reglages

CHAMPS_AMADEUS = ("avis", "analyse", "recommandation", "raisonnement", "notes")


def _fiche_avec_avis(temoin):
    fiche = fiche_complete()
    for champ in CHAMPS_AMADEUS:
        fiche[champ] = f"{champ} d'Amadeus : {temoin}"
    return fiche


def _cles(objet):
    """Toutes les clés des tables imbriquées d'un objet."""
    if isinstance(objet, dict):
        return set(objet) | {c for v in objet.values() for c in _cles(v)}
    if isinstance(objet, (list, tuple)):
        return {c for v in objet for c in _cles(v)}
    return set()


def test_a5_8_la_demande_est_assignee_au_controleur_en_liste_fermee(dossier):
    """A5-8 : la demande porte exactement `assignee` (le profil de `profils.controleur`) et
    `champs`, dont les clés sont exactement situation, options, penchant, raisons, tirés de
    la fiche."""
    from empire_harnais import personnel

    fiche = _fiche_avec_avis(phrase_temoin())
    demande = personnel.demande_plaidoyer(fiche, reglages(dossier))
    assert set(demande) == {"assignee", "champs"}
    assert demande["assignee"] == CONTROLEUR
    assert set(demande["champs"]) == {"situation", "options", "penchant", "raisons"}
    assert demande["champs"]["situation"] == fiche["situation"]
    assert list(demande["champs"]["options"]) == fiche["options"]
    assert demande["champs"]["penchant"] == fiche["penchant"]["option"]
    assert list(demande["champs"]["raisons"]) == fiche["penchant"]["raisons"]


def test_a5_8_aucun_champ_ni_texte_d_amadeus(dossier):
    """A5-8 : sur une fiche qui porte un avis d'Amadeus et une phrase témoin construite à
    l'exécution, la demande ne contient ni le nom d'un champ d'Amadeus, ni la phrase."""
    from empire_harnais import personnel

    temoin = phrase_temoin()
    demande = personnel.demande_plaidoyer(_fiche_avec_avis(temoin), reglages(dossier))
    assert _cles(demande) & set(CHAMPS_AMADEUS) == set()
    assert temoin not in json.dumps(demande, ensure_ascii=False)


def test_a5_8_sans_penchant_aucune_demande(dossier):
    """A5-8 : tant que le penchant du Monarque n'est pas écrit (absent, ou option vide), aucune
    demande n'est formée."""
    from empire_harnais import personnel

    fiche = _fiche_avec_avis(phrase_temoin())
    del fiche["penchant"]
    assert personnel.demande_plaidoyer(fiche, reglages(dossier)) is None
    fiche = _fiche_avec_avis(phrase_temoin())
    fiche["penchant"] = {"option": "", "raisons": []}
    assert personnel.demande_plaidoyer(fiche, reglages(dossier)) is None

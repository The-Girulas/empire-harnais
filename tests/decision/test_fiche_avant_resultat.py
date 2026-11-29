"""A5-2 : la fiche écrite avant le résultat.

Au passage de P3, le module relève l'empreinte SHA-256 de la fiche et son heure. Ensuite, il
refuse toute revue et toute décision de continuer sur une fiche dont l'empreinte a changé, ou
dont le résultat est daté avant l'heure de la fiche, ou à la même heure ; le refus nomme sa
cause. Source : [source privée] ; [source privée].
"""

from __future__ import annotations

import re
from datetime import timedelta

from .donnees import MAINTENANT, Horloge, fiche_d2, iso, lire_iso, reglages, signature


def _passer(fiche):
    from empire_harnais import decision

    verdict = decision.juger_p3(fiche, reglages(), horloge=Horloge())
    assert verdict["verdict"] == "ouverte"
    return verdict


def _un_mot_change(fiche):
    fiche["decision"] = fiche["decision"].replace("atelier", "chantier")
    return fiche


def test_a5_2_le_passage_de_p3_releve_l_empreinte_et_l_heure():
    """A5-2 : la P3 ouverte porte `empreinte` (SHA-256, 64 chiffres hexadécimaux) et `heure`,
    l'heure de l'horloge injectée en ISO 8601 UTC à suffixe Z."""
    verdict = _passer(fiche_d2())
    assert re.fullmatch(r"[0-9a-f]{64}", verdict["empreinte"])
    assert lire_iso(verdict["heure"]) == MAINTENANT


def test_a5_2_l_empreinte_suit_le_contenu_de_la_fiche():
    """A5-2 : deux fiches égales ont la même empreinte ; un mot changé la change."""
    a = _passer(fiche_d2())["empreinte"]
    b = _passer(fiche_d2())["empreinte"]
    c = _passer(_un_mot_change(fiche_d2()))["empreinte"]
    assert a == b
    assert c != a


def test_a5_2_fiche_intacte_et_resultat_posterieur_revue_acceptee():
    """A5-2 : fiche intacte, résultat daté après la P3 : la revue est acceptée."""
    from empire_harnais import decision

    fiche = fiche_d2()
    p3 = _passer(fiche)
    resultat = {"date": iso(MAINTENANT + timedelta(days=30)), "issue": "succes"}
    verdict = decision.juger_revue(fiche, p3, resultat)
    assert verdict["verdict"] == "acceptée"
    assert verdict["motifs"] == []


def test_a5_2_un_mot_change_refus_qui_nomme_l_empreinte():
    """A5-2 : un mot changé dans la fiche après la P3 : revue refusée, motif « empreinte »."""
    from empire_harnais import decision

    fiche = fiche_d2()
    p3 = _passer(fiche)
    resultat = {"date": iso(MAINTENANT + timedelta(days=30)), "issue": "succes"}
    verdict = decision.juger_revue(_un_mot_change(fiche), p3, resultat)
    assert verdict["verdict"] == "refusée"
    assert any("empreinte" in m for m in verdict["motifs"])


def test_a5_2_resultat_date_d_avant_la_fiche_refus_qui_nomme_la_date():
    """A5-2 : un résultat daté avant l'heure de la fiche : revue refusée, motif « date »."""
    from empire_harnais import decision

    fiche = fiche_d2()
    p3 = _passer(fiche)
    resultat = {"date": iso(MAINTENANT - timedelta(hours=1)), "issue": "succes"}
    verdict = decision.juger_revue(fiche, p3, resultat)
    assert verdict["verdict"] == "refusée"
    assert any("date" in m for m in verdict["motifs"])
    assert not any("empreinte" in m for m in verdict["motifs"])


def test_a5_2_resultat_a_la_meme_heure_refus_qui_nomme_la_date():
    """A5-2 : un résultat daté à la même heure que la fiche : revue refusée, motif « date »."""
    from empire_harnais import decision

    fiche = fiche_d2()
    p3 = _passer(fiche)
    resultat = {"date": p3["heure"], "issue": "succes"}
    verdict = decision.juger_revue(fiche, p3, resultat)
    assert verdict["verdict"] == "refusée"
    assert any("date" in m for m in verdict["motifs"])


def test_a5_2_continuer_sur_une_fiche_changee_refus_qui_nomme_l_empreinte():
    """A5-2 : une décision de continuer, conforme par ailleurs, sur une fiche changée après la
    P3 : refusée, motif « empreinte »."""
    from empire_harnais import decision

    fiche = fiche_d2()
    p3 = _passer(fiche)
    changee = _un_mot_change(fiche_d2())
    verdict = decision.juger_continuation(changee, p3, signature(changee))
    assert verdict["verdict"] == "refusée"
    assert any("empreinte" in m for m in verdict["motifs"])

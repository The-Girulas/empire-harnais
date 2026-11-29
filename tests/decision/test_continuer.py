"""A5-4 : la décision de continuer.

Le module juge une signature : le signataire, la date, le choix (« continuer », « arrêter » ou
« revoir ») et, pour chaque critère d'arrêt, son verdict (« tenu » ou « franchi »). Il la
refuse dans quatre cas et nomme chaque cause : le signataire est le proposant (sans casse ni
blancs de bord) ; la fiche ne nomme pas de proposant ; la liste des critères n'est pas celle
de la fiche telle qu'écrite ; « continuer » est signé alors qu'un critère est franchi.
Source : [source privée] ; [source privée].
"""

from __future__ import annotations

from .donnees import Horloge, fiche_d2, reglages, signature


def _juger(fiche, sig):
    from empire_harnais import decision

    p3 = decision.juger_p3(fiche, reglages(), horloge=Horloge())
    return decision.juger_continuation(fiche, p3, sig)


def test_a5_4_signature_conforme_d_un_autre_acceptee():
    """A5-4 : une signature conforme, d'un autre que le proposant, est acceptée."""
    fiche = fiche_d2()
    verdict = _juger(fiche, signature(fiche))
    assert verdict["verdict"] == "acceptée"
    assert verdict["motifs"] == []


def test_a5_4_signature_du_proposant_refusee():
    """A5-4, cas 1 : le proposant signe (casse et blancs de bord changés) : refus « proposant »."""
    fiche = fiche_d2()
    sig = signature(fiche, signataire="  " + fiche["proposant"].upper() + " ")
    verdict = _juger(fiche, sig)
    assert verdict["verdict"] == "refusée"
    assert any("proposant" in m for m in verdict["motifs"])


def test_a5_4_fiche_sans_proposant_refusee():
    """A5-4, cas 2 : la fiche ne nomme pas de proposant : refus qui nomme le proposant."""
    fiche = fiche_d2()
    del fiche["proposant"]
    verdict = _juger(fiche, signature(fiche))
    assert verdict["verdict"] == "refusée"
    assert any("proposant" in m for m in verdict["motifs"])


def _critere_manquant(fiche, sig):
    sig["criteres"] = sig["criteres"][:-1]


def _critere_change(fiche, sig):
    sig["criteres"][0]["critere"] = sig["criteres"][0]["critere"].replace(
        "arrête", "ralentit"
    )


def _critere_ajoute(fiche, sig):
    sig["criteres"].append(
        {"critere": "un critère que la fiche n'écrit pas", "verdict": "tenu"}
    )


def test_a5_4_liste_des_criteres_qui_n_est_pas_celle_de_la_fiche_refusee():
    """A5-4, cas 3 : un critère manque, change d'un mot ou s'ajoute : refus « critère »."""
    for muter in (_critere_manquant, _critere_change, _critere_ajoute):
        fiche = fiche_d2()
        sig = signature(fiche)
        muter(fiche, sig)
        verdict = _juger(fiche, sig)
        assert verdict["verdict"] == "refusée", muter.__name__
        assert any("critère" in m for m in verdict["motifs"]), muter.__name__


def test_a5_4_continuer_signe_avec_un_critere_franchi_refuse():
    """A5-4, cas 4 : « continuer » signé alors qu'un critère est franchi : refus « franchi »."""
    fiche = fiche_d2()
    sig = signature(fiche)
    sig["criteres"][1]["verdict"] = "franchi"
    verdict = _juger(fiche, sig)
    assert verdict["verdict"] == "refusée"
    assert any("franchi" in m for m in verdict["motifs"])


def test_a5_4_arreter_avec_un_critere_franchi_accepte():
    """A5-4 : « arrêter » signé avec un critère franchi n'est pas un cas de refus."""
    fiche = fiche_d2()
    sig = signature(fiche, choix="arrêter")
    sig["criteres"][1]["verdict"] = "franchi"
    verdict = _juger(fiche, sig)
    assert verdict["verdict"] == "acceptée"


def test_a5_4_chaque_cause_est_nommee():
    """A5-4 : le proposant signe « continuer » sur un critère franchi : les deux causes."""
    fiche = fiche_d2()
    sig = signature(fiche, signataire=fiche["proposant"])
    sig["criteres"][0]["verdict"] = "franchi"
    verdict = _juger(fiche, sig)
    assert verdict["verdict"] == "refusée"
    assert any("proposant" in m for m in verdict["motifs"])
    assert any("franchi" in m for m in verdict["motifs"])

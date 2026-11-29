"""A5-3 : un signal franchi ouvre une carte.

Un signal de la fiche porte `quoi`, `seuil`, `reponse` et `responsable`. Une observation dont
la valeur atteint ou passe le seuil forme une demande de carte, posée par une fonction
injectée, assignée au profil de `profils.orchestrateur` ; sous le seuil, aucune demande ; une
seconde passe, ou une observation suivante du même signal franchi, n'appelle pas la pose.
Source : [source privée] ; [source privée].
"""

from __future__ import annotations

from .donnees import ORCHESTRATEUR, fiche_d2, reglages


def _pose():
    appels = []

    def poser(demande):
        appels.append(demande)

    return poser, appels


def _suivre(fiche, observations, poser, deja=frozenset(), surcharges=None):
    from empire_harnais import decision

    return decision.suivre_signaux(
        fiche, observations, reglages(surcharges), poser=poser, deja=deja
    )


def _obs(valeur, signal="retard du fournisseur"):
    return {"signal": signal, "valeur": valeur}


def test_a5_3_sous_le_seuil_aucune_demande():
    """A5-3 : une valeur sous le seuil (16 pour 17) : zéro appel de la pose."""
    poser, appels = _pose()
    _suivre(fiche_d2(), [_obs(16)], poser)
    assert appels == []


def test_a5_3_au_seuil_une_demande_lisible():
    """A5-3 : une valeur au seuil : un appel ; la demande porte un titre, un corps qui nomme la
    fiche, le signal, le seuil, la valeur, la réponse prête, le responsable et les critères
    d'arrêt d'origine, le niveau tiré de `decision.signal_alerte`, la clé d'idempotence, et
    l'assignation au profil de `profils.orchestrateur`."""
    fiche = fiche_d2()
    poser, appels = _pose()
    _suivre(fiche, [_obs(17)], poser)
    assert len(appels) == 1
    demande = appels[0]
    assert isinstance(demande["titre"], str) and demande["titre"].strip()
    corps = demande["corps"]
    signal = fiche["signaux"][0]
    attendus = [
        fiche["id"],
        signal["quoi"],
        str(signal["seuil"]),
        signal["reponse"],
        signal["responsable"],
        *fiche["criteres_arret"],
    ]
    assert [a for a in attendus if a not in corps] == []
    assert demande["niveau"] == "N3"
    assert isinstance(demande["cle"], str) and demande["cle"].strip()
    assert demande["assignee"] == ORCHESTRATEUR


def test_a5_3_au_dessus_du_seuil_le_corps_porte_la_valeur_observee():
    """A5-3 : une valeur au-dessus du seuil (23 pour 17) : un appel, la valeur 23 au corps."""
    poser, appels = _pose()
    _suivre(fiche_d2(), [_obs(23)], poser)
    assert len(appels) == 1
    assert "23" in appels[0]["corps"]


def test_a5_3_deux_passes_donnent_un_appel_en_tout():
    """A5-3 : la première passe rend la clé posée ; une seconde passe qui la reçoit, même sur
    une valeur plus haute du même signal franchi, n'appelle pas la pose."""
    fiche = fiche_d2()
    poser, appels = _pose()
    premiere = _suivre(fiche, [_obs(17)], poser)
    assert set(premiere) == {appels[0]["cle"]}
    seconde = _suivre(fiche, [_obs(25)], poser, deja=premiere)
    assert len(appels) == 1
    assert set(seconde) == set(premiere)


def test_a5_3_deux_observations_du_meme_signal_dans_une_passe_un_appel():
    """A5-3 : deux observations franchies du même signal dans une passe : un seul appel."""
    poser, appels = _pose()
    _suivre(fiche_d2(), [_obs(18), _obs(30)], poser)
    assert len(appels) == 1


def test_a5_3_la_cle_tient_a_la_fiche_au_signal_et_au_seuil():
    """A5-3 : la clé d'idempotence est la même pour la même fiche, le même signal et le même
    seuil ; elle change avec la fiche, avec le signal, avec le seuil."""

    def cle(fiche, observation):
        poser, appels = _pose()
        _suivre(fiche, [observation], poser)
        assert len(appels) == 1
        return appels[0]["cle"]

    base = cle(fiche_d2(), _obs(17))
    assert cle(fiche_d2(), _obs(20)) == base

    autre_fiche = fiche_d2()
    autre_fiche["id"] = "fiche-essai-0043"
    assert cle(autre_fiche, _obs(17)) != base

    autre_seuil = fiche_d2()
    autre_seuil["signaux"][0]["seuil"] = 18
    assert cle(autre_seuil, _obs(18)) != base

    deux_signaux = fiche_d2()
    deux_signaux["signaux"].append(
        {
            "quoi": "hausse des coûts",
            "seuil": 17,
            "reponse": "revoir le budget",
            "responsable": "general-essai",
        }
    )
    assert cle(deux_signaux, _obs(17, "hausse des coûts")) != base


def test_a5_3_un_signal_franchi_par_signal():
    """A5-3 : deux signaux franchis d'une même fiche : deux demandes, deux clés."""
    fiche = fiche_d2()
    fiche["signaux"].append(
        {
            "quoi": "hausse des coûts",
            "seuil": 5,
            "reponse": "revoir le budget",
            "responsable": "general-essai",
        }
    )
    poser, appels = _pose()
    _suivre(fiche, [_obs(17), _obs(6, "hausse des coûts")], poser)
    assert len(appels) == 2
    assert appels[0]["cle"] != appels[1]["cle"]

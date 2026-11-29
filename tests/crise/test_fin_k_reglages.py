"""K-13 : chaque clé lue, essai à deux valeurs (R39). Pour chaque clé, deux valeurs donnent deux
résultats observables différents (spec du paquet K)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    RETEX_OK,
    SCENARIO_OK,
    T0,
    TEMPS,
    Horloge,
    crise,
    declarer,
    reflexion_complete,
    reglages_pour,
    temps_complets,
)


def refuse(fonction, *a, **k) -> bool:
    try:
        fonction(*a, **k)
    except crise("modes").ActeRefuse:
        return True
    return False


def test_k_13_modes(tmp_path):
    m = crise("modes")
    trois = reglages_pour(tmp_path, crise__modes=["calme", "alerte", "crise"])
    assert m.rang("crise", reglages_pour(tmp_path)) == 3
    assert m.rang("crise", trois) == 2
    assert refuse(m.rang, "calme", reglages_pour(tmp_path))
    assert m.rang("calme", trois) == 0


def test_k_13_allume(tmp_path):
    m = crise("modes")
    un = reglages_pour(tmp_path, crise__allume__vigilance=["veilleur"])
    deux = reglages_pour(
        tmp_path, crise__allume__vigilance=["veilleur", "main_courante"]
    )
    assert m.allume("vigilance", un) == ["veilleur"]
    assert m.allume("vigilance", deux) == ["veilleur", "main_courante"]


def test_k_13_declencheurs(tmp_path):
    neuf = {
        "vigilance": ["a"],
        "alerte": ["fumee"],
        "crise": ["b"],
        "crise_majeure": ["c"],
    }
    assert refuse(
        declarer,
        reglages_pour(tmp_path / "1"),
        Horloge(),
        "alerte",
        declencheurs=["fumee"],
    )
    r = reglages_pour(tmp_path / "2", crise__declencheurs=neuf)
    assert declarer(r, Horloge(), "alerte", declencheurs=["fumee"])["mode"] == "alerte"
    assert refuse(declarer, r, Horloge(), "crise", declencheurs=["visible_exterieur"])


def test_k_13_scenarios(tmp_path):
    avec = reglages_pour(tmp_path / "1", crise__scenarios={"s": {"horloges": ["rgpd"]}})
    sans = reglages_pour(tmp_path / "2", crise__scenarios={"s": {"horloges": []}})
    assert len(declarer(avec, Horloge(), "alerte", scenario="s")["echeances"]) == 1
    assert declarer(sans, Horloge(), "alerte", scenario="s")["echeances"] == []


def test_k_13_seuil_du_calculateur(tmp_path):
    deux = reglages_pour(tmp_path / "1", crise__seuils_outils__calculateur_echeances=2)
    trois = reglages_pour(tmp_path / "2", crise__seuils_outils__calculateur_echeances=3)
    assert declarer(deux, Horloge(), "alerte", departs={"rgpd": T0})["echeances"]
    assert refuse(declarer, trois, Horloge(), "alerte", departs={"rgpd": T0})


def test_k_13_seuil_du_cycle(tmp_path):
    p = crise("periodes")
    for nom, seuil, accepte in (("1", 3, False), ("2", 2, True)):
        r = reglages_pour(tmp_path / nom, crise__seuils_outils__cycle_huit_temps=seuil)
        h = Horloge()
        declarer(r, h, "alerte")
        assert (
            refuse(p.ouvrir, tempo="debut", duree="2h", reglages=r, horloge=h)
            is not accepte
        )


def test_k_13_seuil_de_la_reflexion(tmp_path):
    p = crise("periodes")
    for nom, seuil, exigee in (("1", 3, True), ("2", 4, False)):
        r = reglages_pour(tmp_path / nom, crise__seuils_outils__cellule_reflexion=seuil)
        h = Horloge()
        declarer(r, h, "crise", declencheurs=["enjeux_depassent"])
        p.ouvrir(tempo="debut", duree="2h", reglages=r, horloge=h)
        rendu = refuse(p.clore, 1, temps=temps_complets(), decisions=[], reflexion=None,
                       reglages=r, horloge=h)  # fmt: skip
        assert rendu is exigee


def test_k_13_seuil_des_documents_et_documents(tmp_path):
    reg = crise("registre")
    a = reglages_pour(tmp_path / "1", crise__seuils_outils__documents=2)
    b = reglages_pour(tmp_path / "2", crise__seuils_outils__documents=3)
    c = reglages_pour(tmp_path / "3", crise__documents=["main_courante"])
    for r in (a, b, c):
        declarer(r, Horloge(), "alerte")
    assert reg.etat(a)["documents"] == [
        "main_courante",
        "tableau_situation",
        "journal_decisions",
        "suivi_actions",
    ]
    assert reg.etat(b)["documents"] == []
    assert reg.etat(c)["documents"] == ["main_courante"]


def test_k_13_mode2_analyse(tmp_path):
    m = crise("modes")
    une = reglages_pour(tmp_path, crise__mode2_analyse="1h")
    deux = reglages_pour(tmp_path, crise__mode2_analyse="2h")
    apres = T0 + timedelta(minutes=90)
    assert m.signaux_du_temps(T0, apres, une) == {"analyse_sans_resolution"}
    assert m.signaux_du_temps(T0, apres, deux) == set()


def test_k_13_horloges(tmp_path):
    h = crise("horloges")
    a = reglages_pour(tmp_path, crise__horloges={"rgpd": ["72h"]})
    b = reglages_pour(tmp_path, crise__horloges={"rgpd": ["48h"]})
    assert h.echeances("rgpd", T0, a) == [("72h", T0 + timedelta(hours=72))]
    assert h.echeances("rgpd", T0, b) == [("48h", T0 + timedelta(hours=48))]


def test_k_13_periode(tmp_path):
    p = crise("periodes")
    for nom, maxi, accepte in (("1", "4h", False), ("2", "6h", True)):
        r = reglages_pour(
            tmp_path / nom, crise__periode__debut={"min": "1h", "max": maxi}
        )
        h = Horloge()
        declarer(r, h, "crise", declencheurs=["enjeux_depassent"])
        assert (
            refuse(p.ouvrir, tempo="debut", duree="5h", reglages=r, horloge=h)
            is not accepte
        )


def _clore_avec(tmp_path, nom, temps, **surcharges):
    p = crise("periodes")
    r = reglages_pour(tmp_path / nom, **surcharges)
    h = Horloge()
    declarer(r, h, "crise", declencheurs=["enjeux_depassent"])
    p.ouvrir(tempo="debut", duree="2h", reglages=r, horloge=h)
    return refuse(p.clore, 1, temps=temps, decisions=[], reflexion=reflexion_complete(),
                  reglages=r, horloge=h)  # fmt: skip


def test_k_13_cycle_temps(tmp_path):
    assert _clore_avec(tmp_path, "1", temps_complets(), crise__cycle_temps=8) is False
    assert _clore_avec(tmp_path, "2", temps_complets(), crise__cycle_temps=7) is True


def test_k_13_cycle(tmp_path):
    neuf = [f"t{i}" for i in range(1, 9)]
    temps_neufs = {t: "tenu" for t in neuf}
    assert _clore_avec(tmp_path, "1", temps_neufs, crise__cycle=neuf) is False
    assert _clore_avec(tmp_path, "2", temps_complets(), crise__cycle=neuf) is True
    assert _clore_avec(tmp_path, "3", temps_neufs) is True
    assert list(TEMPS) != neuf


def test_k_13_reflexion(tmp_path):
    p = crise("periodes")
    trois = reflexion_complete() | {"questions": ["a", "b", "c"], "alternatives": []}
    for nom, reglage, accepte in (
        ("1", {"questions": 4, "explications_alternatives_min": 1}, False),
        ("2", {"questions": 3, "explications_alternatives_min": 0}, True),
    ):
        r = reglages_pour(tmp_path / nom, crise__reflexion=reglage)
        h = Horloge()
        declarer(r, h, "crise", declencheurs=["enjeux_depassent"])
        p.ouvrir(tempo="debut", duree="2h", reglages=r, horloge=h)
        rendu = refuse(p.clore, 1, temps=temps_complets(), decisions=[], reflexion=trois,
                       reglages=r, horloge=h)  # fmt: skip
        assert rendu is not accepte


def test_k_13_options_min_et_jesip(tmp_path):
    from .montage_k import decision_complete

    v = crise("periodes").verifier_decision
    trois = ["a", "b", "c"]
    d = decision_complete(enjeu="fort", controles=trois)
    assert v(d, reglages_pour(tmp_path, crise__jesip={"temps": 5, "controles": 5}))
    assert (
        v(d, reglages_pour(tmp_path, crise__jesip={"temps": 5, "controles": 3})) == []
    )
    d2 = decision_complete(enjeu="fort", controles=["1", "2", "3", "4", "5"])
    assert v(d2, reglages_pour(tmp_path, crise__options_min=2)) == []
    assert v(d2, reglages_pour(tmp_path, crise__options_min=3))


def test_k_13_adjoint_au_dela(tmp_path):
    cinq = reglages_pour(tmp_path / "1", crise__adjoint_au_dela=5)
    sept = reglages_pour(tmp_path / "2", crise__adjoint_au_dela=7)
    assert refuse(declarer, cinq, Horloge(), "alerte", generaux_actifs=6)
    assert declarer(sept, Horloge(), "alerte", generaux_actifs=6)["mode"] == "alerte"


def test_k_13_releve_chef_et_fatigue(tmp_path):
    reg = crise("registre")
    a = reglages_pour(
        tmp_path / "1",
        crise__releve_chef="4h",
        crise__fatigue={"min": "17h", "max": "19h"},
    )
    b = reglages_pour(
        tmp_path / "2",
        crise__releve_chef="2h",
        crise__fatigue={"min": "10h", "max": "12h"},
    )
    for r in (a, b):
        declarer(r, Horloge(), "alerte")
    trois = T0 + timedelta(hours=3)
    onze = T0 + timedelta(hours=11)
    assert reg.veille_du_chef(a, trois)["releve_due"] is False
    assert reg.veille_du_chef(b, trois)["releve_due"] is True
    assert reg.veille_du_chef(a, onze)["fatigue"] is False
    assert reg.veille_du_chef(b, onze)["fatigue"] is True


def test_k_13_saut_max(tmp_path):
    reg = crise("registre")
    tous = dict.fromkeys(CRITERES_SORTIE, True)
    for nom, saut, accepte in (("1", 2, True), ("2", 1, False)):
        r = reglages_pour(tmp_path / nom, crise__redescente={"saut_max": saut})
        h = Horloge()
        declarer(r, h, "alerte")
        rendu = refuse(reg.redescendre, "veille", auteur="orchestrateur", raison="fin",
                       reglages=r, horloge=h.avancer(hours=1), criteres_sortie=tous)  # fmt: skip
        assert rendu is not accepte


def test_k_13_criteres_de_sortie(tmp_path):
    reg = crise("registre")
    tous = dict.fromkeys(CRITERES_SORTIE, True)
    plus = reglages_pour(
        tmp_path / "1",
        crise__sortie={"criteres": [*CRITERES_SORTIE, "presse_informee"]},
    )
    un = reglages_pour(tmp_path / "2", crise__sortie={"criteres": ["fin_ecrite"]})
    for r in (plus, un):
        declarer(r, Horloge(), "alerte")
    assert refuse(reg.redescendre, "veille", auteur="o", raison="fin", reglages=plus,
                  horloge=Horloge().avancer(hours=1), criteres_sortie=tous)  # fmt: skip
    assert not refuse(reg.redescendre, "veille", auteur="o", raison="fin", reglages=un,
                      horloge=Horloge().avancer(hours=1),
                      criteres_sortie={"fin_ecrite": True})  # fmt: skip


@pytest.mark.parametrize(
    ("cle", "valeur_ok", "valeur_ko"),
    [
        ("crise__exercice__objectifs", {"min": 3, "max": 4}, {"min": 2, "max": 2}),
        ("crise__exercice__duree_min", "3h", "4h"),
        ("crise__exercice__observateurs_passifs_max", 2, 1),
    ],
)
def test_k_13_exercice(tmp_path, cle, valeur_ok, valeur_ko):
    e = crise("ecrits")
    assert (
        e.verifier_scenario(SCENARIO_OK, reglages_pour(tmp_path, **{cle: valeur_ok}))
        == []
    )
    assert e.verifier_scenario(SCENARIO_OK, reglages_pour(tmp_path, **{cle: valeur_ko}))


@pytest.mark.parametrize(
    "ko",
    [
        {"chaud": {"min": "72h", "max": "96h"}, "froid": "30j"},
        {"chaud": {"min": "24h", "max": "72h"}, "froid": "20j"},
    ],
)
def test_k_13_retex(tmp_path, ko):
    e = crise("ecrits")
    ok = {"chaud": {"min": "24h", "max": "72h"}, "froid": "30j"}
    assert e.verifier_retex(RETEX_OK, reglages_pour(tmp_path, crise__retex=ok)) == []
    assert e.verifier_retex(RETEX_OK, reglages_pour(tmp_path, crise__retex=ko))


def test_k_13_dossier(tmp_path):
    reg = crise("registre")
    a = reglages_pour(tmp_path)
    b = reglages_pour(tmp_path, crise__dossier=str(tmp_path / "Autre"))
    assert reg.dossier(a) != reg.dossier(b)
    assert reg.dossier(b) == tmp_path / "Autre"

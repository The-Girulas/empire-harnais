"""A5-11 : les 18 clés `decision.*`, deux valeurs, deux comportements (R39).

Chaque clé a son test `test_r39_decision__<clé>` : il joue le cas de la table d'A5-11 avec les
deux valeurs et vérifie les deux comportements, chacun attendu. Chaque clé, et
`profils.orchestrateur`, se lit par son nom pointé entier, en littéral, dans le code de
`src/empire_harnais/decision/`, hors docstring ([source privée], règle 5 ;
[source privée]). Source : [source privée] ; [source privée].
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from .donnees import (
    MAINTENANT,
    SRC_DECISION,
    Horloge,
    cles_non_lues,
    fiche_d1,
    fiche_d2,
    fiche_d3,
    iso,
    reglages,
)

CLES_LUES = (
    "decision.audit_questions",
    "decision.delphi_tours",
    "decision.diversite_finalistes_min",
    "decision.finalistes",
    "decision.grille",
    "decision.objectifs",
    "decision.options_en_parallele",
    "decision.p3_controles",
    "decision.paliers",
    "decision.raisons_contraires",
    "decision.refroidissement_d3",
    "decision.revue_echantillon",
    "decision.saturation_passes",
    "decision.scenarios",
    "decision.scoring",
    "decision.second_ordre",
    "decision.signal_alerte",
    "decision.temps",
    "profils.orchestrateur",
)


def _p3(fiche, surcharges):
    from empire_harnais import decision

    verdict = decision.juger_p3(fiche, reglages(surcharges), horloge=Horloge())
    return verdict["verdict"], verdict["manquants"]


def test_a5_11_chaque_cle_est_lue_par_son_nom_pointe_entier():
    """A5-11 : les 18 clés et `profils.orchestrateur` sont écrites en littéral, nom pointé
    entier, dans le code d'exécution de `src/empire_harnais/decision/`."""
    assert cles_non_lues(SRC_DECISION, CLES_LUES) == []


def test_r39_decision__audit_questions():
    """A5-11, `decision.audit_questions` : audit à 11 réponses ; 12 : « audit » manquant ;
    11 : contrôle passé."""
    fiche = fiche_d2()
    fiche["audit"] = fiche["audit"][:11]
    assert _p3(fiche, {"decision.audit_questions": 12}) == ("fermée", ["audit"])
    assert _p3(fiche, {"decision.audit_questions": 11}) == ("ouverte", [])


def test_r39_decision__delphi_tours():
    """A5-11, `decision.delphi_tours` : estimation par trois agents en 2 tours ;
    {min: 3, max: 3} : « table » manquant ; {min: 2, max: 3} : passé."""
    fiche = fiche_d2()
    fiche["estimation"] = {"agents": 3, "tours_delphi": 2}
    assert _p3(fiche, {"decision.delphi_tours": {"min": 3, "max": 3}}) == (
        "fermée",
        ["table"],
    )
    assert _p3(fiche, {"decision.delphi_tours": {"min": 2, "max": 3}}) == (
        "ouverte",
        [],
    )


def test_r39_decision__diversite_finalistes_min():
    """A5-11, `decision.diversite_finalistes_min` : tous les finalistes viennent du générateur
    de l'option en tête ; 1 : « couverture » manquant ; 0 : passé."""
    fiche = fiche_d2()
    for finaliste in fiche["finalistes"]:
        finaliste["generateur"] = "soldat-1"
    assert _p3(fiche, {"decision.diversite_finalistes_min": 1}) == (
        "fermée",
        ["couverture"],
    )
    assert _p3(fiche, {"decision.diversite_finalistes_min": 0}) == ("ouverte", [])


def test_r39_decision__finalistes():
    """A5-11, `decision.finalistes` : 2 finalistes, statu quo compris ; {min: 3, max: 7} :
    « couverture » manquant ; {min: 2, max: 7} : passé."""
    fiche = fiche_d2()
    fiche["finalistes"] = [f for f in fiche["finalistes"] if f["nom"] != "B"]
    assert len(fiche["finalistes"]) == 2
    assert _p3(fiche, {"decision.finalistes": {"min": 3, "max": 7}}) == (
        "fermée",
        ["couverture"],
    )
    assert _p3(fiche, {"decision.finalistes": {"min": 2, "max": 7}}) == ("ouverte", [])


def test_r39_decision__grille():
    """A5-11, `decision.grille` : enjeu moyen, réversibilité `couteuse` ; défaut : palier D2 ;
    `moyen.couteuse: D3` : palier D3."""
    from empire_harnais import decision

    assert decision.classer("moyen", "couteuse", reglages()) == "D2"
    autre = reglages({"decision.grille.moyen.couteuse": "D3"})
    assert decision.classer("moyen", "couteuse", autre) == "D3"


def test_r39_decision__objectifs():
    """A5-11, `decision.objectifs` : fiche D2, 8 objectifs listés en 4 passes ; `passes: 5` :
    refus « 4 passes, 5 exigées » ; `passes: 4` : objectifs acceptés."""
    from empire_harnais import decision

    fiche = fiche_d2()
    fiche["objectifs_passes"] = 4
    assert len(fiche["objectifs"]) == 8
    refus = decision.juger_objectifs(fiche, reglages({"decision.objectifs.passes": 5}))
    assert refus["verdict"] == "refusés"
    assert any("4 passes, 5 exigées" in m for m in refus["motifs"])
    admis = decision.juger_objectifs(fiche, reglages({"decision.objectifs.passes": 4}))
    assert admis["verdict"] == "acceptés"
    assert admis["motifs"] == []


def test_r39_decision__options_en_parallele():
    """A5-11, `decision.options_en_parallele` : table de 2 options ; {min: 3, max: 4} :
    « table » manquant ; {min: 2, max: 4} : passé."""
    fiche = fiche_d2()
    fiche["table"]["options"] = ["A", "statu quo"]
    assert _p3(fiche, {"decision.options_en_parallele": {"min": 3, "max": 4}}) == (
        "fermée",
        ["table"],
    )
    assert _p3(fiche, {"decision.options_en_parallele": {"min": 2, "max": 4}}) == (
        "ouverte",
        [],
    )


def test_r39_decision__p3_controles():
    """A5-11, `decision.p3_controles` : dossier D2 où seul l'audit manque ; 9 : porte fermée ;
    8 : porte ouverte, l'audit toujours nommé."""
    fiche = fiche_d2()
    fiche["audit"][0]["reponse"] = ""
    assert _p3(fiche, {"decision.p3_controles": 9}) == ("fermée", ["audit"])
    assert _p3(fiche, {"decision.p3_controles": 8}) == ("ouverte", ["audit"])


def test_r39_decision__paliers():
    """A5-11, `decision.paliers` : fiche au palier D3 ; [D0, D1, D2, D3] : palier admis ;
    [D0, D1, D2] : refus « palier inconnu »."""
    from empire_harnais import decision

    fiche = fiche_d3()
    admis = decision.juger_palier(
        fiche, reglages({"decision.paliers": ["D0", "D1", "D2", "D3"]})
    )
    assert admis["verdict"] == "admis"
    assert admis["motifs"] == []
    refus = decision.juger_palier(
        fiche, reglages({"decision.paliers": ["D0", "D1", "D2"]})
    )
    assert refus["verdict"] == "refusé"
    assert any("palier inconnu" in m for m in refus["motifs"])


def test_r39_decision__raisons_contraires():
    """A5-11, `decision.raisons_contraires` : 4 raisons d'avoir tort ; {min: 2, max: 3} :
    « considérer l'inverse » manquant ; {min: 2, max: 4} : passé."""
    fiche = fiche_d2()
    fiche["raisons_contraires"] = ["une", "deux", "trois", "quatre"]
    assert _p3(fiche, {"decision.raisons_contraires": {"min": 2, "max": 3}}) == (
        "fermée",
        ["considérer l'inverse"],
    )
    assert _p3(fiche, {"decision.raisons_contraires": {"min": 2, "max": 4}}) == (
        "ouverte",
        [],
    )


def test_r39_decision__refroidissement_d3():
    """A5-11, `decision.refroidissement_d3` : dossier D3, décision 48 h après la P3 ; `72h` :
    contrôle 9 manquant ; `24h` : passé."""
    fiche = fiche_d3()
    assert _p3(fiche, {"decision.refroidissement_d3": "72h"}) == (
        "fermée",
        ["refroidissement D3"],
    )
    assert _p3(fiche, {"decision.refroidissement_d3": "24h"}) == ("ouverte", [])


def test_r39_decision__revue_echantillon():
    """A5-11, `decision.revue_echantillon` : cinq décisions D2 closes, même graine ;
    `D2: 1.0` : cinq revues ; `D2: 0.0` : aucune revue."""
    from empire_harnais import decision

    fiches = []
    for i in range(5):
        fiche = fiche_d2()
        fiche["id"] = f"fiche-essai-{i:04d}"
        fiches.append(fiche)
    toutes = decision.tirer_revues(
        fiches, reglages({"decision.revue_echantillon.D2": 1.0}), graine=7
    )
    aucune = decision.tirer_revues(
        fiches, reglages({"decision.revue_echantillon.D2": 0.0}), graine=7
    )
    assert sorted(toutes) == sorted(f["id"] for f in fiches)
    assert list(aucune) == []


def test_r39_decision__saturation_passes():
    """A5-11, `decision.saturation_passes` : les deux dernières passes, d'origines différentes,
    n'apportent rien ; 2 : saturation atteinte ; 3 : non atteinte."""
    from empire_harnais import decision

    fiche = fiche_d2()
    deux = decision.arret_generation(
        fiche, reglages({"decision.saturation_passes": 2}), horloge=Horloge()
    )
    trois = decision.arret_generation(
        fiche, reglages({"decision.saturation_passes": 3}), horloge=Horloge()
    )
    assert "saturation" in deux
    assert list(trois) == []


def test_r39_decision__scenarios():
    """A5-11, `decision.scenarios` : fiche sans probabilités crédibles, 2 scénarios ;
    {min: 3, max: 4} : « table » manquant ; {min: 2, max: 4} : passé."""
    fiche = fiche_d2()
    fiche["probabilites_credibles"] = False
    fiche["scenarios"] = ["scénario bas", "scénario haut"]
    assert _p3(fiche, {"decision.scenarios": {"min": 3, "max": 4}}) == (
        "fermée",
        ["table"],
    )
    assert _p3(fiche, {"decision.scenarios": {"min": 2, "max": 4}}) == ("ouverte", [])


def test_r39_decision__scoring():
    """A5-11, `decision.scoring` : prévisions 0,6 (arrivée) et 0,3 (non arrivée) ; `brier` :
    score 0,125 ; `log` : refus qui nomme `decision.scoring`."""
    from empire_harnais import decision

    previsions = [
        {"probabilite": 0.6, "arrivee": True},
        {"probabilite": 0.3, "arrivee": False},
    ]
    brier = decision.noter_previsions(
        previsions, reglages({"decision.scoring": "brier"})
    )
    assert brier["verdict"] == "notées"
    assert brier["score"] == pytest.approx(0.125)
    log = decision.noter_previsions(previsions, reglages({"decision.scoring": "log"}))
    assert log["verdict"] == "refusées"
    assert log["score"] is None
    assert any("decision.scoring" in m for m in log["motifs"])


def test_r39_decision__second_ordre():
    """A5-11, `decision.second_ordre` : un finaliste aux conséquences à un seul coup ; 2 :
    « table » manquant ; 1 : passé."""
    fiche = fiche_d2()
    fiche["finalistes"][1]["consequences"] = ["coup 1"]
    assert _p3(fiche, {"decision.second_ordre": 2}) == ("fermée", ["table"])
    assert _p3(fiche, {"decision.second_ordre": 1}) == ("ouverte", [])


def test_r39_decision__signal_alerte():
    """A5-11, `decision.signal_alerte` : signal franchi d'une fiche D3 ; [N2, N3] : niveau N2 ;
    [N1, N3] : niveau N1 ; et une fiche D2 donne N3 avec [N2, N3] (le premier élément vaut
    pour D3, le dernier pour D2 et en dessous)."""
    from empire_harnais import decision

    def niveau(fiche, valeur):
        appels = []
        decision.suivre_signaux(
            fiche,
            [{"signal": "retard du fournisseur", "valeur": 17}],
            reglages({"decision.signal_alerte": valeur}),
            poser=appels.append,
            deja=frozenset(),
        )
        assert len(appels) == 1
        return appels[0]["niveau"]

    assert niveau(fiche_d3(), ["N2", "N3"]) == "N2"
    assert niveau(fiche_d3(), ["N1", "N3"]) == "N1"
    assert niveau(fiche_d2(), ["N2", "N3"]) == "N3"


def test_r39_decision__temps():
    """A5-11, `decision.temps` : génération D1 commencée il y a 2 h ; `D1.max: 1h` : arrêt
    « temps imparti » ; `D1.max: 3h` : pas d'arrêt."""
    from empire_harnais import decision

    fiche = fiche_d1()
    assert fiche["generation_debut"] == iso(MAINTENANT - timedelta(hours=2))
    court = decision.arret_generation(
        fiche, reglages({"decision.temps.D1.max": "1h"}), horloge=Horloge()
    )
    long = decision.arret_generation(
        fiche, reglages({"decision.temps.D1.max": "3h"}), horloge=Horloge()
    )
    assert "temps imparti" in court
    assert list(long) == []

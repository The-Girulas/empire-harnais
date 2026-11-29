"""V2-6 : les cartes datées, créées par une routine au moment voulu (N03).

Critères V26-15 et V26-16 de [source privée].
Fait F6 : Hermes a un statut `scheduled` sans heure de départ. Les heures locales des essais sont
en UTC (TZ posé pour l'essai) ; le 20/11/2026 est un vendredi, le 23/11/2026 un lundi.
"""

from __future__ import annotations

import calendar
import time

import pytest

from empire_harnais.config import ReglagesInvalides
from empire_harnais.routines import etat as E

from .test_v2_6_montage import (
    PREFIXE,
    Doublure,
    actes_de,
    alertes_de,
    apres,
    avec,
    charger,
    interdit,
    lus_de,
)


@pytest.fixture
def cd():
    return charger("empire_harnais.routines.cartes_datees")


@pytest.fixture(autouse=True)
def en_utc(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def instant(jour: int, heure: int, minute: int = 0) -> float:
    return float(calendar.timegm((2026, 11, jour, heure, minute, 0)))


def entree(**dessus):
    base = {
        "nom": "revue",
        "board": "default",
        "titre": "Revue du matin",
        "corps": "But : relire les cartes ouvertes.",
        "assigne": "veilleur",
        "heure": "09:00",
    }
    base.update(dessus)
    return {k: v for k, v in base.items() if v is not ...}


def reglages_avec(scene, *entrees):
    return avec(scene, {"suivi": {"cartes_datees": list(entrees)}})


# ---------------------------------------------------------------- V26-15, les entrées


def test_v26_15_sans_entree_rien(cd, scene):
    assert cd.entrees(scene.reglages) == []
    p = cd.creer(
        scene.reglages, {"depuis": instant(19, 0)}, instant(20, 9, 5), interdit
    )
    assert actes_de(p) == []


def test_v26_15_une_entree_valide_est_rendue(cd, scene):
    reg = reglages_avec(
        scene, entree(), entree(nom="rdv", heure=..., date="2026-11-20T15:30:00+01:00")
    )
    noms = [e["nom"] for e in cd.entrees(reg)]
    assert noms == ["revue", "rdv"]


@pytest.mark.parametrize(
    "fautive",
    [
        entree(nom="a b"),
        entree(board="inconnu"),
        entree(titre="  "),
        entree(corps=""),
        entree(assigne=""),
        entree(heure="25:00"),
        entree(heure="9h"),
        entree(heure=..., date=None),
        entree(date="2026-11-20T15:30:00+01:00"),
        entree(heure=..., date="2026-11-20T15:30:00"),
        entree(jours=["funday"]),
        entree(heure=..., date="2026-11-20T15:30:00+01:00", jours=["lundi"]),
    ],
)
def test_v26_15_une_entree_hors_forme_est_refusee(cd, scene, fautive):
    reg = reglages_avec(scene, fautive)
    with pytest.raises(ReglagesInvalides) as refus:
        cd.entrees(reg)
    assert "suivi.cartes_datees" in str(refus.value)


def test_v26_15_deux_entrees_du_meme_nom_sont_refusees(cd, scene):
    reg = reglages_avec(scene, entree(), entree(heure="18:00"))
    with pytest.raises(ReglagesInvalides):
        cd.entrees(reg)


def test_v26_15_pas_une_liste_est_refuse(cd, scene):
    reg = avec(scene, {"suivi": {"cartes_datees": {"nom": "revue"}}})
    with pytest.raises(ReglagesInvalides):
        cd.entrees(reg)


# ---------------------------------------------------------------- V26-15, la création


def test_v26_15_le_premier_passage_ne_cree_rien(cd, scene):
    reg = reglages_avec(scene, entree())
    p = cd.creer(reg, {}, instant(20, 9, 5), interdit)
    assert actes_de(p) == [] and alertes_de(p) == []
    assert p.memoire["depuis"] == instant(20, 9, 5)


def test_v26_15_le_creneau_echu_cree_la_carte(cd, scene):
    reg = reglages_avec(scene, entree())
    d = Doublure()
    p = cd.creer(reg, {"depuis": instant(20, 8, 0)}, instant(20, 9, 5), d)
    (acte,) = actes_de(p)
    cle = "carte-datee:revue:2026-11-20T09:00+00:00"
    assert acte.sorte == "carte_datee" and acte.fait is True and acte.cle == cle
    (argv,) = d.appels
    assert argv[:8] == [*PREFIXE, "default", "create", "Revue du matin"]
    assert apres(argv, "--body") == "But : relire les cartes ouvertes."
    assert apres(argv, "--assignee") == "veilleur"
    assert apres(argv, "--idempotency-key") == cle
    assert argv[-1] == "--json"
    assert not any("schedul" in x for x in argv)
    (alerte,) = alertes_de(p)
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N5" and alerte["sorte"] == "carte_datee"
    assert alerte["source"] == "empire_cartes_datees" and "t_neuve1" in alerte["texte"]


def test_v26_15_avant_l_heure_rien_et_une_fois_seulement(cd, scene):
    reg = reglages_avec(scene, entree())
    tot = cd.creer(reg, {"depuis": instant(20, 8, 0)}, instant(20, 8, 55), interdit)
    assert actes_de(tot) == []
    p = cd.creer(reg, tot.memoire, instant(20, 9, 5), Doublure())
    assert len(actes_de(p)) == 1
    encore = cd.creer(reg, p.memoire, instant(20, 9, 20), interdit)
    assert actes_de(encore) == []
    lendemain = Doublure()
    p2 = cd.creer(reg, encore.memoire, instant(21, 9, 5), lendemain)
    assert [a.cle for a in actes_de(p2)] == ["carte-datee:revue:2026-11-21T09:00+00:00"]


def test_v26_15_le_creneau_de_la_veille_se_rattrape(cd, scene):
    reg = reglages_avec(scene, entree())
    d = Doublure()
    p = cd.creer(reg, {"depuis": instant(19, 8, 0)}, instant(20, 8, 30), d)
    assert [a.cle for a in actes_de(p)] == ["carte-datee:revue:2026-11-19T09:00+00:00"]


def test_v26_15_les_jours(cd, scene):
    reg = reglages_avec(scene, entree(jours=["lundi"]))
    vendredi = cd.creer(reg, {"depuis": instant(20, 8, 0)}, instant(20, 9, 5), interdit)
    assert actes_de(vendredi) == []
    lundi = cd.creer(reg, {"depuis": instant(23, 8, 0)}, instant(23, 9, 5), Doublure())
    assert [a.cle for a in actes_de(lundi)] == [
        "carte-datee:revue:2026-11-23T09:00+00:00"
    ]


def test_v26_15_une_date_une_seule_fois(cd, scene):
    reg = reglages_avec(
        scene,
        entree(nom="rdv", heure=..., date="2026-11-20T15:30:00+01:00", assigne=None),
    )
    tot = cd.creer(reg, {"depuis": instant(20, 8, 0)}, instant(20, 14, 0), interdit)
    assert actes_de(tot) == []
    d = Doublure()
    p = cd.creer(reg, tot.memoire, instant(20, 14, 35), d)
    assert [a.cle for a in actes_de(p)] == ["carte-datee:rdv:2026-11-20T15:30+01:00"]
    assert "--triage" in d.appels[0] and "--assignee" not in d.appels[0]
    plus_tard = cd.creer(reg, p.memoire, instant(22, 14, 35), interdit)
    assert actes_de(plus_tard) == []


def test_v26_15_a_blanc_et_echec(cd, scene):
    reg = reglages_avec(scene, entree())
    blanc = avec(
        scene, {"suivi": {"cartes_datees": [entree()]}, "enlisement": {"agir": False}}
    )
    p = cd.creer(blanc, {"depuis": instant(20, 8, 0)}, instant(20, 9, 5), interdit)
    assert [a.fait for a in actes_de(p)] == [False]
    assert alertes_de(p)[0]["texte"].startswith("À blanc")
    rate = cd.creer(
        reg,
        {"depuis": instant(20, 8, 0)},
        instant(20, 9, 5),
        Doublure(echecs={"create": 1}),
    )
    assert [a["sorte"] for a in alertes_de(rate)] == ["acte_echoue"]
    refait = Doublure()
    p2 = cd.creer(reg, rate.memoire, instant(20, 9, 20), refait)
    assert [a.fait for a in actes_de(p2)] == [True] and refait.verbes() == ["create"]


# ---------------------------------------------------------------- V26-16, aucune carte garée


def test_v26_16_une_carte_garee_alerte(cd, scene):
    t = scene.tableau()
    t.carte("t_garee", statut="scheduled")
    t.carte("t_libre", statut="running")
    rendus = cd.garees(scene.reglages, lus_de(scene.reglages))
    assert [c for c, _ in rendus] == ["default:t_garee:garee"]
    (_, alerte) = rendus[0]
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N3" and alerte["sorte"] == "garee"
    assert alerte["source"] == "amadeus_suivi" and alerte["carte"] == "t_garee"
    assert "heure fixe" in alerte["texte"] and "suivi.cartes_datees" in alerte["texte"]

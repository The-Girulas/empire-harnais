"""K-6 et K-7 : la période en huit temps, la note de la cellule de réflexion, le journal des
décisions (spec du paquet K)."""

from __future__ import annotations

import pytest

from .montage_k import (
    TEMPS,
    Horloge,
    crise,
    decision_complete,
    declarer,
    dossier_crise,
    lignes_flux,
    poser,
    reflexion_complete,
    reglages_pour,
    releve,
    temps_complets,
)


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def reglages(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    return r


def ouvrir(reglages, horloge, tempo="debut", duree="2h", **champs):
    return crise("periodes").ouvrir(
        tempo=tempo, duree=duree, reglages=reglages, horloge=horloge, **champs
    )


def clore(reglages, horloge, numero=1, **champs):
    valeurs = {
        "temps": temps_complets(),
        "decisions": [],
        "reflexion": reflexion_complete(),
    } | champs
    return crise("periodes").clore(
        numero, reglages=reglages, horloge=horloge, **valeurs
    )


# ------------------------------------------------------------------ K-6, l'ouverture


def test_k_6_temps_par_defaut():
    assert tuple(crise("periodes").TEMPS_PAR_DEFAUT) == TEMPS


def test_k_6_ouverture(reglages, horloge):
    horloge.avancer(minutes=30)
    p = ouvrir(reglages, horloge)
    assert p["numero"] == 1
    assert p["acte"] == "ouverture"
    assert p["ts"] == "2027-03-01T09:30:00Z"
    assert p["tempo"] == "debut"
    assert p["duree"] == "2h"
    assert p["fin_prevue"] == "2027-03-01T11:30:00Z"
    assert (dossier_crise(reglages) / "periodes.jsonl").is_file()
    ev = lignes_flux(reglages)[-1]
    assert (ev["type"], ev["statut"], ev["etape"]) == ("crise.periode", "ouverte", 1)
    assert ev["source"] == "crise"
    assert ouvrir(reglages, horloge.avancer(hours=2))["numero"] == 2
    assert [
        x["numero"]
        for x in crise("periodes").lire(reglages)
        if x["acte"] == "ouverture"
    ] == [1, 2]


def test_k_6_ouverture_refusee_sous_le_seuil(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse):
        ouvrir(r, horloge)
    assert releve(tmp_path) == avant


@pytest.mark.parametrize(
    ("tempo", "duree", "accepte"),
    [
        ("debut", "1h", True),
        ("debut", "4h", True),
        ("debut", "30min", False),
        ("debut", "5h", False),
        ("stable", "12h", True),
        ("stable", "24h", True),
        ("stable", "11h", False),
        ("stable", "25h", False),
        ("juridique_personnel", "12h", True),
        ("juridique_personnel", "24h", True),
        ("juridique_personnel", "6h", False),
        ("juridique_personnel", "36h", False),
        ("nocturne", "2h", False),
        ("debut", "deux heures", False),
    ],
)
def test_k_6_bornes_de_duree(tmp_path, horloge, tempo, duree, accepte):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    if accepte:
        assert ouvrir(r, horloge, tempo=tempo, duree=duree)["duree"] == duree
    else:
        avant = releve(tmp_path)
        with pytest.raises(crise("modes").ActeRefuse):
            ouvrir(r, horloge, tempo=tempo, duree=duree)
        assert releve(tmp_path) == avant


def test_k_6_jamais_au_dela_du_max(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__periode__stable={"min": "12h", "max": "48h"})
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    with pytest.raises(crise("modes").ActeRefuse):
        ouvrir(r, horloge, tempo="stable", duree="30h")


# ------------------------------------------------------------------ K-6, la clôture


def test_k_6_cloture(reglages, horloge):
    ouvrir(reglages, horloge)
    entree = clore(reglages, horloge.avancer(hours=2))
    assert entree["numero"] == 1
    assert entree["acte"] == "cloture"
    assert entree["ts"] == "2027-03-01T11:00:00Z"
    assert entree["reflexion"] == reflexion_complete()
    types = [
        (e["type"], e.get("statut"), e.get("etape")) for e in lignes_flux(reglages)
    ]
    assert ("crise.periode", "close", 1) in types
    assert any(t == "crise.reflexion" and n == 1 for t, _, n in types)


def _temps_sans(cle):
    return {k: v for k, v in temps_complets().items() if k != cle}


def _temps_renverses():
    return dict(reversed(list(temps_complets().items())))


@pytest.mark.parametrize(
    ("cas", "champs", "numero"),
    [
        ("periode inconnue", {}, 9),
        ("un temps manque", {"temps": _temps_sans("revue")}, 1),
        ("ordre des temps", {"temps": _temps_renverses()}, 1),
        ("temps vide", {"temps": temps_complets() | {"options": ""}}, 1),
        ("temps de trop", {"temps": temps_complets() | {"sieste": "oui"}}, 1),
        ("reflexion absente", {"reflexion": None}, 1),
        (
            "trois questions",
            {"reflexion": reflexion_complete() | {"questions": ["a", "b", "c"]}},
            1,
        ),
        (
            "question vide",
            {"reflexion": reflexion_complete() | {"questions": ["a", "b", "c", ""]}},
            1,
        ),
        (
            "sans alternative",
            {"reflexion": reflexion_complete() | {"alternatives": []}},
            1,
        ),
        (
            "echec entier vide",
            {"reflexion": reflexion_complete() | {"echec_entier": ""}},
            1,
        ),
        ("decision incomplete", {"decisions": [decision_complete(raison="")]}, 1),
    ],
)
def test_k_6_k_7_cloture_refusee_sans_rien_ecrire(
    tmp_path, horloge, cas, champs, numero
):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    ouvrir(r, horloge)
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse) as e:
        clore(r, horloge.avancer(hours=1), numero=numero, **champs)
    assert e.value.raisons
    assert releve(tmp_path) == avant


def test_k_6_deja_close_refusee(reglages, horloge):
    ouvrir(reglages, horloge)
    clore(reglages, horloge.avancer(hours=1))
    with pytest.raises(crise("modes").ActeRefuse):
        clore(reglages, horloge.avancer(hours=1))


# ------------------------------------------------------------------ K-7


def test_k_7_decisions_au_flux(reglages, horloge):
    ouvrir(reglages, horloge)
    deux = [decision_complete(), decision_complete(decision="préparer l'attente")]
    entree = clore(reglages, horloge.avancer(hours=1), decisions=deux)
    assert entree["decisions"] == deux
    decisions = [e for e in lignes_flux(reglages) if e["type"] == "crise.decision"]
    assert len(decisions) == 2 and all(e["etape"] == 1 for e in decisions)


def test_k_7_reflexion_au_flux(reglages, horloge):
    ouvrir(reglages, horloge)
    clore(reglages, horloge.avancer(hours=1))
    notes = [e for e in lignes_flux(reglages) if e["type"] == "crise.reflexion"]
    assert len(notes) == 1 and notes[0]["etape"] == 1


def test_k_7_reflexion_non_exigee_sous_son_seuil(tmp_path, horloge):
    r = reglages_pour(tmp_path, crise__seuils_outils__cellule_reflexion=4)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    ouvrir(r, horloge)
    entree = clore(r, horloge.avancer(hours=1), reflexion=None)
    assert entree["acte"] == "cloture"


def test_k_7_decision_complete_sans_manque(reglages):
    assert crise("periodes").verifier_decision(decision_complete(), reglages) == []


@pytest.mark.parametrize(
    "champ",
    [
        "decision",
        "raison",
        "action",
        "heure",
        "options_ecartees",
        "reversibilite",
        "rouvrirait",
        "revue",
    ],
)
@pytest.mark.parametrize("forme", ["absent", "vide"])
def test_k_7_chaque_champ_du_journal(reglages, champ, forme):
    d = decision_complete()
    if forme == "absent":
        del d[champ]
    else:
        d[champ] = [] if champ == "options_ecartees" else ""
    assert crise("periodes").verifier_decision(d, reglages)


def test_k_7_enjeu_fort_options_et_controles(reglages):
    v = crise("periodes").verifier_decision
    cinq = [
        "pourquoi",
        "ce qui se passera",
        "proportionné",
        "compris de tous",
        "mon jugement",
    ]
    assert v(decision_complete(enjeu="fort", controles=cinq), reglages) == []
    assert v(decision_complete(enjeu="fort", controles=cinq[:4]), reglages)
    assert v(decision_complete(enjeu="fort"), reglages)
    r = poser(reglages, "crise.options_min", 3)
    assert v(decision_complete(enjeu="fort", controles=cinq), r)
    trois = decision_complete(enjeu="fort", controles=cinq, options_ecartees=["a", "b"])
    assert v(trois, r) == []

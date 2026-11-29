"""C10-4 et C10-5 · L'intensité du général règle le tirage ; chaque carte a sa raison.

Interface (C10-4) : `tirer(cartes, reglages, *, graine=None, etats=None)`. `etats` donne
l'intensité de chaque général (son `assignee`) : `normal`, `renforce`, `reduit` ou `arret`.
Sans `etats`, ou pour un général absent, ou pour une carte sans assigné : la règle normale,
celle d'A3-3, inchangée. La sortie porte en plus `raisons` : l'identifiant de chaque carte
vers la raison de son sort (C10-5).
"""

from __future__ import annotations

import pytest

from .aides import GRAINE, avec, carte, fiche, routine_passage

ETATS = ("normal", "renforce", "reduit", "arret")


def _de(sortie: dict, prefixe: str) -> list[str]:
    return sorted(t for t in sortie["tirees"] if t.startswith(prefixe))


@pytest.mark.parametrize(
    "etat, attendu", [("normal", 1), ("reduit", 1), ("renforce", 3), ("arret", 3)]
)
def test_c10_4_l_intensite_du_general_regle_l_echantillon(
    controle, reglages, etat, attendu
):
    """C10-4 : intensité 1 hors zone, `controle.echantillon` à 1. Un général normal ou réduit :
    une carte ; renforcé ou à l'arrêt : toutes. L'autre général, normal, garde son échantillon."""
    r = avec(reglages, "controle.echantillon", 1)
    cartes = [carte(f"c{i}", routine_passage(), "chasseur") for i in range(3)]
    cartes += [carte(f"j{i}", routine_passage(), "juriste") for i in range(3)]
    sortie = controle.tirer(
        cartes, r, graine=GRAINE, etats={"chasseur": etat, "juriste": "normal"}
    )
    assert len(_de(sortie, "c")) == attendu
    assert len(_de(sortie, "j")) == 1


@pytest.mark.parametrize(
    "etat, attendu", [("normal", 2), ("reduit", 2), ("renforce", 4), ("arret", 4)]
)
def test_c10_4_l_intensite_du_general_regle_la_zone_dangereuse(
    controle, reglages, etat, attendu
):
    """C10-4 : zone dangereuse, `controle.zone_dangereuse` à 0,5, quatre cartes. Normal ou
    réduit : `ceil(0,5 × 4)` ; renforcé ou à l'arrêt : toutes."""
    r = avec(reglages, "controle.zone_dangereuse", 0.5)
    cartes = [
        carte(f"z{i}", routine_passage(zone_dangereuse=True), "chasseur")
        for i in range(4)
    ]
    sortie = controle.tirer(cartes, r, graine=GRAINE, etats={"chasseur": etat})
    assert len(_de(sortie, "z")) == attendu


@pytest.mark.parametrize(
    "etat, attendu", [("normal", 0), ("reduit", 0), ("renforce", 0), ("arret", 3)]
)
def test_c10_4_seul_l_arret_tire_l_intensite_0(controle, reglages, etat, attendu):
    """C10-4 : intensité 0 hors zone. Jamais tirée, sauf pour un général à l'arrêt : toutes."""
    cartes = [carte(f"e{i}", fiche("eclair_reversible"), "chasseur") for i in range(3)]
    sortie = controle.tirer(cartes, reglages, graine=GRAINE, etats={"chasseur": etat})
    assert len(_de(sortie, "e")) == attendu


@pytest.mark.parametrize("etat", ETATS)
def test_c10_4_la_porte_p7_et_les_fiches_nommees_quel_que_soit_l_etat(
    controle, reglages, etat
):
    """C10-4 : quelle que soit l'intensité du général, une carte d'intensité 2 ou 3 n'est pas
    tirée et va à `porte_p7` ; une fiche absente est tirée et nommée."""
    cartes = [
        carte("l1", fiche("livrable"), "chasseur"),
        {"id": "absente", "assignee": "chasseur", "body": "# Sans en-tête\n"},
    ]
    sortie = controle.tirer(cartes, reglages, graine=GRAINE, etats={"chasseur": etat})
    assert sortie["tirees"] == ["absente"]
    assert sortie["porte_p7"] == ["l1"]
    assert "absente" in sortie["nommees"]


def test_c10_4_sans_etat_ou_sans_assigne_la_regle_normale(controle, reglages):
    """C10-4 : `etats` absent ou vide, un général absent de `etats`, une carte sans assigné :
    la règle normale (`controle.echantillon` à 1 : une carte par général)."""
    r = avec(reglages, "controle.echantillon", 1)
    cartes = [carte(f"c{i}", routine_passage(), "chasseur") for i in range(3)]
    for etats in (None, {}, {"juriste": "renforce"}):
        sortie = controle.tirer(cartes, r, graine=GRAINE, etats=etats)
        assert len(sortie["tirees"]) == 1, etats
    orphelines = []
    for i in range(3):
        orpheline = carte(f"o{i}", routine_passage(), "chasseur")
        orpheline["assignee"] = None
        orphelines.append(orpheline)
    sortie = controle.tirer(
        orphelines, r, graine=GRAINE, etats={"chasseur": "renforce"}
    )
    assert len(sortie["tirees"]) == 1


def test_c10_5_chaque_carte_a_sa_raison(controle, reglages):
    """C10-5 : `raisons` porte chaque carte lue, une raison non vide qui nomme la règle qui a
    décidé : `P7`, `intensité 0`, `controle.zone_dangereuse`, `controle.echantillon`, le refus
    de la fiche ; l'état `renforce` à côté de sa règle ; `controle.passage.arret`."""
    r = avec(reglages, "controle.echantillon", 1)
    absente = {"id": "absente", "assignee": "chasseur", "body": "# Sans en-tête\n"}
    cartes = [
        carte("p7", fiche("livrable"), "chasseur"),
        carte("zero", fiche("eclair_reversible"), "chasseur"),
        carte("zone", fiche("eclair_reversible", zone_dangereuse=True), "chasseur"),
        carte("un", routine_passage(), "chasseur"),
        absente,
        carte("r_un", routine_passage(), "juriste"),
        carte("r_zone", routine_passage(zone_dangereuse=True), "juriste"),
        carte("a_zero", fiche("eclair_reversible"), "poste"),
    ]
    sortie = controle.tirer(
        cartes,
        r,
        graine=GRAINE,
        etats={"chasseur": "normal", "juriste": "renforce", "poste": "arret"},
    )
    raisons = sortie["raisons"]
    assert set(raisons) == {c["id"] for c in cartes}
    assert all(isinstance(x, str) and x.strip() for x in raisons.values()), raisons
    assert "P7" in raisons["p7"]
    assert "intensité 0" in raisons["zero"]
    assert "controle.zone_dangereuse" in raisons["zone"]
    assert "controle.echantillon" in raisons["un"]
    assert "fiche de contrôle" in raisons["absente"]
    assert "controle.echantillon" in raisons["r_un"] and "renforce" in raisons["r_un"]
    assert "controle.zone_dangereuse" in raisons["r_zone"]
    assert "renforce" in raisons["r_zone"]
    assert "controle.passage.arret" in raisons["a_zero"]
    assert set(sortie["tirees"]) == {
        "zone",
        "un",
        "absente",
        "r_un",
        "r_zone",
        "a_zero",
    }

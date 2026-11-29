"""A3-3 · Le tirage de l'échantillon, par script : un test par alinéa.

Interface : `tirer(cartes, reglages, *, graine=None) -> dict`. Une carte est une table aux noms
de colonnes de la table `tasks` de Hermes (`id`, `assignee`, `body`, ...). La sortie porte
`graine` (entier), `tirees` (identifiants tirés), `porte_p7` (identifiants d'intensité 2 ou 3,
comptés à part) et `nommees` (identifiant vers sa raison, pour une fiche illisible, absente ou
« intensité non justifiée »). Le général d'une carte est son `assignee`.
"""

from __future__ import annotations

import json
import math

import pytest

from .aides import GRAINE, avec, carte, fiche, routine_passage


def _texte(sortie: dict) -> str:
    return json.dumps(sortie, ensure_ascii=False, default=str)


def test_a3_3_intensite_0_hors_zone_jamais_tiree(controle, reglages):
    """A3-3 : intensité 0, hors zone dangereuse : jamais tirée."""
    cartes = [carte(f"t{i}", fiche("eclair_reversible")) for i in range(6)]
    for graine in range(10):
        assert controle.tirer(cartes, reglages, graine=graine)["tirees"] == []


def test_a3_3_intensite_1_echantillon_par_general(controle, reglages):
    """A3-3 : intensité 1, hors zone : `controle.echantillon` cartes tirées au hasard par
    général."""
    r = avec(reglages, "controle.echantillon", 1)
    cartes = [carte(f"c{i}", routine_passage(), "chasseur") for i in range(3)]
    cartes += [carte(f"j{i}", routine_passage(), "juriste") for i in range(3)]
    tirees = controle.tirer(cartes, r, graine=GRAINE)["tirees"]
    assert len(tirees) == 2
    assert sum(t.startswith("c") for t in tirees) == 1
    assert sum(t.startswith("j") for t in tirees) == 1


def test_a3_3_intensite_1_toutes_s_il_y_en_a_moins(controle, reglages):
    """A3-3 : toutes les cartes du général s'il y en a moins que `controle.echantillon`."""
    r = avec(reglages, "controle.echantillon", 5)
    cartes = [carte(f"t{i}", routine_passage()) for i in range(3)]
    assert sorted(controle.tirer(cartes, r, graine=GRAINE)["tirees"]) == [
        "t0",
        "t1",
        "t2",
    ]


def test_a3_3_echantillon_nul_tout_est_tire_et_dit(controle, reglages):
    """A3-3 : `controle.echantillon` nul, sa valeur de l'exemple : toutes sont tirées, et la
    sortie dit « controle.echantillon non chiffré »."""
    assert reglages["controle"]["echantillon"] is None
    cartes = [carte(f"t{i}", routine_passage()) for i in range(6)]
    sortie = controle.tirer(cartes, reglages, graine=GRAINE)
    assert sorted(sortie["tirees"]) == [f"t{i}" for i in range(6)]
    assert "controle.echantillon non chiffré" in _texte(sortie)


def test_a3_3_zone_dangereuse_tiree_a_100_pour_cent_sur_cinquante_graines(
    controle, reglages
):
    """A3-3 (R68) : en zone dangereuse à 1.0, toutes les cartes d'intensité 0 ou 1 sont tirées,
    quelle que soit la graine, sur cinquante graines."""
    r = avec(reglages, "controle.echantillon", 1)
    cartes = [carte(f"z{i}", routine_passage(zone_dangereuse=True)) for i in range(4)]
    cartes += [
        carte(f"e{i}", fiche("eclair_reversible", zone_dangereuse=True))
        for i in range(3)
    ]
    attendues = sorted(c["id"] for c in cartes)
    for graine in range(50):
        assert sorted(controle.tirer(cartes, r, graine=graine)["tirees"]) == attendues


@pytest.mark.parametrize("part, n", [(0.5, 4), (0.5, 3), (0.25, 5), (0.1, 7)])
def test_a3_3_zone_dangereuse_tire_ceil_de_la_part(controle, reglages, part, n):
    """A3-3 : en zone dangereuse, `ceil(controle.zone_dangereuse × n)` cartes tirées parmi les
    n."""
    r = avec(reglages, "controle.zone_dangereuse", part)
    cartes = [carte(f"z{i}", routine_passage(zone_dangereuse=True)) for i in range(n)]
    tirees = controle.tirer(cartes, r, graine=GRAINE)["tirees"]
    assert len(tirees) == math.ceil(part * n)
    assert set(tirees) <= {c["id"] for c in cartes}


def test_a3_3_intensite_2_ou_3_non_tiree_comptee_a_part(controle, reglages):
    """A3-3 : intensité 2 ou 3 : non tirée ; sa revue passe par la porte P7 ; la sortie la
    compte à part."""
    cartes = [
        carte("l1", fiche("livrable")),
        carte("i1", fiche("irreversible", zone_dangereuse=True)),
        carte("r1", routine_passage()),
    ]
    sortie = controle.tirer(cartes, reglages, graine=GRAINE)
    assert "l1" not in sortie["tirees"] and "i1" not in sortie["tirees"]
    assert set(sortie["porte_p7"]) == {"l1", "i1"}
    assert sortie["tirees"] == ["r1"]


def test_a3_3_fiche_illisible_absente_ou_non_justifiee_tiree_et_nommee(
    controle, reglages
):
    """A3-3 : une fiche illisible, absente ou « intensité non justifiée » : tirée, et nommée."""
    sans_critere = fiche("eclair_reversible")
    del sans_critere["criteres"]["volume"]
    cartes = [
        {"id": "absente", "assignee": "chasseur", "body": "# Une carte sans en-tête\n"},
        {"id": "illisible", "assignee": "chasseur", "body": "---\ncontrole: [x\n---\n"},
        carte("non_justifiee", sans_critere),
        carte("propre", fiche("eclair_reversible")),
    ]
    sortie = controle.tirer(cartes, reglages, graine=GRAINE)
    for nom in ("absente", "illisible", "non_justifiee"):
        assert nom in sortie["tirees"], nom
        assert nom in sortie["nommees"], nom
    assert "intensité non justifiée" in sortie["nommees"]["non_justifiee"]
    assert "propre" not in sortie["tirees"] and "propre" not in sortie["nommees"]


def test_a3_3_une_meme_graine_un_meme_tirage(controle, reglages):
    """A3-3 : une même graine rend le même tirage, et la sortie porte la graine."""
    r = avec(reglages, "controle.echantillon", 2)
    cartes = [carte(f"t{i}", routine_passage()) for i in range(12)]
    for graine in (0, 1, 7, 12345):
        premier = controle.tirer(cartes, r, graine=graine)
        second = controle.tirer(cartes, r, graine=graine)
        assert premier["graine"] == second["graine"] == graine
        assert sorted(premier["tirees"]) == sorted(second["tirees"])
        assert len(premier["tirees"]) == 2


def test_a3_3_sans_graine_elle_vient_du_systeme_et_se_rejoue(controle, reglages):
    """A3-3 : sans graine donnée, elle vient du système ; la sortie la porte, et la rejouer rend
    le même tirage."""
    r = avec(reglages, "controle.echantillon", 2)
    cartes = [carte(f"t{i}", routine_passage()) for i in range(12)]
    sortie = controle.tirer(cartes, r)
    assert isinstance(sortie["graine"], int)
    rejoue = controle.tirer(cartes, r, graine=sortie["graine"])
    assert sorted(rejoue["tirees"]) == sorted(sortie["tirees"])

"""K-5 : le calculateur des horloges (spec du paquet K)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from .montage_k import UTC, crise, poser, reglages_pour


@pytest.fixture
def reglages(tmp_path):
    return reglages_pour(tmp_path)


def test_k_5_rgpd_72_heures(reglages):
    depart = datetime(2027, 3, 1, 9, 0, tzinfo=UTC)
    assert crise("horloges").echeances("rgpd", depart, reglages) == [
        ("72h", datetime(2027, 3, 4, 9, 0, tzinfo=UTC))
    ]


def test_k_5_nis2_trois_jalons_et_le_mois_du_calendrier(reglages):
    depart = datetime(2027, 1, 31, 10, 0, tzinfo=UTC)
    assert crise("horloges").echeances("nis2", depart, reglages) == [
        ("24h", datetime(2027, 2, 1, 10, 0, tzinfo=UTC)),
        ("72h", datetime(2027, 2, 3, 10, 0, tzinfo=UTC)),
        ("1mois", datetime(2027, 2, 28, 10, 0, tzinfo=UTC)),
    ]


def test_k_5_le_mois_garde_le_jour(reglages):
    depart = datetime(2027, 4, 15, 8, 30, tzinfo=UTC)
    (_, _, (_, mois),) = crise("horloges").echeances("nis2", depart, reglages)  # fmt: skip
    assert mois == datetime(2027, 5, 15, 8, 30, tzinfo=UTC)


def test_k_5_l_an_du_calendrier(reglages):
    r = poser(reglages, "crise.horloges", {"prescription": ["1an"]})
    depart = datetime(2028, 2, 29, 12, 0, tzinfo=UTC)
    assert crise("horloges").echeances("prescription", depart, r) == [
        ("1an", datetime(2029, 2, 28, 12, 0, tzinfo=UTC))
    ]


def test_k_5_un_fuseau_autre_que_utc(reglages):
    paris = timezone(timedelta(hours=1))
    depart = datetime(2027, 3, 15, 8, 30, tzinfo=paris)
    ((_, echeance),) = crise("horloges").echeances("rgpd", depart, reglages)
    assert echeance == depart + timedelta(hours=72)


def test_k_5_ordre_des_jalons_du_reglage(reglages):
    r = poser(reglages, "crise.horloges", {"x": ["3j", "1h", "2sem"]})
    depart = datetime(2027, 3, 1, tzinfo=UTC)
    rendu = crise("horloges").echeances("x", depart, r)
    assert [j for j, _ in rendu] == ["3j", "1h", "2sem"]
    assert [e - depart for _, e in rendu] == [
        timedelta(days=3),
        timedelta(hours=1),
        timedelta(weeks=2),
    ]


def test_k_5_regime_inconnu_refuse(reglages):
    with pytest.raises(crise("modes").ActeRefuse):
        crise("horloges").echeances(
            "inconnu", datetime(2027, 3, 1, tzinfo=UTC), reglages
        )


def test_k_5_depart_sans_fuseau_refuse(reglages):
    with pytest.raises(crise("modes").ActeRefuse):
        crise("horloges").echeances("rgpd", datetime(2027, 3, 1, 9, 0), reglages)

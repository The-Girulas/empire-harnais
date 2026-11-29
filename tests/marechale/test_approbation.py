"""A1-12 : le taux d'approbation, par type de retour (décision 14 ; criteres/A1.md).

La fonction est `taux_approbation(retours)` du module `empire_harnais.marechale`. Un retour
est une table `{"type": <texte non vide>, "approuve": <booléen>}`. Le résultat est une table,
un type par clé, chacun `{"nombre": <retours>, "approuves": <approuvés>, "taux": <rapport>}`.
Un refus lève ValueError et nomme le rang du retour, compté à partir de 1 (« rang 3 »)."""

from __future__ import annotations

import pytest

from .conftest import TITRES, module_marechale, section


@pytest.fixture
def taux_approbation():
    return module_marechale().taux_approbation


def _r(type_, approuve):
    return {"type": type_, "approuve": approuve}


def test_a1_12_rapports_d_une_liste_figee(taux_approbation):
    """A1-12 : pour chaque type, le nombre de retours, le nombre d'approuvés et leur rapport,
    sur une liste figée aux rapports connus."""
    retours = [
        _r("code", True),
        _r("code", False),
        _r("code", True),
        _r("mail", True),
        _r("mail", True),
        _r("juridique", False),
    ]
    resultat = taux_approbation(retours)
    assert set(resultat) == {"code", "mail", "juridique"}
    attendus = {"code": (3, 2, 2 / 3), "mail": (2, 2, 1.0), "juridique": (1, 0, 0.0)}
    for type_, (nombre, approuves, taux) in attendus.items():
        assert resultat[type_]["nombre"] == nombre
        assert resultat[type_]["approuves"] == approuves
        assert resultat[type_]["taux"] == pytest.approx(taux)


def test_a1_12_liste_vide_rend_un_resultat_vide(taux_approbation):
    """A1-12 : une liste vide rend un résultat vide."""
    assert taux_approbation([]) == {}


@pytest.mark.parametrize(
    "fautif", [{"approuve": True}, _r("", True)], ids=["sans-type", "type-vide"]
)
def test_a1_12_retour_sans_type_refuse_avec_son_rang(taux_approbation, fautif):
    """A1-12 : un retour sans type est refusé en nommant son rang."""
    with pytest.raises(ValueError, match=r"rang 3\b"):
        taux_approbation([_r("code", True), _r("mail", False), fautif])


@pytest.mark.parametrize(
    "fautif",
    [_r("code", 1), _r("code", "oui"), _r("code", None), {"type": "code"}],
    ids=["entier", "texte", "nul", "absent"],
)
def test_a1_12_approuve_non_booleen_refuse_avec_son_rang(taux_approbation, fautif):
    """A1-12 : un retour dont `approuve` n'est pas un booléen est refusé en nommant son
    rang."""
    with pytest.raises(ValueError, match=r"rang 2\b"):
        taux_approbation([_r("code", True), fautif, _r("mail", False)])


def test_a1_12_mon_role_dit_le_suivi_du_taux(soul_livree):
    """A1-12 : `## Mon rôle` dit qu'elle suit ce taux d'approbation, par type de retour."""
    corps = section(soul_livree, TITRES[0]).lower()
    assert "taux d'approbation" in corps
    assert "type de retour" in corps

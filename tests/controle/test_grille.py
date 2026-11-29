"""A3-8 · La grille de constats et le verdict : un test par alinéa.

Interface : `lot_du_verdict(verdict, reglages) -> "accepte" | "refuse" | None` valide un verdict
(`statut`, `constats`) et rend son lot ; un verdict refusé lève `ValueError`, dont le message
nomme le champ et ce qui était attendu.
"""

from __future__ import annotations

import pytest

from .aides import avec


def _constat(**plus) -> dict:
    c = {
        "severite": "P1",
        "constat": "la zone dangereuse n'est pas tirée à 100 %",
        "preuve": "tests/controle/test_echantillon.py rouge sur la graine 3",
        "cause": "le tirage applique l'échantillon avant la zone",
    }
    c.update(plus)
    return c


def test_a3_8_un_verdict_valide_porte_statut_et_constats(controle, reglages):
    """A3-8 : un verdict porte `statut`, dans `revue.statuts`, et `constats`, chacun avec
    `severite` dans `revue.severites` et `constat`, `preuve`, `cause` non vides."""
    verdict = {"statut": "ecarts", "constats": [_constat(), _constat(severite="P3")]}
    assert controle.lot_du_verdict(verdict, reglages) == "refuse"


def test_a3_8_un_statut_hors_de_la_liste_est_refuse(controle, reglages):
    """A3-8 : le statut est dans `revue.statuts` ; le refus nomme le champ et l'attendu."""
    with pytest.raises(ValueError, match="statut") as refus:
        controle.lot_du_verdict({"statut": "bon", "constats": []}, reglages)
    assert "passe" in str(refus.value)


def test_a3_8_une_severite_hors_de_la_liste_est_refusee(controle, reglages):
    """A3-8 : chaque constat porte `severite`, dans `revue.severites`."""
    verdict = {"statut": "ecarts", "constats": [_constat(severite="P7")]}
    with pytest.raises(ValueError, match="severite") as refus:
        controle.lot_du_verdict(verdict, reglages)
    assert "P0" in str(refus.value)


@pytest.mark.parametrize("champ", ["constat", "preuve", "cause"])
@pytest.mark.parametrize("valeur", [None, "", "   "], ids=["absent", "vide", "blanc"])
def test_a3_8_constat_preuve_et_cause_non_vides(controle, reglages, champ, valeur):
    """A3-8 : `constat`, `preuve` et `cause` sont non vides : précis, prouvable, causé par ce
    travail ; le refus nomme le champ."""
    c = _constat()
    if valeur is None:
        del c[champ]
    else:
        c[champ] = valeur
    with pytest.raises(ValueError, match=champ):
        controle.lot_du_verdict({"statut": "ecarts", "constats": [c]}, reglages)


def test_a3_8_aucun_constat_est_valide(controle, reglages):
    """A3-8 : « aucun constat » est valide : `passe` avec une liste vide est accepté."""
    assert (
        controle.lot_du_verdict({"statut": "passe", "constats": []}, reglages)
        == "accepte"
    )


def test_a3_8_verdict_global_vrai_exige_le_statut(controle, reglages):
    """A3-8 : `revue.verdict_global` vrai : un verdict sans `statut` est refusé."""
    assert reglages["revue"]["verdict_global"] is True
    with pytest.raises(ValueError, match="statut"):
        controle.lot_du_verdict({"constats": []}, reglages)


def test_a3_8_verdict_global_faux_accepte_sans_statut_et_ne_compte_aucun_lot(
    controle, reglages
):
    """A3-8 : `revue.verdict_global` faux : un verdict sans statut est accepté, sans lot."""
    r = avec(reglages, "revue.verdict_global", False)
    assert controle.lot_du_verdict({"constats": [_constat(severite="P2")]}, r) is None


def test_a3_8_le_lot_de_chaque_statut(controle, reglages):
    """A3-8 : `passe` donne un lot accepté, `ecarts` un lot refusé, `humain_requis` aucun lot."""
    assert (
        controle.lot_du_verdict({"statut": "passe", "constats": []}, reglages)
        == "accepte"
    )
    ecarts = {"statut": "ecarts", "constats": [_constat()]}
    assert controle.lot_du_verdict(ecarts, reglages) == "refuse"
    humain = {"statut": "humain_requis", "constats": []}
    assert controle.lot_du_verdict(humain, reglages) is None

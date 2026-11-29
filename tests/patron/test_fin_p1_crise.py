"""P1 · Les outils de crise rattachés à leurs étapes : `controle-etape` les exige en crise.

Spécification : `[source privée]` de la campagne, critère P1-9 et décision 4.
Aujourd'hui les sept outils de crise ont `etapes: []` (`patron/contrats.yaml`) : aucun n'est
jamais exigé. Chacun garde son régime et son seuil ; ses étapes comprennent son étape cœur.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import outils_exiges, verifier_sortie

from .exemples import REGLAGES, copie

# outil : (étape cœur, contexte qui atteint son seuil)
CRISE = {
    "modes_crise": (1, {"mode_crise": 1}),
    "dix_secondes": (9, {"mode_crise": 1}),
    "documents_crise": (9, {"mode_crise": 2}),
    "cycle_huit_temps": (9, {"mode_crise": 3}),
    "cellule_reflexion": (6, {"mode_crise": 3}),
    "liste_urgence": (8, {"mode_crise": 1, "declencheurs": ["panne_connue"]}),
    "retex_exercice": (12, {"mode_crise": 1}),
}


def _outils() -> dict[str, dict]:
    return {o["id"]: o for o in contrats.charger()["outils"]}


def _en_crise(n: int, sorties: dict, contexte: dict) -> dict:
    sortie = copie(sorties[n])
    sortie["niveau"] = "operation"
    sortie.update(copie(contexte))
    return sortie


def _absent(manques: list[str], oid: str) -> bool:
    return any(m.startswith(f"outil obligatoire absent : {oid}") for m in manques)


@pytest.mark.parametrize("oid", sorted(CRISE))
def test_p1_9_etapes_de_l_outil(oid):
    outil = _outils()[oid]
    etapes = outil["etapes"]
    assert etapes, f"{oid} sans étape"
    assert all(
        isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 12 for n in etapes
    ), etapes
    assert CRISE[oid][0] in etapes, (oid, etapes)
    assert outil.get("regime") == "crise", outil


@pytest.mark.parametrize("oid", sorted(CRISE))
def test_p1_9_exige_en_crise(oid, sorties, dossier):
    n, contexte = CRISE[oid]
    sortie = _en_crise(n, sorties, contexte)
    sortie.setdefault("outils", {})
    sortie["outils"].pop(oid, None)
    assert oid in [o for o, _ in outils_exiges(n, sortie, REGLAGES)]
    manques = verifier_sortie(n, sortie, reglages=REGLAGES, base=dossier)
    assert _absent(manques, oid), manques


@pytest.mark.parametrize("oid", sorted(CRISE))
def test_p1_9_trace_leve_le_manque(oid, sorties, dossier):
    n, contexte = CRISE[oid]
    sortie = _en_crise(n, sorties, contexte)
    sortie["outils"] = {**(sortie.get("outils") or {}), oid: f"trace de {oid}"}
    manques = verifier_sortie(n, sortie, reglages=REGLAGES, base=dossier)
    assert not _absent(manques, oid), manques
    assert not any(m == f"outil inconnu : {oid}" for m in manques), manques


@pytest.mark.parametrize("n", range(1, 13))
def test_p1_9_rien_en_mode_zero(n, sorties):
    sortie = _en_crise(n, sorties, {"mode_crise": 0, "declencheurs": ["panne_connue"]})
    exiges = {o for o, _ in outils_exiges(n, sortie, REGLAGES)}
    assert not exiges & set(CRISE), exiges & set(CRISE)

"""H3-5 (AP48) : la clé `code` d'un rejeu au contrat de l'étape 10, gardée telle quelle.

Tests d'acceptation de l'auteur neuf du paquet H3
([source privée], H3-5). Le soldat ne les
récrit pas. Verts aujourd'hui : la fiche de reprise de la campagne dit que le pilote garde
ainsi ([source privée]) ; ces tests prouvent l'état gardé, sans rien refaire.

L'état gardé : `code` reste un terme interdit des contrats (`TERMES_DOMAINE` de
`tests/patron/garde.py`) ; le contrat de l'étape 10 déclare `commande` et `sortie` pour un
rejeu, pas `code` ; `formes.verifier_objet` tolère la clé en plus ; `trancher` la juge : un
rejeu sans entier de retour n'est pas complet, et un `passe` qui n'a que lui va à un humain.
Si le pilote tranche autrement, ces tests se redisent avant le soldat.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
TESTS = DEPOT / "tests"
EXEMPLE = DEPOT / "empire.yaml"
HARNAIS = {"harnais_commit": "a" * 40, "modele_juge": "meta/muse-essai"}
REJEU = {"commande": "pytest -q tests/a.py", "sortie": "3 passed"}


def _rejeux_de_l_etape_10() -> dict:
    contrats = importlib.import_module("empire_harnais.patron.contrats")
    (etape,) = [e for e in contrats.charger()["etapes"] if e["numero"] == 10]
    return etape["sortie"]["champs"]["rejeux"]


def _reglages() -> dict:
    return yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))


def _paquet(rejeu: dict) -> dict:
    return {"rejeux": [rejeu], "audit": [], "harnais": dict(HARNAIS)}


def test_h3_5_code_reste_un_terme_interdit_des_contrats(monkeypatch):
    monkeypatch.syspath_prepend(str(TESTS))
    garde = importlib.import_module("patron.garde")
    assert "code" in garde.TERMES_DOMAINE


def test_h3_5_le_contrat_de_l_etape_10_ne_declare_pas_code():
    rejeux = _rejeux_de_l_etape_10()
    assert set(rejeux["element"]["champs"]) == {"commande", "sortie"}


@pytest.mark.parametrize("code", [0, 1])
def test_h3_5_formes_tolere_la_cle_code(code):
    formes = importlib.import_module("empire_harnais.patron.formes")
    element = _rejeux_de_l_etape_10()["element"]
    rejeu = dict(REJEU, code=code)
    assert (
        formes.verifier_objet(rejeu, element["champs"], None, "rejeux[0].", None) == []
    )


def test_h3_5_trancher_juge_la_cle_code():
    jugement = importlib.import_module("empire_harnais.controle.jugement")
    passe = {"statut": "passe", "constats": []}
    sans_code = jugement.trancher(passe, _paquet(dict(REJEU)), _reglages())
    assert sans_code["statut"] == "humain_requis"
    avec_code = jugement.trancher(passe, _paquet(dict(REJEU, code=0)), _reglages())
    assert avec_code["statut"] == "passe"

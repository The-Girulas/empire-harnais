"""V2-6, les essais du soldat : les bords du registre de recette, de la fumée et du rappel."""

from __future__ import annotations

import copy
import shlex
import sys

import pytest

from .conftest import CARTE, PREUVE_RELATIVE, TS, charger
from .test_v2_6_fumee import Executant, pret
from .test_v2_6_recette import ELEMENTS, PREUVE, REGLAGES, base, charger_v26  # noqa: F401


@pytest.fixture
def RR():
    return charger_v26("empire_harnais.carnet.recette")


@pytest.mark.parametrize("chemin", ["/etc/hosts", "../hors/base.txt"])
def test_soldat_une_preuve_hors_de_la_base_est_refusee(RR, base, chemin):  # noqa: F811
    C = charger()
    r = RR.nouveau("camp_1", ELEMENTS)
    with pytest.raises(C.CarnetRefuse):
        RR.proposer(
            r, "R1", preuve={"nature": "fichier", "chemin": chemin}, par="e", base=base
        )


def test_soldat_un_registre_hors_de_la_forme_ne_leve_pas(RR, base):  # noqa: F811
    assert RR.controler_registre([], base=base)
    assert RR.controler_registre({"version": 1}, base=base)
    assert RR.controler_registre(
        {"version": 1, "campagne": "c", "elements": [3], "acceptation": None}, base=base
    )


def test_soldat_une_acceptation_sans_tout_tenu_est_refusee_au_controle(RR, base):  # noqa: F811
    r = copy.deepcopy(RR.nouveau("camp_1", ELEMENTS))
    r["acceptation"] = {"ts": "2026-11-18T10:00:00+01:00", "par": "principal"}
    lignes = RR.controler_registre(r, base=base, reglages=REGLAGES)
    assert any("acceptation" in x for x in lignes)


def test_soldat_une_commande_aux_guillemets_ouverts_est_un_echec(carnet, dossier):
    F = charger_v26("empire_harnais.carnet.fumee")
    c = pret(carnet, dossier, ["echo 'ouvert"])
    e = Executant()
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is False and e.appels == []
    assert f.lignes[0] == "échec (code 2) : echo 'ouvert"


def test_soldat_le_rappel_tronque_ne_laisse_pas_un_titre_orphelin(carnet, dossier):
    K = charger_v26("empire_harnais.carnet.compaction")
    c = copy.deepcopy(carnet)
    c["decisions"] = [
        {"ts": TS, "decision": f"Décision numéro {i} du découpage", "raison": "essai"}
        for i in range(40)
    ]
    chemin = dossier / f"{CARTE}.json"
    texte = K.rappel(c, chemin=chemin, reglages={"carnet": {"rappel_max": 200}})
    lignes = texte.splitlines()
    assert lignes[-1].startswith("(index tronqué")
    assert not lignes[-2].endswith(" :") or lignes[-2].startswith("Prochaine action")
    assert len(lignes) >= 3


def test_soldat_l_index_ne_compte_qu_une_fois_une_decision_repetee(carnet):
    K = charger_v26("empire_harnais.carnet.compaction")
    c = copy.deepcopy(carnet)
    c["decisions"].append(copy.deepcopy(c["decisions"][0]))
    assert K.index(c)["decisions"] == ["Garder un seul objet JSON par carte"]


def test_soldat_l_index_ignore_les_preuves_de_commande(carnet):
    K = charger_v26("empire_harnais.carnet.compaction")
    index = K.index(carnet)
    assert index["artefacts"] == [PREUVE_RELATIVE]
    assert PREUVE["commande"] not in index["artefacts"]


def test_soldat_le_chemin_de_l_interpreteur_se_trouve_sans_shell(carnet, dossier):
    F = charger_v26("empire_harnais.carnet.fumee")
    c = pret(carnet, dossier, [f"{shlex.quote(sys.executable)} -c pass"])
    assert F.fumer(c, base=dossier).ok is True

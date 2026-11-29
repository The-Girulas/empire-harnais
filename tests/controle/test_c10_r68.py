"""C10-11 · Les séquences de R68, livrées avec le harnais et jouées sans modèle.

R68 (`[source privée]` de la campagne) : « tirage de l'échantillon par script, zone dangereuse
à 100 %, passages renforcé, normal et arrêt sur des séquences simulées ; un général nouveau
commence en renforcé ». Le soldat écrit `src/empire_harnais/controle/sequences/r68.yaml` ; ce
test juge ce que rend son jeu avec l'exemple `empire.yaml`, pas son texte.
"""

from __future__ import annotations

from typing import Any

import pytest
import yaml

from .test_c10_montage import (
    CLE_INITIALE,
    GENERAL_NOUVEAU,
    SEQUENCE_R68,
    lignes,
    lots,
    simulation,  # noqa: F401 (la fixture)
    simuler,
    tirages,
)


def _jouer(simulation, banc, tmp_path, capsys, graine: int) -> Any:
    assert SEQUENCE_R68.is_file(), f"séquence absente : {SEQUENCE_R68}"
    h = tmp_path / f"r68-{graine}.jsonl"
    code, _, erreur = simuler(
        simulation, capsys, banc.config, SEQUENCE_R68, h, "--graine", str(graine)
    )
    assert code == 0, erreur
    return h


def _cartes_de_zone() -> tuple[set[str], set[str]]:
    """Les cartes de la séquence en zone dangereuse, et les autres."""
    donnees = yaml.safe_load(SEQUENCE_R68.read_text(encoding="utf-8"))
    zone, hors = set(), set()
    for pas in donnees["pas"]:
        for carte in pas.get("tirage") or []:
            (zone if carte.get("zone_dangereuse") is True else hors).add(carte["carte"])
    return zone, hors


def _sous_suite(suite: list[str], cherchee: list[str]) -> bool:
    reste = iter(suite)
    return all(any(x == voulu for x in reste) for voulu in cherchee)


def test_c10_11_un_general_nouveau_commence_en_renforce(
    simulation, banc, tmp_path, capsys
):
    """C10-11 (a) : la première ligne de chaque général est un tirage en renforcé, dont la
    raison dit « général nouveau » et nomme `controle.intensite_initiale_general`."""
    h = _jouer(simulation, banc, tmp_path, capsys, 7)
    premieres: dict[str, dict] = {}
    for ligne in lignes(h):
        premieres.setdefault(ligne["general"], ligne)
    assert premieres
    for general, ligne in premieres.items():
        assert ligne["type"] == "tirage", general
        assert ligne["intensite"] == "renforce", general
        assert GENERAL_NOUVEAU in ligne["raison"] and CLE_INITIALE in ligne["raison"]


def test_c10_11_les_passages_renforce_normal_et_arret(
    simulation, banc, tmp_path, capsys
):
    """C10-11 (b), (d) et (e) : un général passe de renforcé à normal, de normal à renforcé,
    puis à l'arrêt, dans cet ordre ; ses tirages se font en renforcé, en normal et à l'arrêt ;
    après l'arrêt, au moins cinq acceptations le laissent à l'arrêt."""
    h = _jouer(simulation, banc, tmp_path, capsys, 7)
    voulues = [
        "controle.passage.vers_normal",
        "controle.passage.vers_renforce",
        "controle.passage.arret",
    ]
    temoins = []
    for general in sorted({x["general"] for x in lignes(h)}):
        regles = [x["regle"] for x in lots(h, general)]
        if _sous_suite(regles, voulues):
            temoins.append(general)
    assert temoins, "aucun général ne passe vers normal, vers renforcé puis à l'arrêt"
    general = temoins[0]
    assert {"renforce", "normal", "arret"} <= {
        x["intensite"] for x in tirages(h, general)
    }
    ses_lots = lots(h, general)
    arret = next(
        i for i, x in enumerate(ses_lots) if x["regle"] == "controle.passage.arret"
    )
    apres = ses_lots[arret + 1 :]
    assert sum(x["resultat"] == "accepte" for x in apres) >= 5
    assert all(x["etat_apres"] == "arret" for x in apres)


@pytest.mark.parametrize("graine", [0, 1, 2, 3, 7])
def test_c10_11_la_zone_dangereuse_a_100_pour_cent(
    simulation, banc, tmp_path, capsys, graine
):
    """C10-11 (c) : quelle que soit la graine, chaque carte de zone dangereuse d'intensité 0 ou 1
    est tirée ; une ligne en normal porte une carte de zone d'intensité 0, tirée, et une carte
    d'intensité 0 hors zone, non tirée."""
    h = _jouer(simulation, banc, tmp_path, capsys, graine)
    zone, hors = _cartes_de_zone()
    assert zone, "aucune carte de zone dangereuse dans la séquence"
    vues = set()
    temoin = False
    for ligne in tirages(h):
        for carte in ligne["cartes"]:
            if carte["carte"] in zone and carte["niveau"] in (0, 1):
                vues.add(carte["carte"])
                assert carte["tiree"] is True, (graine, carte)
        if ligne["intensite"] == "normal":
            zone_0 = any(
                c["carte"] in zone and c["niveau"] == 0 and c["tiree"]
                for c in ligne["cartes"]
            )
            hors_0 = any(
                c["carte"] in hors and c["niveau"] == 0 and not c["tiree"]
                for c in ligne["cartes"]
            )
            temoin = temoin or (zone_0 and hors_0)
    assert vues, "aucune carte de zone d'intensité 0 ou 1 jouée"
    assert temoin, (
        "aucune ligne en normal ne montre la zone à 100 % contre l'intensité 0"
    )

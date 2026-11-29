"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par le carnet de marche.

Les réglages passent par le dictionnaire que reçoivent les fonctions du module ; seule la valeur
de la clé change entre deux passages.
"""

from __future__ import annotations

import copy
import json

from .conftest import CARTE, carnet_complet, lignes_du_flux, reglages_pour


def _modules():
    from empire_harnais.carnet import ancre, compaction, forme, fumee, rendu

    return ancre, compaction, forme, fumee, rendu


def test_r39_carnet__dossier(tmp_path):
    # Lecteur : src/empire_harnais/carnet/ancre.py:62 (`carnet.dossier`, lu par `chemin_carnet`),
    # que `Relecture.suffixe` suit (src/empire_harnais/carnet/compaction.py:163).
    _, compaction, _, _, _ = _modules()
    plein = tmp_path / "plein"
    vide = tmp_path / "vide"
    plein.mkdir()
    vide.mkdir()
    carnet = carnet_complet(plein)
    (plein / f"{CARTE}.json").write_text(json.dumps(carnet), encoding="utf-8")
    rendus = []
    for dossier in (plein, vide):
        reglages = reglages_pour(tmp_path, {"dossier": str(dossier)})
        suite = compaction.Relecture(reglages)
        suite.compactee("seance1", CARTE, kind="summarize")
        rendus.append(suite.suffixe("seance1"))
    assert "Prochaine action : " in rendus[0]
    assert "Décisions :" in rendus[0]
    assert "Prochaine action" not in rendus[1]
    assert rendus[1].endswith(f"{vide / (CARTE + '.json')} avant toute action.")


def test_r39_carnet__flux(tmp_path):
    # Lecteur : src/empire_harnais/carnet/ancre.py:153 (`carnet.flux`, lu par `_flux`).
    ancre, _, _, _, _ = _modules()
    lignes = {}
    for allume in (True, False):
        racine = tmp_path / f"flux-{allume}"
        reglages = reglages_pour(racine, {"flux": allume})
        carnet = carnet_complet(racine / "Empire")
        ancre.ecrire(
            racine / "Empire" / f"{CARTE}.json", carnet, None, reglages=reglages
        )
        lignes[allume] = (
            lignes_du_flux(reglages) if (racine / "Empire" / "Flux").exists() else []
        )
    assert [(x["type"], x["carte"]) for x in lignes[True]] == [("carnet_ecrit", CARTE)]
    assert lignes[False] == []


def test_r39_carnet__fumee_delai_s(tmp_path):
    # Lecteur : src/empire_harnais/carnet/fumee.py:90 (`carnet.fumee_delai_s`, le délai du lanceur).
    _, _, _, fumee, _ = _modules()
    carnet = carnet_complet(tmp_path)
    carnet["prise_de_poste"]["verifier"] = ["sleep 2"]
    carnet["prise_de_poste"]["lire"] = ["preuves/sortie.txt"]
    court = fumee.fumer(
        carnet, base=tmp_path, reglages=reglages_pour(tmp_path, {"fumee_delai_s": 1})
    )
    long = fumee.fumer(
        carnet, base=tmp_path, reglages=reglages_pour(tmp_path, {"fumee_delai_s": 30})
    )
    assert court.ok is False
    assert court.lignes[0].startswith("échec (code ")
    assert long.ok is True
    assert long.lignes == ("ok : sleep 2",)


def test_r39_carnet__marque_hypothese(tmp_path):
    # Lecteur : src/empire_harnais/carnet/rendu.py:68 (`carnet.marque_hypothese`).
    _, _, _, _, rendu = _modules()
    carnet = carnet_complet(tmp_path)
    a = rendu.rendre(
        carnet, reglages=reglages_pour(tmp_path, {"marque_hypothese": "Hypothèse :"})
    )
    b = rendu.rendre(
        carnet, reglages=reglages_pour(tmp_path, {"marque_hypothese": "Supposé :"})
    )
    assert "- [f2] Hypothèse : Le module voisin utilise le même format" in a
    assert "Supposé :" not in a
    assert "- [f2] Supposé : Le module voisin utilise le même format" in b
    assert "Hypothèse :" not in b


def test_r39_carnet__origines(tmp_path):
    # Lecteur : src/empire_harnais/carnet/forme.py:278 (`carnet.origines`).
    _, _, forme, _, _ = _modules()
    carnet = carnet_complet(tmp_path)
    large = reglages_pour(tmp_path, {"origines": ["compte_rendu", "memoire"]})
    etroit = reglages_pour(tmp_path, {"origines": ["memoire"]})
    assert forme.controler(carnet, base=tmp_path, reglages=large) == []
    refus = forme.controler(carnet, base=tmp_path, reglages=etroit)
    assert len(refus) == 1
    assert refus[0].startswith("faits[f2].origine")


def test_r39_carnet__rappel_max(tmp_path):
    # Lecteur : src/empire_harnais/carnet/compaction.py:110 (`carnet.rappel_max`).
    _, compaction, _, _, _ = _modules()
    carnet = carnet_complet(tmp_path)
    chemin = "c.json"
    large = compaction.rappel(
        carnet, chemin=chemin, reglages=reglages_pour(tmp_path, {"rappel_max": 2000})
    )
    court = compaction.rappel(
        carnet, chemin=chemin, reglages=reglages_pour(tmp_path, {"rappel_max": 200})
    )
    assert "(index tronqué" not in large
    assert "(index tronqué" in court
    assert len(court) < len(large)


def test_r39_carnet__tete_max(tmp_path):
    # Lecteur : src/empire_harnais/carnet/forme.py:253 (`carnet.tete_max`).
    _, _, forme, _, _ = _modules()
    carnet = carnet_complet(tmp_path)
    large = reglages_pour(tmp_path, {"tete_max": 2000})
    etroit = reglages_pour(tmp_path, {"tete_max": 100})
    assert forme.controler(copy.deepcopy(carnet), base=tmp_path, reglages=large) == []
    refus = forme.controler(copy.deepcopy(carnet), base=tmp_path, reglages=etroit)
    assert len(refus) == 1
    assert refus[0].endswith("au-delà de carnet.tete_max (100)")

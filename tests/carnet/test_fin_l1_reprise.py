"""L1-9 à L1-12 : les réglages, les sous-commandes, le gabarit, un module agnostique (R05, R33).

Spécification : [source privée].
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from .conftest import (
    CARTE,
    CLES_PRISE,
    CLES_STATUT,
    GABARIT,
    ORDRE,
    PROCHAINE,
    RACINE,
    SOURCES,
    carnet_complet,
    charger,
    lancer,
    reglages_pour,
)

# ------------------------------------------------------------------ L1-9, les réglages


def test_l1_9_les_cinq_defauts(C):
    R = charger("empire_harnais.carnet.reglages")
    assert R.lire({}, "carnet.dossier") is None
    assert R.lire({}, "carnet.marque_hypothese") == "Hypothèse :"
    assert R.lire({}, "carnet.origines") == [
        "autre_dossier",
        "memoire",
        "compte_rendu",
        "tiers",
    ]
    assert R.lire({}, "carnet.tete_max") == 2000
    assert R.lire({}, "carnet.flux") is True
    assert R.lire({"carnet": {"tete_max": 500}}, "carnet.tete_max") == 500
    assert set(R.DEFAUTS) == {"carnet"}


def test_l1_9_le_dossier_des_carnets(C, tmp_path):
    nul = reglages_pour(tmp_path)
    assert C.chemin_carnet("t_1", nul) == tmp_path / "Empire" / "Carnets" / "t_1.json"
    pose = reglages_pour(tmp_path, carnet={"dossier": str(tmp_path / "Mes carnets")})
    assert C.chemin_carnet("t_1", pose) == tmp_path / "Mes carnets" / "t_1.json"


@pytest.mark.parametrize("carte", ["../x", "t 1", "a/b", ""])
def test_l1_9_une_carte_hors_forme_n_a_pas_de_chemin(C, tmp_path, carte):
    with pytest.raises(C.CarnetRefuse):
        C.chemin_carnet(carte, reglages_pour(tmp_path))


def test_l1_9_les_origines_sont_un_reglage(C, carnet, dossier):
    carnet["faits"][1]["origine"] = "memoire"
    assert C.controler(carnet, base=dossier) == []
    raisons = C.controler(
        carnet, base=dossier, reglages={"carnet": {"origines": ["tiers"]}}
    )
    assert any("f2" in r for r in raisons), raisons


def test_l1_9_le_chargeur_du_harnais_reste_valide():
    resultat = config.charger_detail(RACINE / "empire.yaml")
    assert resultat.erreurs == [], resultat.erreurs[:3]


# ------------------------------------------------------------- L1-10, les sous-commandes


@pytest.fixture
def fichier(dossier, carnet) -> Path:
    chemin = dossier / f"{CARTE}.json"
    chemin.write_text(
        json.dumps(carnet, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return chemin


def test_l1_10_controler_accepte(fichier, capsys):
    assert lancer(["carnet", "controler", str(fichier)]) == 0


def test_l1_10_controler_refuse_une_raison_par_ligne(fichier, carnet, capsys):
    carnet["objectif"] = ""
    carnet["faits"][0].pop("preuve")
    fichier.write_text(json.dumps(carnet), encoding="utf-8")
    assert lancer(["carnet", "controler", str(fichier)]) == 1
    lignes = capsys.readouterr().out.splitlines()
    assert any("objectif" in ligne for ligne in lignes), lignes
    assert any("f1" in ligne for ligne in lignes), lignes
    assert not any("objectif" in ligne and "f1" in ligne for ligne in lignes), lignes


def test_l1_10_controler_lit_les_preuves_sous_la_base(tmp_path, capsys):
    base = tmp_path / "base"
    base.mkdir()
    carnet = carnet_complet(base)
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    chemin = ailleurs / f"{CARTE}.json"
    chemin.write_text(json.dumps(carnet), encoding="utf-8")
    assert lancer(["carnet", "controler", str(chemin)]) == 1
    assert lancer(["carnet", "controler", str(chemin), "--base", str(base)]) == 0


def test_l1_10_reprise_imprime_la_fiche(C, fichier, carnet, capsys):
    assert lancer(["carnet", "reprise", str(fichier)]) == 0
    assert capsys.readouterr().out.strip() == C.rendre(carnet).strip()


def test_l1_10_reprise_refuse_sans_fiche(fichier, carnet, capsys):
    carnet["prise_de_poste"]["verifier"] = []
    fichier.write_text(json.dumps(carnet), encoding="utf-8")
    assert lancer(["carnet", "reprise", str(fichier)]) == 1
    sortie = capsys.readouterr().out
    assert "verifier" in sortie
    assert PROCHAINE not in sortie


def test_l1_10_lire_donne_l_empreinte_puis_le_json(C, fichier, carnet, capsys):
    assert lancer(["carnet", "lire", str(fichier)]) == 0
    premiere, _, reste = capsys.readouterr().out.partition("\n")
    assert premiere == f"empreinte: {C.lire(fichier)[1]}"
    assert json.loads(reste) == carnet


def _config(tmp_path: Path) -> Path:
    (tmp_path / "Empire").mkdir(exist_ok=True)
    chemin = tmp_path / "empire-essai.yaml"
    chemin.write_text(
        yaml.safe_dump(
            {
                "chemins": {
                    "empire": str(tmp_path / "Empire"),
                    "flux": str(tmp_path / "Empire" / "Flux"),
                    "personnel": str(tmp_path / "Prive"),
                }
            }
        ),
        encoding="utf-8",
    )
    return chemin


def test_l1_10_ecrire_puis_refuser_une_version_perimee(
    C, dossier, carnet, tmp_path, capsys
):
    source = tmp_path / "source.json"
    source.write_text(json.dumps(carnet), encoding="utf-8")
    cible = dossier / f"{CARTE}.json"
    commune = ["--depuis", str(source), "--config", str(_config(tmp_path))]
    assert (
        lancer(["carnet", "ecrire", str(cible), *commune, "--empreinte", "neuf"]) == 0
    )
    sortie = capsys.readouterr().out
    assert f"empreinte: {C.lire(cible)[1]}" in sortie
    avant = cible.read_bytes()
    assert (
        lancer(["carnet", "ecrire", str(cible), *commune, "--empreinte", "0" * 64]) == 1
    )
    assert cible.read_bytes() == avant


def test_l1_10_ecrire_refuse_un_carnet_invalide(dossier, carnet, tmp_path, capsys):
    carnet["criteres"] = []
    source = tmp_path / "source.json"
    source.write_text(json.dumps(carnet), encoding="utf-8")
    cible = dossier / f"{CARTE}.json"
    argv = ["carnet", "ecrire", str(cible), "--depuis", str(source)]
    argv += ["--empreinte", "neuf", "--config", str(_config(tmp_path))]
    assert lancer(argv) == 1
    assert "criteres" in capsys.readouterr().out
    assert not cible.exists()


@pytest.mark.parametrize("contenu", ["{pas du json", None])
@pytest.mark.parametrize("action", ["controler", "reprise", "lire"])
def test_l1_10_un_fichier_illisible_sans_trace(tmp_path, capsys, contenu, action):
    chemin = tmp_path / f"{CARTE}.json"
    if contenu is not None:
        chemin.write_text(contenu, encoding="utf-8")
    assert lancer(["carnet", action, str(chemin)]) in (1, 2)
    sortie = capsys.readouterr()
    assert "Traceback" not in sortie.out + sortie.err


def test_l1_10_gabarit_imprime_le_gabarit(C, capsys):
    assert lancer(["carnet", "gabarit"]) == 0
    assert yaml.safe_load(capsys.readouterr().out) == C.gabarit()


# -------------------------------------------------------------------- L1-11, le gabarit


def test_l1_11_le_gabarit_du_skill_est_celui_du_module(C):
    assert GABARIT.is_file(), f"gabarit absent : {GABARIT}"
    gabarit = yaml.safe_load(GABARIT.read_text(encoding="utf-8"))
    assert gabarit == C.gabarit()
    assert list(gabarit) == ORDRE
    assert set(gabarit["statut"]) == CLES_STATUT
    assert set(gabarit["prise_de_poste"]) == CLES_PRISE


def test_l1_11_le_gabarit_vide_est_refuse_et_rempli_accepte(C, dossier):
    gabarit = C.gabarit()
    assert C.controler(copy.deepcopy(gabarit), base=dossier) != []
    complet = carnet_complet(dossier)
    rempli = {cle: complet[cle] for cle in gabarit}
    assert C.controler(rempli, base=dossier) == []


# ------------------------------------------------------------ L1-12, agnostique et propre

INTERDITS = ("Le Monarque", "Amadeus", "/Users/", "~/Carnet", "~/empire", "—", "–")


def test_l1_12_les_sources_et_le_gabarit_sont_agnostiques():
    assert SOURCES.is_dir(), f"module absent : {SOURCES}"
    fichiers = sorted(SOURCES.rglob("*.py")) + [GABARIT]
    assert len(fichiers) >= 4, fichiers
    fautes = [
        (str(f.relative_to(RACINE)), mot)
        for f in fichiers
        for mot in INTERDITS
        if f.is_file() and mot in f.read_text(encoding="utf-8")
    ]
    assert fautes == []
    assert all(f.is_file() for f in fichiers)


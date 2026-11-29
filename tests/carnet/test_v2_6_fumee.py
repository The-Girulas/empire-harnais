"""V2-6 : le test de fumée de la prise de poste, et les sous-commandes `fumee` et `rappel`.

Critères V26-9 et V26-10 de [source privée]
(EX-235). Le montage est celui de L1 (`tests/carnet/conftest.py`). Les commandes réelles passent
par l'interpréteur des tests, en chemin absolu ; les autres par une doublure.
"""

from __future__ import annotations

import copy
import json
import shlex
import sys
from pathlib import Path

import pytest

from .conftest import (
    CARTE,
    ETAT_CONNU,
    LIRE,
    charger,
    lancer,
    lignes_du_flux,
    reglages_pour,
)

PY = shlex.quote(sys.executable)


def charger_v26(nom: str):
    """Un module de V2-6 ; un échec nommé s'il n'existe pas encore."""
    import importlib

    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        pytest.fail(f"module absent : {e.name} (V2-6 n'est pas encore construit)")


@pytest.fixture
def F():
    return charger_v26("empire_harnais.carnet.fumee")


class Executant:
    """La doublure : note (argv, cwd, delai) ; rend le code donné par commande."""

    def __init__(self, codes: dict[str, int] | None = None):
        self.codes = dict(codes or {})
        self.appels: list[tuple[list[str], Path, int]] = []

    def __call__(self, argv, cwd, delai):
        self.appels.append((list(argv), Path(cwd), delai))
        return self.codes.get(shlex.join(argv), 0)


def pret(carnet: dict, dossier: Path, verifier: list[str]) -> dict:
    """Le carnet complet, ses chemins à lire posés sous `dossier`, ses commandes données."""
    c = copy.deepcopy(carnet)
    for chemin in LIRE:
        (dossier / chemin).parent.mkdir(parents=True, exist_ok=True)
        (dossier / chemin).write_text("x\n", encoding="utf-8")
    c["prise_de_poste"]["verifier"] = list(verifier)
    return c


# ---------------------------------------------------------------- V26-9, la fumée


def test_v26_9_tout_tient(F, carnet, dossier):
    cmd = f"{PY} -c pass"
    c = pret(carnet, dossier, [cmd])
    e = Executant()
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is True
    assert list(f.lignes) == [f"ok : {cmd}"]
    ((argv, cwd, delai),) = e.appels
    assert argv == [sys.executable, "-c", "pass"]
    assert cwd == dossier and delai == 60


def test_v26_9_une_commande_qui_echoue_et_l_etat_connu(F, carnet, dossier):
    rate, bon = f"{PY} -c rate", f"{PY} -c bon"
    c = pret(carnet, dossier, [rate, bon])
    e = Executant({shlex.join([sys.executable, "-c", "rate"]): 3})
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is False
    assert list(f.lignes) == [
        f"échec (code 3) : {rate}",
        f"ok : {bon}",
        f"état connu : {ETAT_CONNU}",
    ]
    assert len(e.appels) == 2


def test_v26_9_un_chemin_a_lire_absent(F, carnet, dossier):
    c = pret(carnet, dossier, [f"{PY} -c pass"])
    (dossier / LIRE[0]).unlink()
    f = F.fumer(c, base=dossier, executer=Executant())
    assert f.ok is False
    assert f"absent : {LIRE[0]}" in f.lignes
    assert f.lignes[-1] == f"état connu : {ETAT_CONNU}"


def test_v26_9_un_outil_absent_ne_part_pas(F, carnet, dossier):
    c = pret(carnet, dossier, ["outil-absent-v26 --verifier", f"{PY} -c pass"])
    e = Executant()
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is False
    assert "outil absent : outil-absent-v26" in f.lignes
    assert [a[0][0] for a in e.appels] == [sys.executable]


def test_v26_9_un_outil_relatif_present_sous_la_base(F, carnet, dossier):
    outil = dossier / "outils" / "verif.sh"
    outil.parent.mkdir()
    outil.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    c = pret(carnet, dossier, ["./outils/verif.sh --vite"])
    e = Executant()
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is True and e.appels[0][0] == ["./outils/verif.sh", "--vite"]


def test_v26_9_un_carnet_refuse_ne_lance_rien(F, carnet, dossier):
    c = pret(carnet, dossier, [f"{PY} -c pass"])
    c["objectif"] = " "
    e = Executant()
    f = F.fumer(c, base=dossier, executer=e)
    assert f.ok is False and e.appels == []
    assert f.lignes and all(
        x.startswith("refusé : ") or x.startswith("état connu : ") for x in f.lignes
    )
    assert any("objectif" in x for x in f.lignes)


def test_v26_9_le_delai_a_deux_valeurs(F, carnet, dossier, tmp_path):
    c = pret(carnet, dossier, [f"{PY} -c pass"])
    e = Executant()
    reg = reglages_pour(tmp_path, carnet={"fumee_delai_s": 7, "flux": False})
    F.fumer(c, base=dossier, reglages=reg, executer=e)
    assert e.appels[0][2] == 7


@pytest.mark.parametrize("valeur", [0, "60", True])
def test_v26_9_un_delai_hors_forme_est_refuse(F, carnet, dossier, tmp_path, valeur):
    from empire_harnais.config import ReglagesInvalides

    c = pret(carnet, dossier, [f"{PY} -c pass"])
    reg = reglages_pour(tmp_path, carnet={"fumee_delai_s": valeur, "flux": False})
    with pytest.raises(ReglagesInvalides) as refus:
        F.fumer(c, base=dossier, reglages=reg, executer=Executant())
    assert "carnet.fumee_delai_s" in str(refus.value)


def test_v26_9_l_executant_reel_sans_shell_ni_sortie(F, carnet, dossier):
    """La sortie imprimée, AAAAAZ, ne figure pas dans la commande : elle ne doit figurer nulle part."""
    bon = f"{PY} -c " + shlex.quote("print('A' * 5 + 'Z')")
    rate = f"{PY} -c " + shlex.quote("import sys; print('A' * 5 + 'Z'); sys.exit(4)")
    tube = f"{PY} -c pass | false"
    c = pret(carnet, dossier, [bon, rate])
    f = F.fumer(c, base=dossier)
    assert f.ok is False
    assert f"ok : {bon}" in f.lignes and f"échec (code 4) : {rate}" in f.lignes
    assert "AAAAAZ" not in "\n".join(f.lignes)
    sans_shell = pret(carnet, dossier, [tube])
    g = F.fumer(sans_shell, base=dossier)
    assert g.ok is True, "sans shell, le tube est un argument de l'interpréteur"


def test_v26_9_la_ligne_du_flux(F, carnet, dossier, tmp_path):
    reg = reglages_pour(tmp_path)
    c = pret(carnet, dossier, [f"{PY} -c pass"])
    F.fumer(c, base=dossier, reglages=reg, executer=Executant())
    rate = pret(carnet, dossier, [f"{PY} -c rate"])
    F.fumer(
        rate,
        base=dossier,
        reglages=reg,
        executer=Executant({shlex.join([sys.executable, "-c", "rate"]): 1}),
    )
    lignes = [{k: v for k, v in x.items() if k != "ts"} for x in lignes_du_flux(reg)]
    assert lignes == [
        {"type": "carnet_fumee", "source": "carnet", "carte": CARTE, "statut": "ok"},
        {"type": "carnet_fumee", "source": "carnet", "carte": CARTE, "statut": "echec"},
    ]


def test_v26_9_sans_reglages_ou_flux_coupe_aucune_ligne(F, carnet, dossier, tmp_path):
    reg = reglages_pour(tmp_path, carnet={"flux": False})
    c = pret(carnet, dossier, [f"{PY} -c pass"])
    F.fumer(c, base=dossier, reglages=reg, executer=Executant())
    F.fumer(c, base=dossier, executer=Executant())
    assert lignes_du_flux(reg) == []


# ---------------------------------------------------------------- V26-10, les sous-commandes


def poser(dossier: Path, carnet: dict) -> Path:
    fichier = dossier / f"{CARTE}.json"
    fichier.write_text(json.dumps(carnet, ensure_ascii=False), encoding="utf-8")
    return fichier


def test_v26_10_fumee_rend_0_puis_1(carnet, dossier, capsys):
    charger_v26("empire_harnais.carnet.fumee")
    bon = pret(carnet, dossier, [f"{PY} -c pass"])
    fichier = poser(dossier, bon)
    assert lancer(["carnet", "fumee", str(fichier)]) == 0
    assert capsys.readouterr().out.strip() == f"ok : {PY} -c pass"
    rate = pret(carnet, dossier, [f"{PY} -c " + shlex.quote("import sys; sys.exit(2)")])
    poser(dossier, rate)
    assert lancer(["carnet", "fumee", str(fichier)]) == 1
    assert "échec (code 2)" in capsys.readouterr().out


def test_v26_10_fumee_la_base_se_donne(carnet, dossier, tmp_path, capsys):
    charger_v26("empire_harnais.carnet.fumee")
    autre = tmp_path / "ailleurs"
    autre.mkdir()
    bon = pret(carnet, autre, [f"{PY} -c pass"])
    bon["resultats"] = []
    bon["faits"] = [f for f in bon["faits"] if f["marque"] == "rapporte"]
    fichier = poser(dossier, bon)
    assert lancer(["carnet", "fumee", str(fichier)]) == 1
    capsys.readouterr()
    assert lancer(["carnet", "fumee", str(fichier), "--base", str(autre)]) == 0


@pytest.mark.parametrize("sous", ["fumee", "rappel"])
def test_v26_10_un_fichier_illisible_rend_2(dossier, capsys, sous):
    charger_v26("empire_harnais.carnet.fumee")
    fichier = dossier / "casse.json"
    fichier.write_text("{pas du json", encoding="utf-8")
    assert lancer(["carnet", sous, str(fichier)]) == 2
    assert lancer(["carnet", sous, str(dossier / "absent.json")]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and "invalid choice" not in err


def test_v26_10_rappel(carnet, dossier, capsys):
    charger_v26("empire_harnais.carnet.compaction")
    fichier = poser(dossier, carnet)
    assert lancer(["carnet", "rappel", str(fichier)]) == 0
    sortie = capsys.readouterr().out
    assert sortie.startswith(
        f"Après compaction : relis la carte {CARTE} (kanban_show) et le carnet {fichier} avant toute action."
    )
    sans = copy.deepcopy(carnet)
    del sans["statut"]["prochaine_action"]
    poser(dossier, sans)
    assert lancer(["carnet", "rappel", str(fichier)]) == 1

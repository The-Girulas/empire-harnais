"""A1-15 et A1-16 : le comparateur chiffre par chiffre (R51) et la commande `empire orion`.

Spécification : `[source privée]` de la campagne. Les modules sont importés à
l'appel. La commande se juge par `cli.register` sur un analyseur de l'essai : `cli.py` du
harnais est un fichier partagé, que l'intégration branche.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json

import pytest

from . import montage_fin_a1 as M
from .test_fin_a1_sources import ecrire_couts, scene_flux, scene_tableau, table_prix


def scene_complete(tmp_path):
    scene_flux(tmp_path)
    scene_tableau(tmp_path)
    fichier = ecrire_couts(
        tmp_path, [{"ts": M.ts(30), "rate_per_h": 0.5, "or_real_today": 3}]
    )
    M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(M.ts(60)))
    M.ecrire_json(M.lieu_armurerie(tmp_path), M.catalogue_armurerie())
    M.registre_personnel(tmp_path, [{"cas": "c1"}, {"cas": "c2"}, {"cas": "c3"}])
    return M.reglages(
        tmp_path, {"prix": table_prix(tmp_path), "couts": {"fichier": fichier}}
    )


def comparer(inst, reg):
    return M.module("comparer").comparer(inst, reg)


# ---------------------------------------------------------------- A1-15


def test_a1_15_un_instantane_frais_sans_ecart(tmp_path):
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    assert all(s["statut"] != "coupee" for s in inst["sources"].values())
    assert comparer(inst, reg) == []


def test_a1_15_un_chiffre_change_un_ecart(tmp_path):
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    faux = copy.deepcopy(inst)
    faux["sources"]["flux"]["valeur"]["evenements"] += 1
    assert comparer(faux, reg) == [
        {"source": "flux", "chemin": "evenements", "affiche": 8, "attendu": 7}
    ]


def test_a1_15_un_chiffre_imbrique(tmp_path):
    reg = scene_complete(tmp_path)
    faux = copy.deepcopy(M.instant(reg))
    faux["sources"]["flux"]["valeur"]["par_profil"]["p1"]["cout_usd"] = 0.3
    ecarts = comparer(faux, reg)
    assert len(ecarts) == 1
    e = ecarts[0]
    assert (e["source"], e["chemin"], e["affiche"]) == (
        "flux",
        "par_profil.p1.cout_usd",
        0.3,
    )
    assert e["attendu"] == pytest.approx(0.257, abs=1e-9)


def test_a1_15_un_chiffre_manquant(tmp_path):
    reg = scene_complete(tmp_path)
    faux = copy.deepcopy(M.instant(reg))
    del faux["sources"]["tableau:default"]["valeur"]["par_statut"]["done"]
    faux["sources"]["armurerie"]["valeur"]["par_type"]["arme_fantome"] = 2
    assert sorted(comparer(faux, reg), key=lambda e: e["source"]) == [
        {"source": "armurerie", "chemin": "par_type.arme_fantome", "affiche": 2,
         "attendu": None},
        {"source": "tableau:default", "chemin": "par_statut.done", "affiche": None,
         "attendu": 1},
    ]  # fmt: skip


def test_a1_15_les_couts_et_le_personnel_compares(tmp_path):
    reg = scene_complete(tmp_path)
    faux = copy.deepcopy(M.instant(reg))
    faux["sources"]["couts"]["valeur"]["rate_per_h"] = 0.25
    faux["sources"]["personnel"]["valeur"]["fiches"] = 2
    faux["sources"]["pulse"]["valeur"]["par_categorie"]["launchagents"] = 4
    assert sorted(comparer(faux, reg), key=lambda e: e["source"]) == [
        {"source": "couts", "chemin": "rate_per_h", "affiche": 0.25, "attendu": 0.5},
        {"source": "personnel", "chemin": "fiches", "affiche": 2, "attendu": 3},
        {"source": "pulse", "chemin": "par_categorie.launchagents", "affiche": 4,
         "attendu": 3},
    ]  # fmt: skip


def test_a1_15_la_source_a_bouge_depuis_l_instantane(tmp_path):
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    M.ecrire_flux(tmp_path, M.JOUR, [{"ts": M.ts(2), "type": "outil", "source": "a"}])
    ecarts = comparer(inst, reg)
    assert {
        "source": "flux",
        "chemin": "evenements",
        "affiche": 7,
        "attendu": 8,
    } in ecarts
    assert {
        "source": "flux",
        "chemin": "par_type.outil",
        "affiche": 1,
        "attendu": 2,
    } in ecarts


def test_a1_15_une_source_masquee(tmp_path):
    reg = scene_complete(tmp_path)
    faux = copy.deepcopy(M.instant(reg))
    del faux["sources"]["pulse"]
    assert comparer(faux, reg) == [
        {"source": "pulse", "chemin": "statut", "affiche": None, "attendu": "lisible"}
    ]


def test_a1_15_coupee_dans_l_instantane_mais_lisible(tmp_path):
    reg = scene_complete(tmp_path)
    faux = copy.deepcopy(M.instant(reg))
    faux["sources"]["pulse"].update(statut="coupee", valeur=None, raison="dit coupée")
    assert comparer(faux, reg) == [
        {
            "source": "pulse",
            "chemin": "statut",
            "affiche": "coupee",
            "attendu": "lisible",
        }
    ]


def test_a1_15_lisible_dans_l_instantane_mais_coupee(tmp_path):
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    M.lieu_pulse(tmp_path).unlink()
    assert comparer(inst, reg) == [
        {"source": "pulse", "chemin": "statut", "affiche": "ok", "attendu": "coupee"}
    ]


def test_a1_15_coupee_des_deux_cotes_aucun_ecart(tmp_path):
    reg = scene_complete(tmp_path)
    M.lieu_armurerie(tmp_path).unlink()
    inst = M.instant(reg)
    assert inst["sources"]["armurerie"]["statut"] == "coupee"
    assert comparer(inst, reg) == []


def test_a1_15_sans_passer_par_les_lecteurs(tmp_path, monkeypatch):
    texte = (M.MODULE / "comparer.py").read_text(encoding="utf-8")
    for noeud in ast.walk(ast.parse(texte)):
        if isinstance(noeud, ast.ImportFrom):
            nom = noeud.module or ""
            if noeud.level >= 1 and nom in ("", "."):
                assert [a.name for a in noeud.names] == ["commun"], ast.unparse(noeud)
            elif noeud.level >= 1:
                assert nom == "commun", ast.unparse(noeud)
            elif nom.startswith("empire_harnais.orion"):
                assert nom in (
                    "empire_harnais.orion.commun",
                    "empire_harnais.orion",
                ), nom
                if nom == "empire_harnais.orion":
                    assert [a.name for a in noeud.names] == ["commun"]
        if isinstance(noeud, ast.Import):
            for a in noeud.names:
                if a.name.startswith("empire_harnais.orion"):
                    assert a.name == "empire_harnais.orion.commun", a.name
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    sources = M.module("sources")

    def interdit(*a, **k):
        raise AssertionError("le comparateur passe par sources.py")

    for nom in dir(sources):
        if callable(getattr(sources, nom)) and not nom.startswith("__"):
            obj = getattr(sources, nom)
            if getattr(obj, "__module__", None) == sources.__name__:
                monkeypatch.setattr(sources, nom, interdit)
    assert comparer(inst, reg) == []


# ---------------------------------------------------------------- A1-16


def lancer(argv, reg, monkeypatch):
    vus = []

    def reglages(chemin=None):
        vus.append(chemin)
        return reg

    monkeypatch.setattr(M.module("api"), "reglages", reglages)
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    M.module("cli").register(sub)
    args = parser.parse_args(argv)
    return int(args.func(args) or 0), vus


def test_a1_16_instantane_sur_la_sortie(tmp_path, monkeypatch, capsys):
    reg = scene_complete(tmp_path)
    code, vus = lancer(
        ["orion", "instantane", "--config", "/x/empire.yaml"], reg, monkeypatch
    )
    doc = json.loads(capsys.readouterr().out)
    assert code == 0
    assert vus == ["/x/empire.yaml"]
    assert doc["format"] == 1
    assert doc["sources"]["tableau:default"]["valeur"]["cartes"] == 6


def test_a1_16_instantane_une_source_coupee_rend_1(tmp_path, monkeypatch, capsys):
    reg = scene_complete(tmp_path)
    M.lieu_pulse(tmp_path).unlink()
    sortie = tmp_path / "inst.json"
    code, _ = lancer(
        ["orion", "instantane", "--sortie", str(sortie)], reg, monkeypatch
    )
    assert code == 1
    doc = json.loads(sortie.read_text(encoding="utf-8"))
    assert doc["sources"]["pulse"]["statut"] == "coupee"


def test_a1_16_comparer_les_codes(tmp_path, monkeypatch, capsys):
    reg = scene_complete(tmp_path)
    inst = M.instant(reg)
    bon = M.ecrire_json(tmp_path / "bon.json", inst)
    code, _ = lancer(
        ["orion", "comparer", "--instantane", str(bon)], reg, monkeypatch
    )
    sortie = capsys.readouterr().out
    assert code == 0
    assert sortie.splitlines()[0].startswith("aucun écart")

    faux = copy.deepcopy(inst)
    faux["sources"]["flux"]["valeur"]["evenements"] += 1
    mauvais = M.ecrire_json(tmp_path / "mauvais.json", faux)
    code, _ = lancer(
        ["orion", "comparer", "--instantane", str(mauvais)], reg, monkeypatch
    )
    lignes = capsys.readouterr().out.splitlines()
    assert code == 1
    assert any("flux" in x and "evenements" in x for x in lignes)

    code, _ = lancer(
        ["orion", "comparer", "--instantane", str(tmp_path / "absent.json")],
        reg,
        monkeypatch,
    )
    assert code == 2
    casse = tmp_path / "casse.json"
    casse.write_text("{ pas du json", encoding="utf-8")
    code, _ = lancer(
        ["orion", "comparer", "--instantane", str(casse)], reg, monkeypatch
    )
    assert code == 2

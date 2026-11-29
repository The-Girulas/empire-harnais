"""P1 · R93 : `controle-etape` refuse une Opération incomplète, accepte une Opération complète.

Spécification : `[source privée]` de la campagne, critères P1-1 à P1-5.
R93 (`[source privée]`) : « `controle-etape` refuse une carte de niveau Opération sans registre
de recette, carnet de marche, socle vert, critères gelés ou détecteur d'enlisement » ; preuve :
« cinq essais de refus, un par élément manquant, et une Opération complète acceptée ».

Chaque essai part d'une sortie complète (P1-2) et n'en retire qu'une trace : le refus ne tient
qu'à elle.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import (
    controler_fichier,
    outils_exiges,
    verifier_sortie,
)
from empire_harnais.patron.reglages import defauts

from .exemples import REGLAGES, copie, ecrire_md

# Les cinq éléments de R93 et leurs étapes (spec, décision 1).
ELEMENTS = {
    "registre_recette": (7, 11),
    "gel_critere": (8, 9),
    "carnet_de_marche": (9,),
    "socle_vert": (9,),
    "enlisement_budgets_releve": (9,),
}

# Chaque couple (élément, étape) : un refus par élément, à chacune de ses étapes.
COUPLES = [(oid, n) for oid, etapes in ELEMENTS.items() for n in etapes]

# Les étapes d'une Opération complète qui portent les éléments.
ETAPES = (7, 8, 9, 11)

# Une matrice des décisions valide (P1-6), exigée à l'étape 7 d'une Opération.
MATRICE = [
    {
        "decision": "prolonger l'essai",
        "decideur": "Monarque",
        "indicateur": "deux jours vides au journal",
        "heure_limite": "2026-11-28T18:00",
        "options": ["prolonger", "arreter"],
        "defaut": "arreter",
    },
    {
        "decision": "ouvrir un second lot",
        "decideur": "orchestrateur",
        "indicateur": "le premier lot fini avant le jalon",
        "heure_limite": "2026-11-30",
        "options": ["ouvrir", "attendre", "abandonner"],
        "defaut": "attendre",
    },
]


def operation(n: int, sorties: dict, niveau: str = "operation") -> dict:
    """La sortie valide de l'étape n, au niveau donné, avec les traces des éléments de son étape."""
    sortie = copie(sorties[n])
    sortie["niveau"] = niveau
    outils = dict(sortie.get("outils") or {})
    for oid, etapes in ELEMENTS.items():
        if n in etapes:
            outils[oid] = f"trace de {oid}"
    sortie["outils"] = outils
    if n == 7:
        sortie["matrice_decisions"] = copie(MATRICE)
    return sortie


def sans(sortie: dict, oid: str) -> dict:
    s = copie(sortie)
    del s["outils"][oid]
    return s


def absent(manques: list[str], oid: str) -> bool:
    return any(m.startswith(f"outil obligatoire absent : {oid}") for m in manques)


def reglages(**seuils: object) -> dict:
    return {**REGLAGES, "patron": {"outils_obligatoires_des": dict(seuils)}}


def lancer(*argv: str) -> int:
    """Le module seul, monté comme `cli.main` le monte (tests/patron/test_cli.py)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def _config(tmp_path: Path) -> str:
    chemin = tmp_path / "empire.yaml"
    chemin.write_text("patron: {}\n", encoding="utf-8")
    return str(chemin)


# ------------------------------------------------------------------ P1-2


@pytest.mark.parametrize("n", ETAPES)
def test_p1_2_operation_complete_acceptee(n, sorties, dossier):
    sortie = operation(n, sorties)
    assert verifier_sortie(n, sortie, reglages=REGLAGES, base=dossier) == []


@pytest.mark.parametrize("n", ETAPES)
def test_p1_2_operation_complete_acceptee_par_le_fichier(n, sorties, dossier):
    fichier = ecrire_md(dossier / f"etape-{n}.md", operation(n, sorties))
    assert controler_fichier(fichier, reglages=REGLAGES).manques == []


@pytest.mark.parametrize("n", (7, 9))
def test_p1_2_operation_complete_acceptee_par_la_commande(
    n, sorties, dossier, tmp_path, capsys
):
    fichier = ecrire_md(dossier / f"etape-{n}.md", operation(n, sorties))
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(tmp_path / "journal.jsonl"),
        "--config",
        _config(tmp_path),
    )
    sortie = capsys.readouterr().out
    assert code == 0, sortie


# ------------------------------------------------------------------ P1-1


@pytest.mark.parametrize("niveau", ["operation", "campagne"])
@pytest.mark.parametrize(("oid", "n"), COUPLES)
def test_p1_1_refus_sans_un_element(oid, n, niveau, sorties, dossier):
    sortie = sans(operation(n, sorties, niveau), oid)
    manques = verifier_sortie(n, sortie, reglages=REGLAGES, base=dossier)
    assert absent(manques, oid), manques


@pytest.mark.parametrize(("oid", "n"), COUPLES)
def test_p1_1_refus_par_le_fichier(oid, n, sorties, dossier):
    fichier = ecrire_md(dossier / f"etape-{n}.md", sans(operation(n, sorties), oid))
    resultat = controler_fichier(fichier, reglages=REGLAGES)
    assert absent(resultat.manques, oid), resultat.manques
    assert oid in resultat.outils_exiges


@pytest.mark.parametrize(
    ("oid", "n"),
    [
        ("registre_recette", 7),
        ("gel_critere", 9),
        ("carnet_de_marche", 9),
        ("socle_vert", 9),
        ("enlisement_budgets_releve", 9),
    ],
)
def test_p1_1_refus_par_la_commande(oid, n, sorties, dossier, tmp_path, capsys):
    fichier = ecrire_md(dossier / f"etape-{n}.md", sans(operation(n, sorties), oid))
    journal = tmp_path / "journal.jsonl"
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(journal),
        "--config",
        _config(tmp_path),
    )
    sortie = capsys.readouterr().out
    assert code == 1, sortie
    assert f"outil obligatoire absent : {oid}" in sortie + journal.read_text(
        encoding="utf-8"
    )


# ------------------------------------------------------------------ P1-3


def test_p1_3_rien_de_plus_en_quete(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["niveau"] = "quete"
    outils = dict(sortie.get("outils") or {})
    for oid in (
        "registre_recette",
        "gel_critere",
        "socle_vert",
        "enlisement_budgets_releve",
    ):
        outils.pop(oid, None)
    sortie["outils"] = outils
    manques = verifier_sortie(9, sortie, reglages=REGLAGES, base=dossier)
    for oid in (
        "registre_recette",
        "gel_critere",
        "socle_vert",
        "enlisement_budgets_releve",
    ):
        assert not absent(manques, oid), manques


@pytest.mark.parametrize("niveau", ["quete", "operation"])
def test_p1_3_registre_au_long_cours(niveau, sorties):
    sortie = copie(sorties[7])
    sortie["niveau"] = niveau
    sortie["regimes"] = ["long_cours"]
    assert "registre_recette" in [o for o, _ in outils_exiges(7, sortie, REGLAGES)]


# ------------------------------------------------------------------ P1-4


def test_p1_4_socle_vert_dans_la_boite():
    outils = {o["id"]: o for o in contrats.charger()["outils"]}
    assert "socle_vert" in outils
    assert 9 in outils["socle_vert"]["etapes"]
    table = defauts()["patron"]["outils_obligatoires_des"]
    assert table["socle_vert"] == "operation"
    assert set(outils) == set(table)
    assert contrats.incoherences({}) == []


def test_p1_4_seuils_par_defaut():
    table = defauts()["patron"]["outils_obligatoires_des"]
    assert table["registre_recette"] == ["long_cours", "operation"]
    assert table["gel_critere"] == "operation"
    assert table["carnet_de_marche"] == "au_dela_eclair"
    assert table["enlisement_budgets_releve"] == "operation"


# ------------------------------------------------------------------ P1-5


@pytest.mark.parametrize(
    ("oid", "n", "franc", "laxe"),
    [
        ("registre_recette", 7, "operation", "operation_si_tranche"),
        ("gel_critere", 9, "operation", "operation_si_tranche"),
        ("socle_vert", 9, "operation", "au_besoin"),
    ],
)
def test_p1_5_seuil_a_deux_valeurs(oid, n, franc, laxe, sorties, dossier):
    sortie = sans(operation(n, sorties), oid)
    refus = verifier_sortie(n, sortie, reglages=reglages(**{oid: franc}), base=dossier)
    assert absent(refus, oid), refus
    accord = verifier_sortie(n, sortie, reglages=reglages(**{oid: laxe}), base=dossier)
    assert accord == [], accord

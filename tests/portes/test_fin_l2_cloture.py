"""Paquet L2 de la fin : la porte de clôture du long cours, socle et budget ensemble (R79, R81).

Critères : [source privée] du dépôt de la campagne, L2-12. Les réglages passent
par un dictionnaire, jamais par `charger()` ; les rapports du socle et le flux sont écrits sous
`tmp_path`. Le module s'importe dans chaque test : son absence rend chaque test rouge.
"""

from __future__ import annotations

import importlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.portes.refus import Refus

MOMENT = datetime(2026, 11, 18, 10, 15, 30, tzinfo=timezone.utc)
COMMUN = {"carte": "t_l2", "board": "default", "board_arg": None}


def lc():
    return importlib.import_module("empire_harnais.portes.longcours")


def reglages(tmp_path: Path, **long_cours) -> dict:
    return {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "flux": str(tmp_path / "flux"),
        },
        "long_cours": {
            "socle_instabilite_max": 0.01,
            "socle_rapports": str(tmp_path / "socle"),
            "socle_niveau_min": "operation",
            **long_cours,
        },
        "budget": {
            "avertissement": 0.9,
            "au_plafond": "rapport_partiel",
            "campagne": None,
            "facteur_exception": 2.0,
        },
        "hermes": {"constats": {"juge_fenetre_caracteres": 4000}},
    }


def corps(niveau: str = "operation", plafond=None) -> str:
    tete = f"---\npatron: {{etape: 7, niveau: {niveau}}}\n"
    if plafond is not None:
        tete += f"budget: {{plafond_usd: {plafond}}}\n"
    return tete + "---\nLe travail.\n"


def socle(reg, statuts: dict, *, jours: int = 0, acquis=()):
    controles = [{"nom": n, "statut": s} for n, s in statuts.items()]
    r = lc().rapport_socle(
        jalon="J4",
        controles=controles,
        acquis=list(acquis),
        maintenant=MOMENT + timedelta(days=jours),
        reglages=reg,
    )
    lc().ecrire_rapport_socle(r, reg)
    return r


def depense(tmp_path: Path, carte: str, cout: float) -> None:
    dossier = tmp_path / "flux"
    dossier.mkdir(parents=True, exist_ok=True)
    ligne = {
        "type": "appel_modele",
        "carte": carte,
        "cout_usd": cout,
        "source": "post_api_request",
    }
    with open(dossier / "2026-11-18.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne) + "\n")


def juger(
    reg, *, niveau="operation", plafond=None, arguments=None, outil="kanban_complete"
):
    return lc().juger_cloture(
        outil=outil,
        carte="t_l2",
        corps=corps(niveau, plafond),
        niveau=niveau,
        arguments=arguments
        if arguments is not None
        else {"summary": "Fait et vérifié."},
        reglages=reg,
        commun=COMMUN,
        etape=7,
    )


def porte(refus: list, nom: str) -> Refus:
    trouves = [r for r in refus if r.porte == nom]
    assert len(trouves) == 1, [r.porte for r in refus]
    return trouves[0]


def test_l2_12_socle_vert_et_budget_libre_laissent_clore(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    assert juger(reg) == []


def test_l2_12_l_essai_de_cloture_au_rouge_est_refuse(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    socle(reg, {"a": "vert", "regression_b": "rouge"}, jours=1)
    refus = juger(reg)
    r = porte(refus, "socle")
    assert isinstance(r, Refus)
    assert r.carte == "t_l2" and r.board == "default" and r.etape == 7
    assert "regression_b" in "\n".join(r.manques)


def test_l2_12_le_cliquet_se_juge_contre_le_rapport_precedent(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert", "controle_b": "vert"})
    # Le second rapport, écrit sans précédent, se dit vert : la porte retrouve le retiré.
    dernier = socle(reg, {"a": "vert"}, jours=1)
    assert dernier["vert"] is True
    r = porte(juger(reg), "socle")
    assert "controle_b" in "\n".join(r.manques)


def test_l2_12_un_socle_absent_retient_une_operation(tmp_path):
    r = porte(juger(reglages(tmp_path)), "socle")
    assert "socle vert absent" in "\n".join(r.manques)


def test_l2_12_un_rapport_illisible_retient_sans_lever(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    faux = tmp_path / "socle" / "socle-J4-20261119T000000Z.json"
    faux.write_text("{pas du json", encoding="utf-8")
    r = porte(juger(reg), "socle")
    assert faux.name in "\n".join(r.manques)


def test_l2_12_sous_le_seuil_du_socle_et_sans_plafond_rien_ne_retient(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "rouge"})
    assert juger(reg, niveau="quete") == []
    assert juger(reg, niveau="eclair") == []


def test_l2_12_au_plafond_une_cloture_finie_est_refusee(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    depense(tmp_path, "t_l2", 1.5)
    depense(tmp_path, "t_autre", 50.0)
    depense(tmp_path, "t_l2", 0.6)
    r = porte(juger(reg, plafond=2.0), "budget")
    assert r.carte == "t_l2" and r.etape == 7
    texte = "\n".join(r.manques).lower()
    assert "2.10" in texte and "2.00" in texte
    assert "rapport partiel" in texte


def test_l2_12_au_plafond_un_rapport_partiel_passe(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    depense(tmp_path, "t_l2", 2.5)
    marque = lc().MARQUE_PARTIEL
    arguments = {
        "summary": f"{marque}\nLacunes :\n- la clause 7 non relue",
        "metadata": {"rapport_partiel": True, "lacunes": ["la clause 7 non relue"]},
    }
    assert juger(reg, plafond=2.0, arguments=arguments) == []


def test_l2_12_sous_le_plafond_la_depense_d_une_autre_carte_ne_compte_pas(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    depense(tmp_path, "t_autre", 50.0)
    depense(tmp_path, "t_l2", 1.0)
    assert juger(reg, plafond=2.0) == []


def test_l2_12_socle_rouge_et_plafond_atteint_rendent_deux_refus(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "rouge"})
    depense(tmp_path, "t_l2", 3.0)
    refus = juger(reg, plafond=2.0)
    assert sorted(r.porte for r in refus) == ["budget", "socle"]


def test_l2_12_un_budget_hors_seuil_du_socle_retient_quand_meme(tmp_path):
    reg = reglages(tmp_path)
    depense(tmp_path, "t_l2", 3.0)
    refus = juger(reg, niveau="eclair", plafond=2.0)
    assert [r.porte for r in refus] == ["budget"]


def test_l2_12_un_flux_illisible_retient_sans_lever(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    dossier = tmp_path / "flux"
    dossier.mkdir()
    (dossier / "2026-11-18.jsonl").write_text("{pas du json\n", encoding="utf-8")
    r = porte(juger(reg, plafond=2.0), "budget")
    assert "2026-11-18.jsonl" in "\n".join(r.manques)


def test_l2_12_un_budget_de_carte_malforme_retient_sans_lever(tmp_path):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    refus = lc().juger_cloture(
        outil="kanban_complete",
        carte="t_l2",
        corps="---\npatron: {etape: 7, niveau: operation}\nbudget: {plafond_usd: -1}\n---\nTexte\n",
        niveau="operation",
        arguments={"summary": "Fait."},
        reglages=reg,
        commun=COMMUN,
        etape=7,
    )
    r = porte(refus, "budget")
    assert "plafond_usd" in "\n".join(r.manques)


def test_l2_12_le_commun_par_defaut_porte_la_carte(tmp_path):
    reg = reglages(tmp_path)
    refus = lc().juger_cloture(
        outil="kanban_complete",
        carte="t_seul",
        corps=corps(),
        niveau="operation",
        arguments={"summary": "Fait."},
        reglages=reg,
    )
    assert [r.carte for r in refus] == ["t_seul"]


@pytest.mark.parametrize("outil", ["kanban_comment", "kanban_block"])
def test_l2_12_hors_des_clotures_le_budget_ne_retient_pas(tmp_path, outil):
    reg = reglages(tmp_path)
    socle(reg, {"a": "vert"})
    depense(tmp_path, "t_l2", 3.0)
    assert [r.porte for r in juger(reg, plafond=2.0, outil=outil)] == []

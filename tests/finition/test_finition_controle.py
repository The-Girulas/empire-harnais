"""Paquet de finition, FIN-3 à FIN-5 : les entrées de V2-4 (`--releves` à l'entrée de la routine,
`trancher` à la porte P7, `rapport_harnais` au rapport de rejeu du banc).

Spécification : [source privée] ; celle de V2-4 :
[source privée] (« Branchements hors des fichiers du
soldat »). Tout est synthétique, sous `tmp_path` ; aucun Hermes n'est lancé.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from banc.test_j2_banc_controleur import IDENTITE_GIT, doctrine
from banc.test_j2_rejeu import jouer_un, monter, trois_sur_quatre
from banc.test_j2_rejeu import reglages as reglages_banc
from empire_harnais import config
from patron.exemples import sortie_10

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
EMPREINTE = re.compile(r"[0-9a-f]{40}")
REPRISE = "2026-11-19T01:00:00+01:00"


# ---------------------------------------------------------------- FIN-3, --releves


def _contexte(tmp_path: Path, dossier: str):
    from empire_harnais.lanceurs import commun, echantillonnage

    hermes = tmp_path / "hermes"
    reglages = config.fusionner(
        config.charger(EMPIRE),
        {"chemins": {"hermes": str(hermes)}, "releve": {"dossier": dossier}},
    )
    board = str(config.valeur(reglages, "boards.campagne"))
    base = echantillonnage.base_du_board(reglages, board)
    base.parent.mkdir(parents=True)
    base.write_bytes(b"")
    ctx = commun.Contexte(
        foyer=hermes, profil="default", reglages=reglages, etat=tmp_path / "etat"
    )
    return ctx, board


@pytest.mark.parametrize("forme", ["absolu", "tilde"])
def test_fin_3_l_entree_sans_argument_passe_le_dossier_des_releves(
    tmp_path, monkeypatch, forme
):
    from empire_harnais import controle
    from empire_harnais.lanceurs import echantillonnage

    maison = tmp_path / "maison"
    monkeypatch.setenv("HOME", str(maison))
    if forme == "absolu":
        dossier, attendu = str(tmp_path / "releves-a"), tmp_path / "releves-a"
    else:
        dossier, attendu = "~/releves-b", maison / "releves-b"
    (attendu / "forge").mkdir(parents=True)
    (attendu / "forge" / "etat.json").write_text(
        json.dumps({"reprise_le": REPRISE}), encoding="utf-8"
    )
    ctx, board = _contexte(tmp_path, dossier)
    vus = []

    def passage(args, reglages):
        vus.append(args)
        return {"lues": 0}, 0

    monkeypatch.setattr(echantillonnage.routine, "passage", passage)
    echantillonnage.passage(ctx, board)
    (args,) = vus
    assert getattr(args, "releves", None), "l'entrée ne passe pas --releves"
    assert Path(args.releves) == attendu
    assert controle.lire_releves(args.releves, ctx.reglages) == [
        {"profil": "forge", "reprise_le": REPRISE}
    ]


# ---------------------------------------------------------------- FIN-4, trancher à P7


@pytest.fixture(scope="module")
def reglages_p7() -> dict:
    return config.charger(EMPIRE)


def _p7(sortie: dict, reglages: dict, base: Path) -> list[str]:
    from empire_harnais.patron.controle_etape import verifier_sortie

    return verifier_sortie(10, sortie, reglages=reglages, base=base)


def _sortie(verdict: str = "accepte", rejeux: list | None = None) -> dict:
    s = copy.deepcopy(sortie_10())
    s["verdict"] = verdict
    s["preuves_rejouees"] = ["test -f"]
    if verdict == "refuse":
        s["constats"] = [
            {"constat": "titre flou", "gravite": "majeur", "preuve": "ligne 3"}
        ]
    if verdict == "bloque":
        s["raison_blocage"] = "le banc est en panne"
    s.pop("rejeux", None)
    if rejeux is not None:
        s["rejeux"] = rejeux
    return s


COMPLET = {"commande": "test  -f", "code": 0, "sortie": "rien à redire"}


def test_fin_4_accepte_qui_cite_une_commande_sans_rejeu_est_refuse(
    tmp_path, reglages_p7
):
    manques = _p7(_sortie("accepte"), reglages_p7, tmp_path)
    assert [m for m in manques if "test -f" in m], manques


def test_fin_4_accepte_sans_rejeu_complet_est_refuse(tmp_path, reglages_p7):
    rejeu = {"commande": "test -f", "sortie": "rien à redire"}
    manques = _p7(_sortie("accepte", [rejeu]), reglages_p7, tmp_path)
    assert [m for m in manques if "rejeu" in m.lower()], manques


def test_fin_4_refuse_qui_cite_une_commande_sans_rejeu_est_refuse(
    tmp_path, reglages_p7
):
    manques = _p7(_sortie("refuse"), reglages_p7, tmp_path)
    assert [m for m in manques if "test -f" in m], manques


def test_fin_4_un_rejeu_sans_commande_est_refuse(tmp_path, reglages_p7):
    rejeux = [{"code": 0, "sortie": "rien à redire"}, COMPLET]
    manques = _p7(_sortie("accepte", rejeux), reglages_p7, tmp_path)
    assert [m for m in manques if "rejeux[0]" in m], manques


@pytest.mark.parametrize("verdict", ["accepte", "refuse"])
def test_fin_4_chaque_commande_citee_rejouee_passe(tmp_path, reglages_p7, verdict):
    assert _p7(_sortie(verdict, [dict(COMPLET)]), reglages_p7, tmp_path) == []


def test_fin_4_un_verdict_bloque_n_est_pas_tranche(tmp_path, reglages_p7):
    assert _p7(_sortie("bloque"), reglages_p7, tmp_path) == []


# ---------------------------------------------------------------- FIN-5, le banc


@pytest.mark.parametrize(
    "juge, attendu", [(None, "non choisi"), ("meta/muse-ember", "meta/muse-ember")]
)
def test_fin_5_le_rapport_de_rejeu_porte_le_commit_et_le_juge(
    tmp_path, monkeypatch, juge, attendu
):
    from empire_harnais import controle

    for cle, valeur in IDENTITE_GIT.items():
        monkeypatch.setenv(cle, valeur)
    m = monter(tmp_path)
    regl = config.fusionner(reglages_banc(), {"modeles": {"controleur": juge}})
    rapport = jouer_un(
        m, doctrine(tmp_path / "v2", "v2"), trois_sur_quatre(m), regl=regl
    )
    assert "harnais" in rapport, "le rapport de rejeu ne porte pas rapport_harnais"
    assert rapport["harnais"] == controle.rapport_harnais(regl)
    assert rapport["harnais"]["modele_juge"] == attendu
    assert EMPREINTE.fullmatch(rapport["harnais"]["harnais_commit"])

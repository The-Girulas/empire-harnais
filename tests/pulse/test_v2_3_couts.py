"""V2-3, V23-7 à V23-11 : le coût par général, le Contrôleur, le dépassement, la carte et la
main courante.

Spécification : `[source privée]` du dépôt de la campagne. Le jeu de référence
est décrit en tête de `montage_v2_3.py`.
"""

from __future__ import annotations

import importlib
import re
from datetime import timedelta
from pathlib import Path

import pytest

from empire_harnais.crise import main_courante as crise_mc
from empire_harnais.flux.ecrire import IDENTIFIANT, ecrire

from . import montage_v2_3 as m


def couts():
    return importlib.import_module("empire_harnais.pulse.couts")


@pytest.fixture
def hermes(tmp_path: Path) -> Path:
    return m.arbre(tmp_path)


def reglages_(tmp_path: Path, hermes: Path, **pulse) -> dict:
    return m.reglages(tmp_path, hermes, **pulse)


def collecte_semaine(reglages: dict) -> dict:
    return couts().collecter(reglages, depuis=m.SEMAINE, jusqu_a=m.JUSQU_A)


def rapport_du_jour(reglages: dict) -> dict:
    return couts().agreger(
        collecte_semaine(reglages), m.EVENEMENTS, reglages,
        depuis=m.DEPUIS, jusqu_a=m.JUSQU_A,
    )  # fmt: skip


# ------------------------------------------------------------------ V23-7


def test_v23_7_juriste_sans_double_compte(tmp_path: Path, hermes: Path) -> None:
    r = rapport_du_jour(reglages_(tmp_path, hermes))
    j = r["generaux"]["juriste"]
    # 0,75 de la base, plus 0,02 hors session ; ni F1 (5,0), ni F3 (9,0), ni la veille.
    assert j["cout_usd"] == pytest.approx(0.77)
    assert j["sans_cout"] == 1
    assert j["principal_usd"] == pytest.approx(0.70)
    assert j["auxiliaire_usd"] == pytest.approx(0.05)
    assert j["hors_session_usd"] == pytest.approx(0.02)
    assert j["par_tache"] == {
        "principal": pytest.approx(0.70),
        "compression": pytest.approx(0.05),
    }
    assert j["appels"] == 9
    assert (j["tokens_entree"], j["tokens_sortie"]) == (1870, 369)
    assert j["modeles"] == [
        "meta/muse-ember",
        "x/aux-1",
        "x/modele-b",
        "x/modele-c",
        "x/modele-d",
    ]
    assert j["admissions"] == 2
    assert j["controleur"] is False


def test_v23_7_routines(tmp_path: Path, hermes: Path) -> None:
    j = rapport_du_jour(reglages_(tmp_path, hermes))["generaux"]["juriste"]
    assert j["routines"] == {
        "r1": {
            "tirs": 2,
            "tokens_entree": 150,
            "tokens_sortie": 25,
            "statuts": {"completed": 1, "failed": 1},
        }
    }


def test_v23_7_profils_et_total(tmp_path: Path, hermes: Path) -> None:
    r = rapport_du_jour(reglages_(tmp_path, hermes))
    assert set(r) >= {"depuis", "jusqu_a", "generaux", "total_usd"}
    assert set(r["generaux"]) == {"default", "juriste", m.CONTROLEUR}
    d = r["generaux"]["default"]
    assert (d["cout_usd"], d["sans_cout"], d["appels"]) == (0.0, 1, 1)
    assert r["generaux"][m.CONTROLEUR]["cout_usd"] == pytest.approx(0.20)
    assert r["total_usd"] == pytest.approx(0.97)
    assert r["depuis"] == "2026-11-20T00:00:00Z"
    assert r["jusqu_a"] == "2026-11-21T00:00:00Z"


def test_v23_7_profil_inconnu_et_profil_du_seul_flux(
    tmp_path: Path, hermes: Path
) -> None:
    reglages = reglages_(tmp_path, hermes)
    evenements = [
        m.evenement("2026-11-20T18:00:00+00:00", "appel_auxiliaire", "post_auxiliary_call",
                    statut="hors_session", cout_usd=0.5),
        m.evenement("2026-11-20T18:00:00+00:00", "appel_auxiliaire", "post_auxiliary_call",
                    profil="eclaireur", statut="hors_session", cout_usd=0.25),
    ]  # fmt: skip
    r = couts().agreger(
        collecte_semaine(reglages),
        evenements,
        reglages,
        depuis=m.DEPUIS,
        jusqu_a=m.JUSQU_A,
    )
    assert r["generaux"]["inconnu"]["cout_usd"] == pytest.approx(0.5)
    assert r["generaux"]["eclaireur"]["cout_usd"] == pytest.approx(0.25)


def test_v23_7_la_semaine(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(tmp_path, hermes)
    r = couts().agreger(
        collecte_semaine(reglages), m.EVENEMENTS, reglages,
        depuis=m.SEMAINE, jusqu_a=m.JUSQU_A,
    )  # fmt: skip
    assert r["generaux"]["juriste"]["cout_usd"] == pytest.approx(1.87)
    assert r["generaux"]["juriste"]["admissions"] == 3


# ------------------------------------------------------------------ V23-8


def test_v23_8_controleur_par_cle(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(tmp_path, hermes)
    r = rapport_du_jour(reglages)
    assert r["generaux"][m.CONTROLEUR]["controleur"] is True
    reglages["profils"]["controleur"] = "juriste"
    r = rapport_du_jour(reglages)
    assert r["generaux"][m.CONTROLEUR]["controleur"] is False
    assert r["generaux"]["juriste"]["controleur"] is True


def test_v23_8_cout_par_carte(tmp_path: Path, hermes: Path) -> None:
    cartes = couts().cout_par_carte(m.EVENEMENTS, reglages_(tmp_path, hermes))
    assert set(cartes) == {"t_1", "t_2"}
    assert cartes["t_1"]["execution_usd"] == pytest.approx(5.0)
    # F2 (0,07) et F11 (0,03) : la dépense du Contrôleur, jamais prise sur la carte.
    assert cartes["t_1"]["controle_usd"] == pytest.approx(0.10)
    assert cartes["t_1"]["sans_cout"] == 0
    assert cartes["t_2"] == {"execution_usd": 0.0, "controle_usd": 0.0, "sans_cout": 1}


def test_v23_8_plafond_du_controleur(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {m.CONTROLEUR: {"jour_usd": 0.1}}}
    )
    (d,) = couts().depassements(
        collecte_semaine(reglages), m.EVENEMENTS, reglages, jusqu_a=m.JUSQU_A
    )
    assert (d["profil"], d["periode"], d["controleur"]) == (m.CONTROLEUR, "jour", True)
    assert d["depense_usd"] == pytest.approx(0.20)


# ------------------------------------------------------------------ V23-9


def depassements_(reglages: dict) -> list:
    return couts().depassements(
        collecte_semaine(reglages), m.EVENEMENTS, reglages, jusqu_a=m.JUSQU_A
    )


def test_v23_9_sans_plafond_aucun(tmp_path: Path, hermes: Path) -> None:
    assert depassements_(reglages_(tmp_path, hermes)) == []


@pytest.mark.parametrize(("plafond", "attendu"), [(0.5, 1), (1.0, 0), (0.77, 0)])
def test_v23_9_plafond_deux_valeurs(
    tmp_path: Path, hermes: Path, plafond: float, attendu: int
) -> None:
    """0,77 dépensés : 0,5 est dépassé ; 1,0 non ; 0,77 non (le plafond est strict)."""
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": plafond}}}
    )
    assert len(depassements_(reglages)) == attendu


def test_v23_9_jour_et_semaine(tmp_path: Path, hermes: Path) -> None:
    plafonds = {"juriste": {"jour_usd": 0.5, "semaine_usd": 1.5}}
    reglages = reglages_(tmp_path, hermes, cout={"plafonds": plafonds})
    jour, semaine = depassements_(reglages)
    assert (jour["periode"], semaine["periode"]) == ("jour", "semaine")
    assert jour["depense_usd"] == pytest.approx(0.77)
    assert semaine["depense_usd"] == pytest.approx(1.87)
    assert (jour["depuis"], jour["jusqu_a"]) == (
        "2026-11-20T00:00:00Z",
        "2026-11-21T00:00:00Z",
    )
    assert semaine["depuis"] == "2026-11-14T00:00:00Z"
    assert (jour["plafond_usd"], semaine["plafond_usd"]) == (0.5, 1.5)
    reglages["pulse"]["cout"]["plafonds"]["juriste"]["semaine_usd"] = 2.0
    assert [d["periode"] for d in depassements_(reglages)] == ["jour"]


def test_v23_9_preuve(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    (d,) = depassements_(reglages)
    dossier = m.dossier_profil(hermes, "juriste")
    assert d["preuve"]["sources"] == {
        "state.db": m.sha256(dossier / "state.db"),
        "cron/executions.db": m.sha256(dossier / "cron" / "executions.db"),
        "cron/usage_audit.jsonl": m.sha256(dossier / "cron" / "usage_audit.jsonl"),
    }
    assert d["preuve"]["sessions"] == [
        {"session": "s-j2", "cout_usd": pytest.approx(0.40)},
        {"session": "s-j1", "cout_usd": pytest.approx(0.35)},
        {"session": "s-j4", "cout_usd": 0.0},
    ]
    assert d["preuve"]["hors_session_usd"] == pytest.approx(0.02)
    assert d["preuve"]["sans_cout"] == 1


@pytest.mark.parametrize(
    ("maximum", "sessions"), [(1, ["s-j2"]), (2, ["s-j2", "s-j1"])]
)
def test_v23_9_preuve_sessions_max(
    tmp_path: Path, hermes: Path, maximum: int, sessions: list
) -> None:
    cout = {"plafonds": {"juriste": {"jour_usd": 0.5}}, "preuve_sessions_max": maximum}
    (d,) = depassements_(reglages_(tmp_path, hermes, cout=cout))
    assert [x["session"] for x in d["preuve"]["sessions"]] == sessions


def test_v23_9_tri(tmp_path: Path, hermes: Path) -> None:
    plafonds = {
        "juriste": {"jour_usd": 0.5, "semaine_usd": 1.0},
        m.CONTROLEUR: {"jour_usd": 0.1},
    }
    tous = depassements_(reglages_(tmp_path, hermes, cout={"plafonds": plafonds}))
    assert [(d["profil"], d["periode"]) for d in tous] == [
        ("juriste", "jour"), ("juriste", "semaine"), (m.CONTROLEUR, "jour"),
    ]  # fmt: skip


# ------------------------------------------------------------------ V23-10


def un_depassement(tmp_path: Path, hermes: Path, **pulse) -> tuple[dict, dict]:
    cout = {"plafonds": {"juriste": {"jour_usd": 0.5}}, **pulse.pop("cout", {})}
    reglages = reglages_(tmp_path, hermes, cout=cout, **pulse)
    (d,) = depassements_(reglages)
    return d, reglages


def test_v23_10_carte_orchestrateur(tmp_path: Path, hermes: Path) -> None:
    d, reglages = un_depassement(tmp_path, hermes)
    carte = couts().carte_depassement(d, reglages)
    assert set(carte) == {"profil", "titre", "corps", "cle"}
    assert carte["profil"] == m.ORCHESTRATEUR
    reglages["profils"]["orchestrateur"] = "autre-chef"
    assert couts().carte_depassement(d, reglages)["profil"] == "autre-chef"


def test_v23_10_titre_corps_cle(tmp_path: Path, hermes: Path) -> None:
    d, reglages = un_depassement(tmp_path, hermes)
    carte = couts().carte_depassement(d, reglages)
    assert carte["titre"] == "Pulse · dépassement · juriste · jour"
    lignes = carte["corps"].splitlines()
    assert "Dépense : 0.7700 USD" in lignes
    assert "Plafond : 0.5000 USD" in lignes
    assert "Fenêtre : 2026-11-20T00:00:00Z à 2026-11-21T00:00:00Z" in lignes
    dossier = m.dossier_profil(hermes, "juriste")
    assert f"state.db sha256:{m.sha256(dossier / 'state.db')}" in lignes
    assert "s-j2 : 0.4000 USD" in lignes
    assert "s-j1 : 0.3500 USD" in lignes
    assert "Pulse signale seulement : aucun réglage n'a changé." in lignes
    assert "Budget propre du Contrôleur, hors des cartes contrôlées." not in lignes
    assert carte["cle"] == "pulse-cout-juriste-jour-20261121"
    assert IDENTIFIANT.fullmatch(carte["cle"])


def test_v23_10_carte_du_controleur(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {m.CONTROLEUR: {"jour_usd": 0.1}}}
    )
    (d,) = depassements_(reglages)
    carte = couts().carte_depassement(d, reglages)
    assert carte["profil"] == m.ORCHESTRATEUR
    assert (
        "Budget propre du Contrôleur, hors des cartes contrôlées."
        in carte["corps"].splitlines()
    )


def test_v23_10_cle_stable_et_distincte(tmp_path: Path, hermes: Path) -> None:
    d, reglages = un_depassement(tmp_path, hermes)
    une = couts().carte_depassement(d, reglages)["cle"]
    assert couts().carte_depassement(dict(d), reglages)["cle"] == une
    autre = {**d, "profil": "poste"}
    assert couts().carte_depassement(autre, reglages)["cle"] != une
    semaine = {**d, "periode": "semaine"}
    assert couts().carte_depassement(semaine, reglages)["cle"] != une


def test_v23_10_argv_exact(tmp_path: Path, hermes: Path) -> None:
    d, reglages = un_depassement(tmp_path, hermes)
    reglages["commandes"]["hermes"] = ["/usr/bin/env", "HERMES_X=1", "hermes"]
    carte = couts().carte_depassement(d, reglages)
    assert couts().argv_carte(carte, reglages) == [
        "/usr/bin/env", "HERMES_X=1", "hermes",
        "-p", m.ORCHESTRATEUR, "kanban",
        "create", carte["titre"],
        "--body", carte["corps"],
        "--assignee", m.ORCHESTRATEUR,
        "--idempotency-key", carte["cle"],
        "--created-by", "pulse",
    ]  # fmt: skip


def test_v23_10_argv_board(tmp_path: Path, hermes: Path) -> None:
    d, reglages = un_depassement(tmp_path, hermes, cout={"board": "veille-couts"})
    carte = couts().carte_depassement(d, reglages)
    argv = couts().argv_carte(carte, reglages)
    assert argv[:6] == [
        "hermes",
        "-p",
        m.ORCHESTRATEUR,
        "kanban",
        "--board",
        "veille-couts",
    ]
    assert argv[6:8] == ["create", carte["titre"]]


def test_v23_10_signale_seulement(tmp_path: Path, hermes: Path) -> None:
    avant = m.fichiers(hermes)
    d, reglages = un_depassement(tmp_path, hermes)
    carte = couts().carte_depassement(d, reglages)
    couts().argv_carte(carte, reglages)
    assert m.fichiers(hermes) == avant


# ------------------------------------------------------------------ V23-11


def test_v23_11_evenements_cout(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    rapport = rapport_du_jour(reglages)
    evs = couts().evenements_cout(rapport, depassements_(reglages))
    par = {e["profil"]: e for e in evs}
    assert set(par) == {"default", "juriste", m.CONTROLEUR}
    j = par["juriste"]
    assert (j["type"], j["statut"], j["source"]) == ("cout", "depassement", "pulse")
    assert j["cout_usd"] == pytest.approx(0.77)
    assert (j["tokens_entree"], j["tokens_sortie"]) == (1870, 369)
    assert par[m.CONTROLEUR]["statut"] == "releve"
    for e in evs:
        ecrire(e, reglages)


def test_v23_11_dans_la_main_courante(tmp_path: Path, hermes: Path) -> None:
    reglages = reglages_(
        tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": 0.5}}}
    )
    for e in couts().evenements_cout(
        rapport_du_jour(reglages), depassements_(reglages)
    ):
        ecrire(e, reglages)
    fin = m.JUSQU_A + timedelta(hours=1)
    lignes = crise_mc.produire(debut=m.DEPUIS, fin=fin, reglages=reglages)
    assert any(re.search(r"\| juriste \| cout \| depassement \|", x) for x in lignes)
    assert any(re.search(rf"\| {m.CONTROLEUR} \| cout \| releve \|", x) for x in lignes)
    rendu = couts().main_courante(reglages, debut=m.DEPUIS, fin=fin)
    assert "2026-11-21T00:00:00Z | juriste | cout | depassement | 0.7700 USD" in rendu
    assert (
        f"2026-11-21T00:00:00Z | {m.CONTROLEUR} | cout | releve | 0.2000 USD" in rendu
    )
    assert rendu == sorted(rendu)
    assert couts().main_courante(reglages, debut=m.DEPUIS, fin=m.JUSQU_A) == []

"""Paquet V2-7, V27-1 à V27-3, V27-13 (comportement) et V27-15 : l'envergure comptée, un seul
chef, le recrutement refusé au-delà de `organisation.envergure_max`, lecture seule.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). EX-209, EX-300 (un seul chef),
N01 (le profil par défaut se lit par `profils.orchestrateur`).

Le module s'importe dans les tests, jamais en tête : tant qu'il manque, chaque test échoue seul.
Les réglages arrivent en dictionnaire ; les profils portent des noms d'essai.
"""

from __future__ import annotations

import copy
import importlib
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

ORCH = "chef-essai"
JUGE = "juge-essai"
SIX = ("poste", "chasseur", "juriste", "forge", "tresorier", "eclaireur")


@pytest.fixture(autouse=True)
def _isole(monkeypatch, tmp_path):
    """Ni empire.yaml réel, ni dossier personnel réel."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def org():
    return importlib.import_module("empire_harnais.organisation")


def reglages(generaux=None, orchestrateur=ORCH, controleur=JUGE, envergure_max=7):
    profils = {"suffixe_essai": "-essai"}
    if orchestrateur is not None:
        profils["orchestrateur"] = orchestrateur
    if controleur is not None:
        profils["controleur"] = controleur
    r = {
        "profils": profils,
        "generaux": copy.deepcopy(generaux) if generaux is not None else {},
    }
    if envergure_max is not None:
        r["organisation"] = {"envergure_max": envergure_max}
    return r


def six():
    return {g: {} for g in SIX}


# ---------------------------------------------------------------- V27-1 : l'envergure


def test_v27_1_les_generaux_et_le_controleur_sous_l_orchestrateur():
    r = reglages({"poste": {}, "chasseur": {}})
    assert org().envergure(r) == {ORCH: ["chasseur", JUGE, "poste"]}


def test_v27_1_le_controleur_deja_general_compte_une_fois():
    r = reglages({"poste": {}, JUGE: {}})
    assert org().envergure(r) == {ORCH: [JUGE, "poste"]}


def test_v27_1_le_controleur_absent_ou_orchestrateur_ne_compte_pas():
    assert org().envergure(reglages({"poste": {}}, controleur=None)) == {
        ORCH: ["poste"]
    }
    assert org().envergure(reglages({"poste": {}}, controleur=ORCH)) == {
        ORCH: ["poste"]
    }


def test_v27_1_l_orchestrateur_figure_toujours_meme_sans_subordonne():
    assert org().envergure(reglages({}, controleur=None)) == {ORCH: []}


def test_v27_1_sans_cle_l_orchestrateur_vient_du_socle():
    from empire_harnais import config

    socle = config.du_socle("profils.orchestrateur")
    r = reglages({"poste": {}}, orchestrateur=None, controleur=None)
    assert org().envergure(r) == {socle: ["poste"]}


def test_v27_1_un_general_sous_un_autre_general():
    r = reglages({"forge": {}, "atelier": {"chef": "forge"}})
    assert org().envergure(r) == {ORCH: ["forge", JUGE], "forge": ["atelier"]}


@pytest.mark.parametrize("vide", [None, ""])
def test_v27_1_chef_nul_ou_vide_vaut_l_orchestrateur(vide):
    r = reglages({"forge": {}, "atelier": {"chef": vide}}, controleur=None)
    assert org().envergure(r) == {ORCH: ["atelier", "forge"]}


def test_v27_1_n01_l_orchestrateur_suit_sa_cle():
    """N01 : deux valeurs de `profils.orchestrateur`, deux chefs nommés."""
    for nom in ("default", ORCH):
        r = reglages({"poste": {}}, orchestrateur=nom, controleur=None)
        assert org().envergure(r) == {nom: ["poste"]}


# ---------------------------------------------------------------- V27-2 : un seul chef


def _motif_envergure(chef, n, borne):
    return (
        f"envergure : {chef} : {n} subordonnés directs, au-delà de {borne} ; "
        "un échelon intermédiaire"
    )


def test_v27_2_sept_sous_sept_tient():
    assert org().verifier_organisation(reglages(six(), envergure_max=7)) == []


def test_v27_2_essai_envergure_max_huit_sous_sept_et_sous_huit():
    """R39, `organisation.envergure_max` : huit subordonnés refusés sous 7, tenus sous 8."""
    gens = {**six(), "veilleur": {}}
    motifs = org().verifier_organisation(reglages(gens, envergure_max=7))
    assert motifs == [_motif_envergure(ORCH, 8, 7)]
    assert org().verifier_organisation(reglages(gens, envergure_max=8)) == []


def test_v27_2_l_echelon_intermediaire_decharge_l_orchestrateur():
    gens = {**six(), "veilleur": {"chef": "forge"}, "graveur": {"chef": "forge"}}
    r = reglages(gens, envergure_max=7)
    assert org().verifier_organisation(r) == []
    assert org().envergure(r)["forge"] == ["graveur", "veilleur"]


def test_v27_2_l_envergure_d_un_chef_intermediaire_est_bornee():
    gens = {"forge": {}, **{f"s{i}": {"chef": "forge"} for i in range(3)}}
    motifs = org().verifier_organisation(
        reglages(gens, controleur=None, envergure_max=2)
    )
    assert motifs == [_motif_envergure("forge", 3, 2)]


def test_v27_2_deux_chefs_refuses_et_non_comptes():
    r = reglages({"forge": {}, "atelier": {"chef": ["forge", ORCH]}}, controleur=None)
    assert "chef : atelier : deux chefs" in org().verifier_organisation(r)
    assert org().envergure(r) == {ORCH: ["forge"]}


@pytest.mark.parametrize("valeur", [5, {"nom": "forge"}, ["forge"], True])
def test_v27_2_chef_qui_n_est_pas_un_texte(valeur):
    r = reglages({"forge": {}, "atelier": {"chef": valeur}}, controleur=None)
    assert "chef : atelier : un nom de profil attendu" in (
        org().verifier_organisation(r)
    )


def test_v27_2_chef_inconnu():
    r = reglages({"forge": {}, "atelier": {"chef": "fantome"}}, controleur=None)
    assert "chef : atelier : chef inconnu fantome" in org().verifier_organisation(r)


def test_v27_2_boucle_entre_deux_generaux():
    r = reglages({"a": {"chef": "b"}, "b": {"chef": "a"}}, controleur=None)
    motifs = org().verifier_organisation(r)
    assert "chef : a : boucle" in motifs
    assert "chef : b : boucle" in motifs


def test_v27_2_un_general_chef_de_lui_meme_est_une_boucle():
    r = reglages({"a": {"chef": "a"}}, controleur=None)
    assert "chef : a : boucle" in org().verifier_organisation(r)


@pytest.mark.parametrize("valeur", ["sept", 0, True, None])
def test_v27_2_envergure_max_mal_formee_leve_refus(valeur):
    r = reglages(six())
    r["organisation"]["envergure_max"] = valeur
    with pytest.raises(org().Refus) as e:
        org().verifier_organisation(r)
    assert "organisation.envergure_max" in str(e.value)


def test_v27_2_sans_cle_le_defaut_vaut_sept():
    assert org().DEFAUTS["envergure_max"] == 7
    gens = {**six(), "veilleur": {}}
    motifs = org().verifier_organisation(reglages(gens, envergure_max=None))
    assert motifs == [_motif_envergure(ORCH, 8, 7)]


# ---------------------------------------------------------------- V27-3 : le recrutement


def test_v27_3_essai_le_huitieme_refuse_sous_sept_accepte_sous_huit():
    """R39, `organisation.envergure_max` : le même recrutement, deux valeurs."""
    motifs = org().recruter(reglages(six(), envergure_max=7), "veilleur")
    assert motifs == [
        f"envergure : {ORCH} : 8 subordonnés directs après veilleur, au-delà de 7 ; "
        "un échelon intermédiaire"
    ]
    assert org().recruter(reglages(six(), envergure_max=8), "veilleur") == []


def test_v27_3_sous_un_chef_intermediaire_le_recrutement_passe():
    assert org().recruter(reglages(six(), envergure_max=7), "veilleur", "forge") == []


@pytest.mark.parametrize("nom", ["poste", JUGE, ORCH])
def test_v27_3_un_profil_qui_existe_deja(nom):
    motifs = org().recruter(reglages(six(), envergure_max=9), nom)
    assert motifs == [f"recrutement : {nom} existe déjà"]


def test_v27_3_un_chef_inconnu():
    motifs = org().recruter(reglages(six(), envergure_max=9), "veilleur", "fantome")
    assert motifs == ["chef : chef inconnu fantome"]


def test_v27_3_n01_le_chef_par_defaut_suit_profils_orchestrateur():
    r = reglages(
        {"poste": {}}, orchestrateur="default", controleur=None, envergure_max=1
    )
    assert org().recruter(r, "veilleur") == [
        "envergure : default : 2 subordonnés directs après veilleur, au-delà de 1 ; "
        "un échelon intermédiaire"
    ]


# ---------------------------------------------------------------- V27-15 : lecture seule


def _instantane(racine: Path) -> dict[str, tuple]:
    etat = {}
    for dossier, _, noms in os.walk(racine):
        for nom in noms:
            p = Path(dossier) / nom
            s = p.stat()
            etat[str(p)] = (s.st_size, s.st_mtime_ns, p.read_bytes())
    return etat


def test_v27_15_aucun_processus_aucune_connexion_aucun_ecrit(tmp_path, monkeypatch):
    def interdit(*a, **k):
        raise AssertionError("sous-processus ou connexion interdits")

    monkeypatch.setattr(subprocess, "Popen", interdit)
    monkeypatch.setattr(subprocess, "run", interdit)
    monkeypatch.setattr(os, "system", interdit)
    monkeypatch.setattr(socket, "socket", interdit)
    o = org()
    depot = tmp_path / "depot"
    (depot / ".git").mkdir(parents=True)
    (depot / "a.py").write_text("x = 1\n", encoding="utf-8")
    flux = tmp_path / "flux"
    flux.mkdir()
    (flux / "2026-11-18.jsonl").write_text(
        '{"type": "coordination", "source": "marechale", "profil": "chef-essai", '
        '"carte": "t1", "etape": "impots", "statut": "main"}\n',
        encoding="utf-8",
    )
    ledger = tmp_path / "copie.jsonl"
    ledger.write_text(
        '{"id": "a1", "ts": "2026-11-17T10:00:00+00:00", "actor": "agent", '
        '"action": "patch", "skill": "s"}\n',
        encoding="utf-8",
    )
    avant = _instantane(tmp_path)
    r = reglages(six())
    r["chemins"] = {"flux": str(flux), "hermes": str(tmp_path / "maison" / ".hermes")}
    r["hermes"] = {"skills": {"external_dirs": [str(depot)], "create_dir": str(depot)}}
    o.envergure(r)
    o.verifier_organisation(r)
    o.recruter(r, "veilleur")
    evs = o.lire_coordinations(r)
    for p in o.propositions(evs, r):
        o.commande_carte(p, r)
    o.evenement_coordination("[domaine:impots]", "t2", ORCH, r)
    o.verifier_skills(r)
    from datetime import datetime, timezone

    o.relire_ledger(ledger, r, datetime(2026, 11, 18, tzinfo=timezone.utc))
    o.mesurer(depot, r)
    assert _instantane(tmp_path) == avant
    assert not any(
        m == "hermes_cli" or m.startswith("hermes_cli.") for m in sys.modules
    )

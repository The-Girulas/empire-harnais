"""V2-3, V23-1 à V23-4 : les trois sources de Hermes, lues par copie, et la collecte par profil.

Spécification : `[source privée]` du dépôt de la campagne. Le module du soldat,
`empire_harnais.pulse.couts`, s'importe dans chaque test : son absence rend chaque test rouge
pour sa cause, sans cacher les autres.
"""

from __future__ import annotations

import importlib
import json
import shutil
from pathlib import Path

import pytest

from empire_harnais.cartes.commun import ErreurUsage

from . import montage_v2_3 as m


def couts():
    return importlib.import_module("empire_harnais.pulse.couts")


CLES_USAGE = {
    "session", "modele", "fournisseur", "tache", "appels", "tokens_entree", "tokens_sortie",
    "tokens_cache_lu", "tokens_cache_ecrit", "tokens_raisonnement", "cout_usd", "statut_cout",
    "premier", "dernier",
}  # fmt: skip
CLES_EXECUTION = {
    "execution",
    "routine",
    "statut",
    "debut",
    "fin",
    "livraison",
    "en_erreur",
}
CLES_TIR = {
    "ts", "routine", "tir", "tokens_entree", "tokens_sortie", "tokens_total", "modele",
    "duree_ms", "silencieux", "en_erreur",
}  # fmt: skip


@pytest.fixture
def copies(tmp_path: Path) -> Path:
    """Les copies des fichiers du juriste, hors de chemins.hermes."""
    hermes = m.arbre(tmp_path)
    juriste = m.dossier_profil(hermes, "juriste")
    dossier = tmp_path / "copies"
    dossier.mkdir()
    shutil.copyfile(juriste / "state.db", dossier / "state.db")
    shutil.copyfile(juriste / "cron" / "executions.db", dossier / "executions.db")
    shutil.copyfile(
        juriste / "cron" / "usage_audit.jsonl", dossier / "usage_audit.jsonl"
    )
    return dossier


@pytest.fixture
def reglages(tmp_path: Path) -> dict:
    return m.reglages(tmp_path, tmp_path / "hermes")


# ------------------------------------------------------------------ V23-1


def test_v23_1_regle_du_cout_et_cles(copies: Path, reglages: dict) -> None:
    lignes = couts().lire_usage_modeles(copies / "state.db", reglages)
    assert all(set(x) == CLES_USAGE for x in lignes)
    par = {(x["session"], x["tache"]): x for x in lignes}
    assert len(lignes) == 6
    assert par[("s-j1", "principal")]["cout_usd"] == pytest.approx(0.30)
    assert par[("s-j1", "principal")]["statut_cout"] == "estime"
    # Fait 2 : l'auxiliaire en session a un statut nul et un montant estimé positif.
    assert par[("s-j1", "compression")]["cout_usd"] == pytest.approx(0.05)
    assert par[("s-j1", "compression")]["statut_cout"] == "estime"
    assert par[("s-j2", "principal")]["cout_usd"] == pytest.approx(0.40)
    assert par[("s-j2", "principal")]["statut_cout"] == "reel"
    assert par[("s-j3", "principal")]["cout_usd"] is None
    assert par[("s-j3", "principal")]["statut_cout"] == "inconnu"
    assert par[("s-j4", "principal")]["cout_usd"] == 0.0
    assert par[("s-j4", "principal")]["statut_cout"] == "inclus"
    j1 = par[("s-j1", "principal")]
    assert (j1["modele"], j1["fournisseur"], j1["appels"]) == (
        "meta/muse-ember",
        "openrouter",
        3,
    )
    assert (j1["tokens_entree"], j1["tokens_sortie"]) == (1000, 200)
    assert j1["premier"] == "2026-11-20T10:00:00Z"
    assert j1["dernier"] == "2026-11-20T10:05:00Z"


def test_v23_1_statut_nul_sans_montant_inconnu(tmp_path: Path, reglages: dict) -> None:
    ligne = ("s-x", "x/m", "f", "titre", 1, 5, 1, 0, 0, 0, 0.0, 0.0, None,
             "2026-11-20T14:00:00+00:00", "2026-11-20T14:01:00+00:00")  # fmt: skip
    base = m.base_state(tmp_path / "copies" / "state.db", (ligne,))
    (x,) = couts().lire_usage_modeles(base, reglages)
    assert x["cout_usd"] is None
    assert x["statut_cout"] == "inconnu"


def test_v23_1_tri_et_fenetre(copies: Path, reglages: dict) -> None:
    lignes = couts().lire_usage_modeles(
        copies / "state.db", reglages, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    cles = [(x["session"], x["modele"], x["tache"]) for x in lignes]
    assert cles == sorted(cles)
    assert "s-j5" not in {x["session"] for x in lignes}
    assert len(lignes) == 5


def test_v23_1_jamais_titre_ni_invite(copies: Path, reglages: dict) -> None:
    texte = json.dumps(couts().lire_usage_modeles(copies / "state.db", reglages))
    assert m.CANARI_TITRE not in texte
    assert m.CANARI_INVITE not in texte


def test_v23_1_refus_sous_hermes(tmp_path: Path, reglages: dict) -> None:
    hermes = m.arbre(tmp_path)
    with pytest.raises(ErreurUsage):
        couts().lire_usage_modeles(
            m.dossier_profil(hermes, "juriste") / "state.db", reglages
        )


def test_v23_1_base_absente_ou_sans_table(tmp_path: Path, reglages: dict) -> None:
    with pytest.raises(FileNotFoundError):
        couts().lire_usage_modeles(tmp_path / "absente.db", reglages)
    base = m.base_state(tmp_path / "copies" / "vieille.db", (), sans_table=True)
    with pytest.raises(ValueError, match="session_model_usage"):
        couts().lire_usage_modeles(base, reglages)


def test_v23_1_date_sans_fuseau(copies: Path, reglages: dict) -> None:
    with pytest.raises(ValueError):
        couts().lire_usage_modeles(
            copies / "state.db", reglages, depuis=m.DEPUIS.replace(tzinfo=None),
            jusqu_a=m.JUSQU_A,
        )  # fmt: skip


# ------------------------------------------------------------------ V23-2


def test_v23_2_executions(copies: Path, reglages: dict) -> None:
    lignes = couts().lire_executions(
        copies / "executions.db", reglages, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    assert all(set(x) == CLES_EXECUTION for x in lignes)
    assert [x["execution"] for x in lignes] == ["e-1", "e-2"]
    e1, e2 = lignes
    assert (e1["routine"], e1["statut"], e1["livraison"], e1["en_erreur"]) == (
        "r1", "completed", "delivered", False,
    )  # fmt: skip
    assert e1["debut"] == "2026-11-20T08:00:01Z"
    assert e1["fin"] == "2026-11-20T08:01:00Z"
    # Sans started_at, le début est claimed_at ; une livraison hors forme vaut None.
    assert e2["debut"] == "2026-11-20T09:00:00Z"
    assert (e2["statut"], e2["livraison"], e2["en_erreur"]) == ("failed", None, True)


def test_v23_2_jamais_le_texte_de_l_erreur(copies: Path, reglages: dict) -> None:
    texte = json.dumps(couts().lire_executions(copies / "executions.db", reglages))
    assert m.CANARI_ERREUR_EXEC not in texte


def test_v23_2_refus_sous_hermes(tmp_path: Path, reglages: dict) -> None:
    hermes = m.arbre(tmp_path)
    with pytest.raises(ErreurUsage):
        couts().lire_executions(
            m.dossier_profil(hermes, "juriste") / "cron" / "executions.db", reglages
        )


def test_v23_2_sans_table(tmp_path: Path, reglages: dict) -> None:
    base = m.base_state(tmp_path / "copies" / "executions.db", (), sans_table=True)
    with pytest.raises(ValueError, match="executions"):
        couts().lire_executions(base, reglages)


# ------------------------------------------------------------------ V23-3


def test_v23_3_tirs_et_illisibles(copies: Path, reglages: dict) -> None:
    lu = couts().lire_audit_cron(
        copies / "usage_audit.jsonl", reglages, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    assert set(lu) == {"tirs", "illisibles"}
    assert all(set(x) == CLES_TIR for x in lu["tirs"])
    assert [x["tir"] for x in lu["tirs"]] == ["f1", "f2"]
    f1, f2 = lu["tirs"]
    assert (f1["routine"], f1["tokens_entree"], f1["tokens_sortie"], f1["tokens_total"]) == (
        "r1", 100, 20, 120,
    )  # fmt: skip
    assert (f1["modele"], f1["duree_ms"], f1["silencieux"], f1["en_erreur"]) == (
        "meta/muse-ember", 1500, False, False,
    )  # fmt: skip
    assert (f2["silencieux"], f2["en_erreur"]) == (True, True)
    assert lu["illisibles"] == ["usage_audit.jsonl:3", "usage_audit.jsonl:4"]


def test_v23_3_jamais_cible_ni_erreur(copies: Path, reglages: dict) -> None:
    texte = json.dumps(couts().lire_audit_cron(copies / "usage_audit.jsonl", reglages))
    assert m.CANARI_CIBLE not in texte
    assert "CANARI-CIBLE" not in texte
    assert m.CANARI_ERREUR_AUDIT not in texte


def test_v23_3_refus_sous_hermes_et_absent(tmp_path: Path, reglages: dict) -> None:
    hermes = m.arbre(tmp_path)
    with pytest.raises(ErreurUsage):
        couts().lire_audit_cron(
            m.dossier_profil(hermes, "juriste") / "cron" / "usage_audit.jsonl", reglages
        )
    with pytest.raises(FileNotFoundError):
        couts().lire_audit_cron(tmp_path / "absent.jsonl", reglages)


# ------------------------------------------------------------------ V23-4


def test_v23_4_rien_ne_change_ni_ne_nait_sous_hermes(tmp_path: Path) -> None:
    """La base du juriste est en WAL, sans -shm : une lecture en place, même en mode=ro,
    ferait naître state.db-shm (cartes/commun.py:122-128)."""
    hermes = m.arbre(tmp_path, wal=True)
    avant = m.fichiers(hermes)
    assert "profiles/juriste/state.db-wal" in avant
    collecte = couts().collecter(
        m.reglages(tmp_path, hermes), depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    assert m.fichiers(hermes) == avant
    # Les lignes vivent dans le seul -wal : les lire prouve que le -wal a été recopié.
    sessions = {x["session"] for x in collecte["profils"]["juriste"]["usage"]}
    assert sessions == {"s-j1", "s-j2", "s-j3", "s-j4"}


def test_v23_4_forme_et_empreintes(tmp_path: Path) -> None:
    hermes = m.arbre(tmp_path)
    collecte = couts().collecter(
        m.reglages(tmp_path, hermes), depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    assert set(collecte["profils"]) == {"default", "juriste", m.CONTROLEUR}
    juriste = collecte["profils"]["juriste"]
    assert set(juriste) == {
        "usage",
        "executions",
        "tirs",
        "illisibles",
        "empreintes",
        "manques",
    }
    dossier = m.dossier_profil(hermes, "juriste")
    assert juriste["empreintes"] == {
        "state.db": m.sha256(dossier / "state.db"),
        "cron/executions.db": m.sha256(dossier / "cron" / "executions.db"),
        "cron/usage_audit.jsonl": m.sha256(dossier / "cron" / "usage_audit.jsonl"),
    }
    assert [x["execution"] for x in juriste["executions"]] == ["e-1", "e-2"]
    assert [x["tir"] for x in juriste["tirs"]] == ["f1", "f2"]
    assert juriste["illisibles"] == ["usage_audit.jsonl:3", "usage_audit.jsonl:4"]
    assert juriste["manques"] == []


def test_v23_4_manques_nommes_sans_taire_les_autres(tmp_path: Path) -> None:
    hermes = m.arbre(tmp_path)
    collecte = couts().collecter(
        m.reglages(tmp_path, hermes), depuis=m.DEPUIS, jusqu_a=m.JUSQU_A
    )
    defaut = collecte["profils"]["default"]
    assert defaut["usage"] == [] and defaut["empreintes"] == {}
    texte = " ".join(defaut["manques"])
    for nom in ("state.db", "cron/executions.db", "cron/usage_audit.jsonl"):
        assert nom in texte
    verif = collecte["profils"][m.CONTROLEUR]
    assert [x["session"] for x in verif["usage"]] == ["s-v1"]


def test_v23_4_source_retiree_non_lue(tmp_path: Path) -> None:
    hermes = m.arbre(tmp_path)
    sources = ["session_model_usage", "usage_audit"]
    collecte = couts().collecter(
        m.reglages(tmp_path, hermes, cout={"sources": sources}),
        depuis=m.DEPUIS,
        jusqu_a=m.JUSQU_A,
    )
    juriste = collecte["profils"]["juriste"]
    assert juriste["executions"] == []
    assert set(juriste["empreintes"]) == {"state.db", "cron/usage_audit.jsonl"}
    assert not any("executions" in x for x in juriste["manques"])


def test_v23_4_profils_voulus(tmp_path: Path) -> None:
    hermes = m.arbre(tmp_path)
    r = m.reglages(tmp_path, hermes)
    r["pulse"]["profils"] = ["juriste"]
    collecte = couts().collecter(r, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A)
    assert set(collecte["profils"]) == {"juriste"}

"""instancier-playbook --executer, contre une doublure de Hermes (aucune vraie carte)."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pytest

from empire_harnais.playbooks.executer import (
    EPINGLES_KANBAN,
    ErreurExecution,
    _meme_fichier,
    dossier_verrous,
    executer,
    verrou,
)
from empire_harnais.playbooks.instancier import Refus, planifier

from .conftest import PROFILS

DOUBLURE = Path(__file__).with_name("doublure_hermes.py")


@pytest.fixture
def hermes(tmp_path, monkeypatch):
    """Un lanceur `hermes` qui appelle la doublure ; rend (lanceur, fichier d'état)."""
    lanceur = tmp_path / "hermes"
    lanceur.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{DOUBLURE}" "$@"\n', encoding="utf-8"
    )
    lanceur.chmod(0o755)
    etat = tmp_path / "etat.json"
    monkeypatch.setenv("DOUBLURE_ETAT", str(etat))
    monkeypatch.delenv("DOUBLURE_ECHEC", raising=False)
    return lanceur, etat


@pytest.fixture
def verrous(tmp_path) -> Path:
    """Le dossier des verrous du test : rien n'est écrit dans le dossier temporaire du système."""
    return tmp_path / "verrous"


@pytest.fixture
def reglages(hermes, verrous) -> dict:
    lanceur, _ = hermes
    return {
        "commandes": {"hermes": [str(lanceur)]},
        "playbooks": {"dossier_verrous": str(verrous)},
    }


def plan(pb, reglages, instance="i1"):
    return planifier(
        pb,
        instance=instance,
        board="chantier",
        parametres={"periode": "T1"},
        profils=PROFILS,
        reglages=reglages,
    )


def cartes(etat: Path) -> list[dict]:
    return json.loads(etat.read_text(encoding="utf-8"))["chantier"]


def test_deux_executions_ne_creent_aucun_doublon(base, hermes, reglages):
    _, etat = hermes
    p = plan(base, reglages)
    premier = executer(p, reglages=reglages)
    second = executer(p, reglages=reglages)
    assert premier == second
    assert list(premier) == ["cadrage", "faire", "revue", "remise"]
    assert len(cartes(etat)) == 4


def test_une_autre_instance_cree_d_autres_cartes(base, hermes, reglages):
    _, etat = hermes
    executer(plan(base, reglages, "i1"), reglages=reglages)
    executer(plan(base, reglages, "i2"), reglages=reglages)
    assert len(cartes(etat)) == 8


def test_les_enfants_recoivent_les_vrais_identifiants_parents(base, hermes, reglages):
    _, etat = hermes
    ids = executer(plan(base, reglages), reglages=reglages)
    par_id = {t["id"]: t for t in cartes(etat)}
    assert par_id[ids["faire"]]["parents"] == [ids["cadrage"]]
    assert par_id[ids["remise"]]["parents"] == [ids["revue"]]
    assert par_id[ids["cadrage"]]["status"] == "ready"
    assert par_id[ids["faire"]]["status"] == "todo"
    assert par_id[ids["remise"]]["status"] == "blocked"


def test_un_echec_arrete_et_la_reprise_ne_double_rien(
    base, hermes, reglages, verrous, monkeypatch
):
    _, etat = hermes
    p = plan(base, reglages)
    monkeypatch.setenv("DOUBLURE_ECHEC", "essai · faire")
    with pytest.raises(ErreurExecution) as e:
        executer(p, reglages=reglages)
    assert e.value.carte == "faire"
    assert list(e.value.ids) == ["cadrage"]
    assert list(verrous.iterdir()) == []
    monkeypatch.delenv("DOUBLURE_ECHEC")
    ids = executer(p, reglages=reglages)
    assert ids["cadrage"] == e.value.ids["cadrage"]
    assert len(cartes(etat)) == 4


def test_une_instanciation_concurrente_est_refusee(base, hermes, reglages):
    _, etat = hermes
    p = plan(base, reglages)
    with verrou(p, reglages):
        with pytest.raises(Refus) as e:
            executer(p, reglages=reglages)
    assert e.value.manques == [
        "une instanciation de « essai » / « i1 » sur « chantier » tourne déjà"
    ]
    assert not etat.exists()


def test_le_verrou_vit_dans_son_dossier_et_disparait_en_sortie(base, reglages, verrous):
    p = plan(base, reglages)
    with verrou(p, reglages):
        assert [f.name for f in verrous.iterdir()] == [
            "empire-playbook-chantier-essai-i1.lock"
        ]
    assert list(verrous.iterdir()) == []
    executer(p, reglages=reglages)
    assert list(verrous.iterdir()) == []


def test_le_verrou_libere_permet_une_nouvelle_instanciation(base, reglages):
    p = plan(base, reglages)
    with verrou(p, reglages):
        pass
    with verrou(p, reglages):
        pass


def test_un_verrou_pris_sur_un_fichier_supprime_ne_compte_pas(tmp_path):
    # Le détenteur précédent supprime le fichier en sortie : qui l'avait ouvert avant
    # tient un verrou sur un fichier mort, et doit reprendre sur le nouveau.
    chemin = tmp_path / "v.lock"
    with open(chemin, "a", encoding="utf-8") as ancien:
        assert _meme_fichier(ancien, chemin)
        chemin.unlink()
        assert not _meme_fichier(ancien, chemin)
        chemin.touch()
        assert not _meme_fichier(ancien, chemin)


def test_sans_reglage_le_verrou_va_dans_le_dossier_temporaire():
    assert dossier_verrous(None) == Path(tempfile.gettempdir())
    assert dossier_verrous({"playbooks": {"dossier_verrous": "~/v"}}) == (
        Path.home() / "v"
    )


@pytest.mark.parametrize("variable", EPINGLES_KANBAN)
def test_dans_un_worker_kanban_executer_est_refuse(
    base, hermes, reglages, verrous, monkeypatch, variable
):
    # Hermes y ignorerait --board et écrirait dans le board du worker
    # (hermes_cli/kanban_db.py:551-553 ; agent/delegation_context.py:76-93).
    _, etat = hermes
    monkeypatch.setenv(variable, "t_x")
    with pytest.raises(Refus) as e:
        executer(plan(base, reglages), reglages=reglages)
    assert len(e.value.manques) == 1
    assert variable in e.value.manques[0]
    assert "« chantier »" in e.value.manques[0]
    assert not etat.exists()
    assert not verrous.exists() or list(verrous.iterdir()) == []


def test_une_epingle_vide_n_est_pas_une_epingle(base, hermes, reglages, monkeypatch):
    # Hermes ne lit une épingle que non vide (kanban_db.py:551 ; delegation_context.py:91-93).
    _, etat = hermes
    for variable in EPINGLES_KANBAN:
        monkeypatch.setenv(variable, "")
    executer(plan(base, reglages), reglages=reglages)
    assert len(cartes(etat)) == 4


def test_hermes_introuvable(base, tmp_path):
    reglages = {
        "commandes": {"hermes": [str(tmp_path / "absent")]},
        "playbooks": {"dossier_verrous": str(tmp_path / "verrous")},
    }
    with pytest.raises(ErreurExecution) as e:
        executer(plan(base, reglages), reglages=reglages)
    assert e.value.carte == "cadrage"
    assert dict(e.value.ids) == {}

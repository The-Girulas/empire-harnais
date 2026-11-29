"""Intégration de la vague 1 de J3, paquet C1 : la parade d'une mineure de sûreté, ajoutée par le
soldat de l'intégration. Les tests de l'auteur et du soldat de C1 restent tels quels.

Mineure 1 du Contrôleur de C1 ([source privée] de la campagne) : une
routine gardée qui livre à `origin`, quand son origine est une plateforme que le manifeste coupe,
partirait encore vers elle. Hermes envoie `origin` vers la plateforme d'origine de la routine
(cron/scheduler_delivery.py:610-617 de Hermes v0.22.5). Le refus est celui de C1-3 : code 1, une
ligne qui nomme la routine et la plateforme, rien d'écrit.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais.releve.procedure import preparer

from .donnees_c1 import fabrique as f

ROUTINE = "199b0e83a208"
COUPE = {"agent.max_turns": 60, "platforms.telegram.enabled": False}


@pytest.fixture
def racine(hermes: Path):
    f.poser_doublure(hermes)
    yield hermes
    f.remettre_droits(hermes)


@pytest.fixture
def reglages_c1(ecrire_config, racine):
    return f.reglages(ecrire_config, racine, modeles=None)


def _routine_d_origine(racine: Path, plateforme: str, **champs: str) -> None:
    """La routine du Juriste, née sur `plateforme` : `origin` la nomme, ses livraisons sont
    `champs`."""
    chemin = racine / "profiles" / "juriste" / "cron" / "jobs.json"
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    job = donnees["jobs"][0]
    job.update(champs)
    job["origin"] = {"platform": plateforme, "chat_id": f.ADMIN_FACTICE}
    chemin.write_text(
        json.dumps(donnees, indent=2, ensure_ascii=False), encoding="utf-8"
    )


@pytest.mark.parametrize(
    "champs,routine",
    [
        ({"deliver": "origin"}, {"id": ROUTINE, "decision": "garder"}),
        ({"deliver": "local", "failure_deliver": "origin"},
         {"id": ROUTINE, "decision": "garder"}),
        ({"deliver": "local,origin"}, {"id": ROUTINE, "decision": "garder"}),
        ({"deliver": "local"}, {"id": ROUTINE, "decision": "modifier",
                                "changements": {"deliver": "origin"}}),
    ],
    ids=["deliver", "failure-deliver", "parmi-d-autres", "modifiee-vers-origin"],
)  # fmt: skip
def test_une_routine_livree_a_origin_sur_la_plateforme_coupee_est_refusee(
    champs, routine, tmp_path, racine, reglages_c1
):
    _routine_d_origine(racine, "telegram", **champs)
    source = f.source_factice(tmp_path, "juriste", reglages_=COUPE, routines=[routine])
    r = preparer("juriste", source, reglages_c1, executer=True)
    texte = "\n".join(r.lignes)
    assert r.code == 1, r.lignes
    assert ROUTINE in texte and "telegram" in texte and "origin" in texte, r.lignes
    assert not (tmp_path / "releves" / "juriste").exists()


@pytest.mark.parametrize(
    "plateforme,routine",
    [
        ("discord", {"id": ROUTINE, "decision": "garder"}),
        ("telegram", {"id": ROUTINE, "decision": "pause"}),
    ],
    ids=["origine-non-coupee", "mise-en-pause"],
)
def test_garde_une_routine_d_origine_qui_ne_livre_pas_sur_la_plateforme_coupee_passe(
    plateforme, routine, tmp_path, racine, reglages_c1
):
    """Le refus ne s'étend pas : une origine sur une plateforme non coupée, ou une routine mise en
    pause, passent."""
    _routine_d_origine(racine, plateforme, deliver="origin")
    source = f.source_factice(tmp_path, "juriste", reglages_=COUPE, routines=[routine])
    r = preparer("juriste", source, reglages_c1)
    assert r.code == 0, r.lignes

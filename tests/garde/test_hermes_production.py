"""Les commandes `hermes kanban` qui visent un board de production sans assigner en clair.

Décision du pilote (reprise A4) : refuser `kanban --board <production> decompose|specify`
et `kanban boards rm|rename <board de production>`.

Faits de la v0.22.5 (`~/.hermes/hermes-agent`) :
- `specify` et `decompose` appellent le modèle auxiliaire (`call_llm`,
  `hermes_cli/kanban_specify.py:146-176`, appelé par `kanban_decompose.py:317-325`), et
  `decompose` choisit l'assigné des cartes promues (`kanban_decompose.py:184-190`,
  `224-227`) ; leurs options : `task_id`, `--all`, `--tenant`, `--author`, `--json`
  (`hermes_cli/kanban_parser.py:65-74`) ;
- `boards rm` a pour alias `remove` et `delete` (qui supprime sans archiver),
  `boards rename <slug> <nom>` change le nom affiché (`kanban_parser.py:111-120`,
  `hermes_cli/kanban_boards.py:94-109`, `142-148`) ; Hermes refuse seul de retirer
  `default` (`hermes_cli/kanban_db_boards.py:146-152`), pas un autre board de production ;
- un slug se lit en minuscules, sans espaces autour (`hermes_cli/kanban_db.py:373-386`) ;
- argparse n'accepte pas d'abréviation d'une sous-commande (essayé sur 3.11, 3.12, 3.14).
"""

from __future__ import annotations

import shlex

import pytest

from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


def codes(argv: str, reglages: dict) -> list[str]:
    reg = construire(reglages)
    verdict = verifier(actions_hermes(shlex.split(argv), reg, cwd="/tmp"), reg)
    return [m.code for m in verdict.motifs]


@pytest.mark.parametrize(
    "argv",
    [
        "kanban --board default decompose t_1",
        "kanban --board default decompose --all",
        "kanban --board=DEFAULT specify t_1 --author x",
        "kanban --bo default specify --all --tenant t",
        "-p juriste kanban --board default decompose t_1",
    ],
)
def test_decompose_et_specify_sur_la_production_sont_refuses(argv: str, reglages: dict):
    assert codes(argv, reglages) == ["board_production_modele"], argv


@pytest.mark.parametrize(
    "argv",
    [
        "kanban boards rm default",
        "kanban boards remove default --delete",
        "kanban boards delete Default",
        "kanban boards rename default 'Nouveau nom'",
        "kanban --board chantier boards rm default",
    ],
)
def test_retirer_ou_renommer_un_board_de_production_est_refuse(
    argv: str, reglages: dict
):
    assert codes(argv, reglages) == ["board_production_gestion"], argv


def test_un_board_de_production_regle_est_protege_aussi(reglages: dict):
    # Hermes ne protège que `default` ; le garde suit `boards.production`, la clé du socle
    # qu'il partage avec les playbooks (docs/INTERFACES.md, § 2).
    reglages = {**reglages, "boards": {"production": ["default", "prod"]}}
    assert codes("kanban boards rm prod", reglages) == ["board_production_gestion"]
    assert codes("kanban --board prod decompose t_1", reglages) == [
        "board_production_modele"
    ]


@pytest.mark.parametrize(
    "argv",
    [
        "kanban --board chantier decompose t_1",
        "kanban --board chantier specify --all",
        "kanban boards rm chantier",
        "kanban boards delete chantier",
        "kanban boards rename chantier 'Campagne'",
        "kanban boards create essai",
    ],
)
def test_les_memes_commandes_hors_production_sont_permises(argv: str, reglages: dict):
    assert codes(argv, reglages) == [], argv


def test_decompose_sans_board_nomme_reste_une_cible_implicite(reglages: dict):
    assert codes("kanban decompose t_1", reglages) == ["cible_implicite"]

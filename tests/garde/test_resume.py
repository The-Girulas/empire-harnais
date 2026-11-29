"""Le résumé d'un appel `hermes` : seulement des mots du vocabulaire relevé, sinon « ? ».

Le vocabulaire (`hermes_vocabulaire.py`) est comparé au relevé brut des aides de la
v0.22.5, enregistré dans `donnees/hermes_aides_v0.22.5.txt` (`hermes <commande> --help`,
section « positional arguments », le 28 octobre 2026).
"""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest

from empire_harnais.garde import hermes_vocabulaire as vocab
from empire_harnais.garde.hermes_argv import resume

RELEVE = Path(__file__).with_name("donnees") / "hermes_aides_v0.22.5.txt"


def releve() -> dict[str, frozenset[str]]:
    sortie = {}
    for ligne in RELEVE.read_text().splitlines():
        if ligne.startswith("#") or not ligne.strip():
            continue
        commande, actions = ligne.split("|")
        sortie[commande] = frozenset(a for a in actions.split(",") if a)
    return sortie


def test_le_vocabulaire_est_celui_du_releve():
    attendu = releve()
    boards = attendu.pop("kanban boards")
    assert vocab.ACTIONS_BOARDS == boards
    assert {c: a for c, a in vocab.ACTIONS.items() if c in attendu} == attendu
    # Les alias de premier niveau (`hermes --help`) : journey (learning, memory-graph),
    # desktop (gui).
    assert vocab.COMMANDES == set(attendu) | {"learning", "memory-graph", "gui"}


@pytest.mark.parametrize(
    "argv, attendu",
    [
        ('-p poste-essai chat -q "zorglub"', "hermes -p poste-essai chat ?"),
        ('-p poste-essai -z "zorglub"', "hermes -p poste-essai chat"),
        ("zorglub", "hermes ?"),
        ("-p juriste zorglub dit", "hermes -p juriste ?"),
        ("-p juriste cron create every_1m zorglub", "hermes -p juriste cron create"),
        ("-p juriste cron zorglub", "hermes -p juriste cron ?"),
        ("-p juriste send zorglub", "hermes -p juriste send ?"),
        ("kanban --board 'Zorglub dit' create t", "hermes kanban --board ? create"),
        ("kanban --board=Chantier create t", "hermes kanban --board chantier create"),
        ("kanban --board default zorglub", "hermes kanban --board default ?"),
        ("kanban boards rm zorglub", "hermes kanban boards rm"),
        ("kanban boards zorglub", "hermes kanban boards ?"),
        ("memory-graph list", "hermes memory-graph list"),
        ("journey list", "hermes journey list"),
        ("mcp add srv --args npx srv --profile poste-essai", "hermes mcp add"),
    ],
)
def test_le_resume_ne_garde_que_le_vocabulaire(argv: str, attendu: str):
    assert resume(shlex.split(argv)) == attendu

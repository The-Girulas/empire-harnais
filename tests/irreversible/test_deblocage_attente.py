"""La voie « schedule puis unblock » (R64, W3b ; manque 1 du second Contrôleur de W3).

Mesurée par le Contrôleur dans un Hermes isolé : sur une carte `needs_input`, `kanban_schedule`
et `hermes kanban schedule` passaient ; la carte devenait `scheduled` en gardant son `block_kind`
(hermes_cli/kanban_db.py:3876-3884 ne le touche pas), puis `kanban_unblock` la levait, car
`unblock_task` lève aussi `scheduled` (3589), et le crochet ne regardait que `blocked`.

Ce que ces tests tiennent :
- la mise en attente d'une carte qui attend le Monarque est refusée, par l'outil
  (`kanban_schedule`, tools/kanban_tools.py:852-870), le terminal (`hermes kanban schedule`,
  hermes_cli/kanban.py:1009-1017), le code (`schedule_task`) et HTTP (statut `scheduled`,
  plugins/kanban/dashboard/plugin_api.py:598) ;
- une carte déjà en attente dont la réserve du Monarque est ouverte (un `blocked` réservé que
  rien n'a levé depuis) attend toujours le Monarque : aucun agent ne la lève ;
- un `block_kind` réservé qui reste d'un go déjà donné par le Monarque ne réserve plus rien
  (Hermes le garde exprès, kanban_db.py:3581-3585) : l'orchestrateur relève une attente
  ordinaire ; le go, lui, ne revient pas (test_go.py) ;
- une carte née bloquée que l'agent classe sur place (block_task, kanban_db.py:3157-3171)
  reste réservée : le classement ne lève pas la réserve.
"""

from __future__ import annotations

import pytest

from . import kanban as kb
from .conftest import profil
from .test_deblocage import (  # noqa: F401  (la fixture `tableau` se partage par import)
    ATTEND,
    GO,
    MUR,
    NEE,
    URL,
    _evts,
    _passe,
    _refus,
    tableau,
)

EN_ATTENTE = (
    "t_5c4ed001"  # needs_input, puis mise en attente : la réserve reste ouverte
)
NEE_EN_ATTENTE = "t_5c4ed002"  # née bloquée (porte du Monarque), puis mise en attente
RECLASSEE = "t_5c4ed003"  # née bloquée, puis classée sur place `transient`
DONNEE = (
    "t_5c4ed004"  # needs_input levé par le Monarque, puis mise en attente ordinaire
)
COURANTE = "t_5c4ed005"  # une carte en cours : sa mise en attente est ordinaire


@pytest.fixture
def attentes(tableau):
    """Le Tableau de test_deblocage.py, plus des cartes passées par `scheduled`."""
    kb.tableau(
        tableau, EN_ATTENTE, _evts(kb.bloque("[go:message_agent] x"), kb.programme())
    )
    kb.tableau(
        tableau, NEE_EN_ATTENTE, _evts(kb.bloque_a_la_creation(), kb.programme())
    )
    kb.tableau(
        tableau,
        RECLASSEE,
        _evts(kb.bloque_a_la_creation(), kb.classe_sur_place("transient")),
    )
    kb.tableau(
        tableau,
        DONNEE,
        _evts(
            kb.bloque("[go:message_agent] x"), kb.debloque(), kb.programme("plus tard")
        ),
    )
    kb.tableau(tableau, COURANTE, [])
    return tableau


# ------------------------------------------------------------------ la mise en attente


@pytest.mark.parametrize("carte", [ATTEND, GO, NEE])
def test_l_outil_ne_met_pas_en_attente_une_carte_qui_attend_le_monarque(
    attentes, carte
):
    message = _refus("kanban_schedule", {"task_id": carte, "reason": "plus tard"})
    assert "Déblocage refusé" in message and carte in message


def test_l_outil_sans_carte_nommee_vise_celle_du_worker(attentes, monkeypatch):
    """Sans task_id, Hermes prend la carte du worker (tools/kanban_tools.py:189-228)."""
    monkeypatch.setenv("HERMES_KANBAN_TASK", ATTEND)
    assert ATTEND in _refus("kanban_schedule", {})


@pytest.mark.parametrize("carte", [MUR, COURANTE])
def test_l_outil_met_en_attente_une_carte_qui_n_attend_personne(attentes, carte):
    _passe("kanban_schedule", {"task_id": carte})


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("terminal", {"command": f"hermes kanban schedule {ATTEND}"}),
        ("terminal", {"command": f"hermes kanban schedule {ATTEND} plus tard"}),
        ("terminal", {"command": f'hermes kanban "sche"dule {ATTEND}'}),
        (
            "terminal",
            {"command": f"hermes -p default kanban --board default schedule {NEE}"},
        ),
        (
            "terminal",
            {
                "command": f'curl -X PATCH {URL}/{ATTEND} -d \'{{"status": "scheduled"}}\''
            },
        ),
        (
            "execute_code",
            {
                "code": (
                    "from hermes_cli import kanban_db, kanban_db_connect\n"
                    "with kanban_db_connect.connect_closing() as c:\n"
                    f"    kanban_db.schedule_task(c, '{ATTEND}')\n"
                )
            },
        ),
    ],
    ids=[
        "terminal",
        "terminal-raison",
        "terminal-guillemets",
        "terminal-nee",
        "http",
        "code",
    ],
)
def test_aucune_voie_ne_met_en_attente_une_carte_qui_attend_le_monarque(
    attentes, outil, args
):
    assert "Déblocage refusé" in _refus(outil, args)


@pytest.mark.parametrize(
    "commande",
    [f"hermes kanban schedule {MUR}", f"hermes kanban schedule {COURANTE} 'à 18 h'"],
)
def test_le_terminal_met_en_attente_une_carte_qui_n_attend_personne(attentes, commande):
    _passe("terminal", {"command": commande})


def test_une_mise_en_attente_sans_carte_en_clair_est_refusee_par_prudence(attentes):
    assert "prudence" in _refus(
        "terminal", {"command": 'hermes kanban schedule "$CARTE"'}
    )


# ------------------------------------------------------------------ la carte déjà en attente


@pytest.mark.parametrize("carte", [EN_ATTENTE, NEE_EN_ATTENTE, RECLASSEE])
@pytest.mark.parametrize(
    ("outil", "gabarit"),
    [
        ("kanban_unblock", None),
        ("terminal", "hermes kanban unblock {c}"),
        ("terminal", "hermes kanban promote {c}"),
        ("terminal", "curl -X PATCH " + URL + '/{c} -d \'{{"status": "ready"}}\''),
    ],
    ids=["outil", "terminal", "promote", "http"],
)
def test_une_carte_dont_la_reserve_est_ouverte_attend_toujours_le_monarque(
    attentes, carte, outil, gabarit
):
    args = (
        {"task_id": carte} if gabarit is None else {"command": gabarit.format(c=carte)}
    )
    message = _refus(outil, args)
    assert "Déblocage refusé" in message and carte in message


def test_une_attente_ordinaire_apres_un_go_donne_se_leve(attentes):
    """Le `block_kind` needs_input survit au déblocage du Monarque (kanban_db.py:3581-3585) ;
    la mise en attente qui suit n'est pas une demande : l'orchestrateur la relève."""
    _passe("kanban_unblock", {"task_id": DONNEE})
    _passe("terminal", {"command": f"hermes kanban unblock {DONNEE}"})
    _passe("kanban_unblock", {"task_id": COURANTE})


def test_la_reserve_d_une_carte_d_un_autre_board_en_attente(
    configure, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban" / "boards" / "chantier" / "kanban.db"
    kb.tableau(base, EN_ATTENTE, _evts(kb.bloque("Quel cabinet ?"), kb.programme()))
    commande = f"hermes kanban --board chantier unblock {EN_ATTENTE}"
    assert EN_ATTENTE in _refus("terminal", {"command": commande})

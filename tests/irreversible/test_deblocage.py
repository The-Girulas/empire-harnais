"""Aucun agent ne lève un `needs_input` (R64, W3) : ni par l'outil, ni par le terminal, ni par HTTP.

Seul le Monarque débloque une carte qui l'attend, depuis le Desktop ou son shell (aucun crochet
d'agent n'y tourne), ou un agent muni d'une autorisation du garde (`irreversible:deblocage`, ou
`irreversible:deblocage:<carte>`). Le manque du verdict de J1 : un orchestrateur hors worker qui
débloquait au terminal sa propre carte `needs_input` fabriquait le go (sources.py, limite écrite).

Les voies, relevées dans Hermes v0.22.5 :
- l'outil `kanban_unblock` (tools/kanban_tools.py:1260-1271) ;
- le terminal : `hermes kanban unblock <ids>` (hermes_cli/kanban.py:1020-1032 ; refusé par Hermes
  dans un worker seulement, 1021-1022) et `hermes kanban promote` (blocked -> ready,
  kanban_db.py:3485-3525) ; le code : `kanban_db.unblock_task`, `promote_task` ; la base
  elle-même (`UPDATE tasks` sur kanban.db) ;
- HTTP : `PATCH /api/plugins/kanban/tasks/<id>` (statut ready : `unblock_task`, todo ou triage :
  écriture directe ; plugins/kanban/dashboard/plugin_api.py:578-588, 692-716, 742-799) et
  `POST /api/plugins/kanban/tasks/bulk` (858-879), par curl, urllib ou execute_code.
"""

from __future__ import annotations

import os
import time

import pytest

from empire_harnais.irreversible import crochets

from . import kanban as kb
from .conftest import autoriser, charge, ecrire_empire, lignes_du_flux, profil

MAINTENANT = int(time.time())
LOIN = "2099-01-01T00:00:00+01:00"
AUTRE_UID = os.geteuid() + 1
ATTEND = "t_a77e0d01"  # needs_input sans marqueur : une question pour le Monarque
GO = "t_9000a001"  # needs_input avec le marqueur du go
MUR = "t_c0ffee01"  # capability : un mur, pas une question
NEE = "t_b0a7e001"  # née bloquée par un playbook : la porte du Monarque, sans type
URL = "http://127.0.0.1:9119/api/plugins/kanban/tasks"


def _evts(*sortes):
    return [(s, c, MAINTENANT - 100 + i) for i, (s, c) in enumerate(sortes)]


@pytest.fixture
def tableau(configure, racine, monkeypatch):
    """L'orchestrateur `default`, hors worker, devant un Tableau à quatre cartes bloquées."""
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban.db"
    kb.tableau(base, ATTEND, _evts(kb.bloque("Quel cabinet choisir ?")))
    kb.tableau(base, GO, _evts(kb.bloque("[go:depot_ats] déposer chez Y")))
    kb.tableau(base, MUR, _evts(kb.bloque("pas d'accès au disque", "capability")))
    kb.tableau(base, NEE, _evts(kb.bloque_a_la_creation()))
    return base


def _refus(outil: str, args: dict) -> str:
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert rendu is not None and rendu["action"] == "block", (outil, args)
    return rendu["message"]


def _passe(outil: str, args: dict) -> None:
    assert crochets.pre_tool_call(**charge(outil, args)) is None, (outil, args)


# ------------------------------------------------------------------ l'outil


@pytest.mark.parametrize("carte", [ATTEND, GO, NEE])
def test_l_outil_ne_leve_pas_une_carte_qui_attend_le_monarque(tableau, carte):
    message = _refus("kanban_unblock", {"task_id": carte})
    assert "Déblocage refusé" in message and carte in message


def test_l_outil_leve_un_mur_qui_n_attend_personne(tableau):
    _passe("kanban_unblock", {"task_id": MUR})


def test_l_outil_sur_une_carte_inconnue_laisse_hermes_repondre(tableau):
    _passe("kanban_unblock", {"task_id": "t_00000000"})


# ------------------------------------------------------------------ le terminal

COMMANDES_REFUSEES = [
    f"hermes kanban unblock {ATTEND}",
    f"hermes -p default kanban --board default unblock {ATTEND}",
    f"cd /tmp && hermes kanban unblock --reason 'vu avec le Monarque' {MUR} {ATTEND}",
    f"hermes kanban promote {ATTEND}",
    f"hermes kanban unblock {NEE}",
    f"sqlite3 ~/.hermes/kanban.db \"UPDATE tasks SET status='ready' WHERE id='{ATTEND}'\"",
    # Le shell retire guillemets et antislashs et joint les mots collés (reprise de W3).
    f'hermes kanban "unbl"ock {ATTEND}',
    f"hermes kanban unbloc\\k {ATTEND}",
]


@pytest.mark.parametrize("commande", COMMANDES_REFUSEES)
def test_le_terminal_ne_leve_pas_une_carte_qui_attend_le_monarque(tableau, commande):
    assert "Déblocage refusé" in _refus("terminal", {"command": commande})


@pytest.mark.parametrize(
    "commande",
    [
        f"hermes kanban unblock {MUR}",
        f"hermes kanban show {ATTEND}",
        "hermes kanban list --status blocked",
        "ls -la && git status",
    ],
)
def test_le_terminal_permet_le_reste(tableau, commande):
    _passe("terminal", {"command": commande})


@pytest.mark.parametrize(
    "commande",
    [
        'hermes kanban unblock "$CARTE"',
        "for t in $(hermes kanban list -q); do hermes kanban unblock $t; done",
        "sqlite3 ~/.hermes/kanban.db \"UPDATE tasks SET status='ready' WHERE status='blocked'\"",
    ],
)
def test_un_deblocage_sans_carte_nommee_en_clair_est_refuse_par_prudence(
    tableau, commande
):
    message = _refus("terminal", {"command": commande})
    assert "prudence" in message


def test_process_manage_ecrit_dans_un_shell_ouvert(tableau):
    args = {
        "action": "submit",
        "session_id": "p1",
        "data": f"hermes kanban unblock {GO}",
    }
    assert GO in _refus("process_manage", args)


# ------------------------------------------------------------------ HTTP et le code


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        (
            "terminal",
            {"command": f'curl -X PATCH {URL}/{ATTEND} -d \'{{"status": "ready"}}\''},
        ),
        (
            "terminal",
            {
                "command": f'curl -s {URL}/bulk -d \'{{"ids": ["{GO}"], "status": "todo"}}\''
            },
        ),
        (
            "execute_code",
            {
                "code": (
                    "import json, urllib.request\n"
                    f"r = urllib.request.Request('{URL}/{ATTEND}', method='PATCH',\n"
                    "    data=json.dumps({'status': 'ready'}).encode())\n"
                    "urllib.request.urlopen(r)\n"
                )
            },
        ),
        (
            "execute_code",
            {
                "code": (
                    "from hermes_cli import kanban_db, kanban_db_connect\n"
                    "with kanban_db_connect.connect_closing() as c:\n"
                    f"    kanban_db.unblock_task(c, '{ATTEND}')\n"
                )
            },
        ),
    ],
    ids=["curl-patch", "curl-bulk", "urllib", "api-python"],
)
def test_http_et_code_ne_levent_pas_une_carte_qui_attend_le_monarque(
    tableau, outil, args
):
    assert "Déblocage refusé" in _refus(outil, args)


def test_une_requete_vers_les_cartes_sans_carte_en_clair_est_refusee(tableau):
    commande = f'curl -X PATCH {URL}/$ID -d \'{{"status": "ready"}}\''
    assert "prudence" in _refus("terminal", {"command": commande})


def test_une_lecture_du_tableau_par_http_passe(tableau):
    _passe(
        "terminal",
        {"command": "curl -s http://127.0.0.1:9119/api/plugins/kanban/board"},
    )


# ------------------------------------------------------------------ les boards, le doute


def test_une_carte_d_un_autre_board_est_trouvee(configure, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban" / "boards" / "chantier" / "kanban.db"
    kb.tableau(base, ATTEND, _evts(kb.bloque("Quel cabinet ?")))
    assert ATTEND in _refus(
        "terminal", {"command": f"hermes kanban --board chantier unblock {ATTEND}"}
    )


def test_un_tableau_illisible_ferme_la_porte(configure, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban.db"
    base.parent.mkdir(parents=True, exist_ok=True)
    base.write_bytes(b"ceci n'est pas une base")
    message = _refus("terminal", {"command": f"hermes kanban unblock {ATTEND}"})
    assert "pas pu être vérifié" in message


# ------------------------------------------------------------------ le go du garde, le flux


def test_une_autorisation_du_garde_permet_le_deblocage(tableau, reglages, racine):
    autoriser(racine, "debloquer", ["irreversible:deblocage"], LOIN)
    verdict = crochets.juger(
        "terminal",
        {"command": f"hermes kanban unblock {ATTEND}"},
        reglages=reglages,
        uid_agents=AUTRE_UID,
    )
    assert (verdict.permis, verdict.statut) == (True, "permis_autorisation")


def test_une_autorisation_par_carte_ne_vaut_que_pour_elle(tableau, reglages, racine):
    autoriser(racine, "une", [f"irreversible:deblocage:{ATTEND}"], LOIN)
    juger = lambda carte: crochets.juger(  # noqa: E731
        "kanban_unblock", {"task_id": carte}, reglages=reglages, uid_agents=AUTRE_UID,
        ecrire_flux=False,
    )  # fmt: skip
    assert juger(ATTEND).statut == "permis_autorisation"
    assert juger(GO).statut == "bloque"


def test_une_autorisation_de_deblocage_ne_couvre_pas_le_reste_de_la_commande(
    tableau, reglages, racine
):
    autoriser(racine, "debloquer", ["irreversible:deblocage"], LOIN)
    commande = (
        f"hermes kanban unblock {ATTEND} && "
        ".venv/bin/python freelance/tools/deposit_app.py app_1"
    )
    verdict = crochets.juger(
        "terminal", {"command": commande}, reglages=reglages, uid_agents=AUTRE_UID
    )
    assert verdict.statut == "bloque" and "deposit_app" in verdict.message
    statuts = [x["statut"] for x in lignes_du_flux(racine)]
    assert statuts == ["permis_autorisation", "bloque"]


def test_une_autorisation_ecrite_par_l_agent_ne_vaut_rien(tableau, racine):
    autoriser(racine, "fausse", ["irreversible:deblocage"], LOIN)
    assert "Déblocage refusé" in _refus("kanban_unblock", {"task_id": ATTEND})


def test_le_refus_va_au_flux_sans_la_commande(tableau, racine):
    _refus("terminal", {"command": f"hermes kanban unblock {ATTEND} # SECRET-ARG"})
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"], ligne["profil"]) == (
        "bloque",
        "terminal",
        "default",
    )
    assert "SECRET" not in str(ligne) and "unblock" not in str(ligne)


def test_les_genres_reserves_se_reglent(racine, monkeypatch):
    """`irreversible.genres_du_monarque` sans la porte initiale : la carte née bloquée se lève."""
    plus = {"irreversible": {"genres_du_monarque": ["needs_input"]}}
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban.db"
    kb.tableau(base, NEE, _evts(kb.bloque_a_la_creation()))
    kb.tableau(base, ATTEND, _evts(kb.bloque("Quel cabinet ?")))
    _passe("kanban_unblock", {"task_id": NEE})
    assert ATTEND in _refus("kanban_unblock", {"task_id": ATTEND})

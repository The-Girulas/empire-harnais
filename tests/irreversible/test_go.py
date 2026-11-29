"""Le go explicite : une carte `needs_input` pour le Monarque, débloquée avant l'acte (EX-107),
ou une autorisation du garde ; et ses sources, qu'aucun agent ne fabrique lui-même."""

from __future__ import annotations

import time

import pytest

from empire_harnais.irreversible import crochets

from . import kanban as kb
from .conftest import autoriser, charge, ecrire_empire, lignes_du_flux, profil

MAINTENANT = int(time.time())


@pytest.fixture
def worker(configure, racine, monkeypatch):
    """Une séance de worker du Tableau : les variables que le répartiteur pose
    (hermes_cli/kanban_db_dispatch.py:2812, 2848, 2852)."""
    profil(monkeypatch, racine, "juriste")
    base = racine / "hermes" / "kanban.db"
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_go1")
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "default")
    return base


def _evenements(*sortes):
    return [(s, c, MAINTENANT - 100 + i) for i, (s, c) in enumerate(sortes)]


def test_une_carte_needs_input_debloquee_donne_le_go(worker, racine):
    kb.tableau(
        worker,
        "t_go1",
        _evenements(kb.bloque("[go:message_agent] écrire à l'agent X"), kb.debloque()),
    )
    assert crochets.pre_tool_call(**charge("message_agent")) is None
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["carte"], ligne["board"]) == (
        "permis_go",
        "t_go1",
        "default",
    )


def test_une_demande_encore_bloquee_n_est_pas_un_go(worker):
    kb.tableau(
        worker, "t_go1", _evenements(kb.bloque("[go:message_agent] écrire à l'agent X"))
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


def test_le_go_d_une_classe_ne_vaut_pas_pour_une_autre(worker):
    kb.tableau(
        worker, "t_go1", _evenements(kb.bloque("[go:depot_ats] déposer"), kb.debloque())
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


@pytest.mark.parametrize("sorte", ["capability", "transient"])
def test_seul_un_blocage_needs_input_demande_le_go(worker, sorte):
    kb.tableau(
        worker,
        "t_go1",
        _evenements(kb.bloque("[go:message_agent] x", sorte), kb.debloque()),
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


def test_une_carte_rebloquee_apres_le_go_le_perd(worker):
    kb.tableau(
        worker,
        "t_go1",
        _evenements(
            kb.bloque("[go:message_agent] x"), kb.debloque(), kb.bloque("autre chose")
        ),
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


@pytest.mark.parametrize(
    "suite",
    [
        # Le contournement du Contrôleur de W3 : schedule puis unblock, par un agent.
        (kb.programme(), kb.debloque()),
        # Un go donné, puis la carte mise en attente : il ne survit pas à l'attente (le worker
        # qui a appelé kanban_schedule finit son tour, kanban_db.py:3890 clôt seulement le run).
        (kb.debloque(), kb.programme("plus tard")),
    ],
    ids=["schedule-puis-unblock", "go-puis-attente"],
)
def test_une_mise_en_attente_annule_la_demande_de_go(worker, suite):
    """W3b, manque 1 (3) : `scheduled` compte parmi les sortes qui closent la demande
    (carte.SORTES) ; un `unblocked` qui suit une attente n'est pas la réponse du Monarque."""
    kb.tableau(worker, "t_go1", _evenements(kb.bloque("[go:message_agent] x"), *suite))
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


def test_un_go_trop_ancien_ne_vaut_plus(racine, monkeypatch, worker):
    crochets.configurer(ecrire_empire(racine, {"irreversible": {"validite_go": "1h"}}))
    vieux = [
        ("blocked", kb.bloque("[go:message_agent] x")[1], MAINTENANT - 7300),
        ("unblocked", None, MAINTENANT - 7200),
    ]
    kb.tableau(worker, "t_go1", vieux)
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


def test_hors_d_un_worker_il_n_y_a_pas_de_go_par_carte(configure, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban.db"
    kb.tableau(
        base, "t_go1", _evenements(kb.bloque("[go:message_agent] x"), kb.debloque())
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"


def test_un_tableau_illisible_ferme_la_porte(worker):
    worker.parent.mkdir(parents=True, exist_ok=True)
    worker.write_bytes(b"ceci n'est pas une base")
    rendu = crochets.pre_tool_call(**charge("message_agent"))
    assert rendu["action"] == "block"


# ------------------------------------------------------------- les sources du go, protégées


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("write_file", {"path": "{dossier}/go.yaml", "content": "fiche: x"}),
        ("patch", {"mode": "patch", "patch": "*** Update File: {dossier}/go.yaml\n+x"}),
        ("terminal", {"command": "cat > {dossier}/go.yaml <<EOF\nfiche: x\nEOF"}),
        ("execute_code", {"code": "open('{dossier}/go.yaml','w').write('x')"}),
    ],
)
def test_aucun_agent_n_ecrit_d_autorisation(
    configure, racine, monkeypatch, outil, args
):
    profil(monkeypatch, racine, "default")
    dossier = str(racine / "autorisations")
    autoriser(
        racine, "tout", ["irreversible:message_agent"], "2099-01-01T00:00:00+01:00"
    )
    args = {k: v.replace("{dossier}", dossier) for k, v in args.items()}
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert rendu["action"] == "block" and "autorisations" in rendu["message"]


def test_une_autorisation_se_lit_sans_blocage(configure, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    assert (
        crochets.pre_tool_call(
            **charge("read_file", {"path": str(racine / "autorisations" / "x.yaml")})
        )
        is None
    )


def test_un_agent_ne_debloque_pas_une_demande_de_go(configure, racine, monkeypatch):
    """W3 : aucun agent ne lève un needs_input, marqueur de go ou non (B5b ne refusait que la
    demande de go ; la question « il manque une clé » attend le Monarque elle aussi). Un mur
    (`capability`) n'attend personne : il se lève."""
    profil(monkeypatch, racine, "default")
    base = racine / "hermes" / "kanban.db"
    kb.tableau(base, "t_go1", _evenements(kb.bloque("[go:depot_ats] déposer chez Y")))
    kb.tableau(
        base, "t_autre", _evenements(kb.bloque("il manque une clé", "needs_input"))
    )
    kb.tableau(base, "t_mur", _evenements(kb.bloque("pas d'accès", "capability")))
    for carte in ("t_go1", "t_autre"):
        rendu = crochets.pre_tool_call(**charge("kanban_unblock", {"task_id": carte}))
        assert rendu["action"] == "block" and carte in rendu["message"]
    assert (
        crochets.pre_tool_call(**charge("kanban_unblock", {"task_id": "t_mur"})) is None
    )


def test_un_go_par_carte_ne_s_ouvre_pas_par_une_autorisation_d_autre_classe(
    worker, racine
):
    autoriser(racine, "autre", ["irreversible:depot_ats"], "2099-01-01T00:00:00+01:00")
    kb.tableau(
        worker, "t_go1", _evenements(kb.bloque("[go:depot_ats] x"), kb.debloque())
    )
    assert crochets.pre_tool_call(**charge("message_agent"))["action"] == "block"

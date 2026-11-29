"""Une panne du harnais ferme la porte : le crochet bloque et le dit. Une carte hors patron ne
bloque jamais.

Hermes v0.22.5 bloque déjà un rappel `pre_tool_call` qui lève ou dépasse son délai
(hermes_cli/plugins_dispatch.py:276-293 ; `_policy_error_block_directive`, 70-76) ; les portes
ne s'y fient pas : elles rattrapent leur propre erreur et nomment la porte fermée.
"""

from __future__ import annotations

import sqlite3

from empire_harnais.portes import Portes

from . import kanban_hermes as kh
from .test_cloture import ENTETE_9


def test_reglages_illisibles_ferment_les_portes(espace):
    def casse():
        raise ValueError("empire.yaml refusé")

    portes = Portes(espace.hermes, casse, environ={})
    verdict = portes.pre_tool_call(tool_name="kanban_complete", args={"task_id": "t"})
    assert verdict["action"] == "block"
    assert "Porte de l'Empire fermée" in verdict["message"]
    assert "ValueError" in verdict["message"]
    # Hors des outils gardés, rien n'est bloqué même en panne.
    assert portes.pre_tool_call(tool_name="read_file", args={}) is None


def test_hors_worker_une_panne_ne_ferme_pas_le_terminal(espace):
    portes = Portes(
        espace.hermes, lambda: (_ for _ in ()).throw(OSError("x")), environ={}
    )
    assert portes.pre_tool_call(tool_name="terminal", args={"command": "ls"}) is None
    environ = {"HERMES_KANBAN_TASK": "t_w1"}
    portes = Portes(
        espace.hermes, lambda: (_ for _ in ()).throw(OSError("x")), environ=environ
    )
    assert (
        portes.pre_tool_call(tool_name="terminal", args={"command": "ls"})["action"]
        == "block"
    )


def test_en_worker_une_panne_ferme_aussi_les_voies_de_w1(espace):
    """`process_manage` et le navigateur, jugés en worker depuis W1, se ferment en panne."""
    environ = {"HERMES_KANBAN_TASK": "t_w1"}
    portes = Portes(
        espace.hermes, lambda: (_ for _ in ()).throw(OSError("x")), environ=environ
    )
    for outil, args in (
        ("process_manage", {"action": "submit", "session_id": "p", "data": "ls"}),
        ("browser_navigate", {"url": "https://example.org"}),
        ("browser_console", {"expression": "1"}),
    ):
        assert portes.pre_tool_call(tool_name=outil, args=args)["action"] == "block"
    hors = Portes(
        espace.hermes, lambda: (_ for _ in ()).throw(OSError("x")), environ={}
    )
    assert hors.pre_tool_call(tool_name="browser_navigate", args={"url": "x"}) is None


def test_une_base_illisible_ferme_la_porte(espace):
    espace.db.write_bytes(b"ceci n'est pas une base sqlite" * 100)
    verdict = espace.appeler("kanban_complete", {"task_id": "t_p9", "summary": "x"})
    assert verdict["action"] == "block"
    assert "Porte de l'Empire fermée" in verdict["message"]
    assert "DatabaseError" in verdict["message"]


def test_la_panne_va_au_flux(espace):
    espace.db.write_bytes(b"pas une base" * 100)
    espace.appeler("kanban_complete", {"task_id": "t_p9", "summary": "x"})
    (ligne,) = espace.flux()
    assert (ligne["porte"], ligne["statut"], ligne["outil"]) == (
        "panne",
        "bloque",
        "kanban_complete",
    )


def test_un_flux_en_panne_ne_rouvre_pas_la_porte(espace):
    espace.reglages["chemins"]["flux"] = str(espace.racine / "absent" / "sous" / "Flux")
    kh.carte(espace.db, "t_p9", ENTETE_9)
    verdict = espace.appeler("kanban_complete", {"task_id": "t_p9", "summary": "x"})
    assert verdict["action"] == "block" and "sortie absente" in verdict["message"]
    assert "flux non écrit" in verdict["message"]


def test_carte_hors_patron_jamais_bloquee_meme_sans_flux(espace):
    espace.reglages["chemins"]["flux"] = str(espace.racine / "absent" / "sous" / "Flux")
    kh.carte(espace.db, "t_libre", "Une carte ordinaire.\n")
    assert (
        espace.appeler("kanban_complete", {"task_id": "t_libre", "summary": "x"})
        is None
    )


def test_la_base_est_lue_sans_ecrire(espace):
    """Lecture seule (`mode=ro`) : ni -wal ni -shm ne naissent à côté de la base."""
    kh.carte(espace.db, "t_libre", "Une carte ordinaire.\n")
    avant = sorted(p.name for p in espace.db.parent.iterdir())
    espace.appeler("kanban_complete", {"task_id": "t_libre", "summary": "x"})
    assert sorted(p.name for p in espace.db.parent.iterdir()) == avant
    sqlite3.connect(espace.db).close()


def _casse():
    raise ValueError("empire.yaml refusé")


def test_reglages_illisibles_une_carte_hors_patron_passe(espace):
    """En panne de réglages, la carte est lue d'abord (`lire_carte`, `entete_de_carte`, sans
    réglages) : une carte hors patron ne bloque jamais."""
    kh.carte(espace.db, "t_libre", "Une carte ordinaire.\n")
    portes = Portes(espace.hermes, _casse, environ={})
    for outil in ("kanban_complete", "kanban_request_review"):
        args = {"task_id": "t_libre", "summary": "x"}
        assert portes.pre_tool_call(tool_name=outil, args=args) is None, outil


def test_reglages_illisibles_le_worker_clot_sa_carte_libre(worker):
    portes = Portes(worker.hermes, _casse, environ=worker.environ)
    assert (
        portes.pre_tool_call(tool_name="kanban_complete", args={"summary": "x"}) is None
    )
    args = {"summary": "x", "board": "autre"}  # board= reste épinglé en worker
    assert portes.pre_tool_call(tool_name="kanban_complete", args=args) is None
    verdict = portes.pre_tool_call(tool_name="terminal", args={"command": "ls"})
    assert verdict["action"] == "block"


def test_reglages_illisibles_carte_du_patron_inconnue_ou_malformee_refusee(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    kh.carte(espace.db, "t_mal", "Texte libre.\npatron: {etape: 9}\n")
    portes = Portes(espace.hermes, _casse, environ={})
    for tid in ("t_p9", "t_mal", "t_absente"):
        verdict = portes.pre_tool_call(
            tool_name="kanban_complete", args={"task_id": tid}
        )
        assert verdict["action"] == "block", tid
        assert "réglages illisibles" in verdict["message"]
    # Hors clôture, l'outil gardé reste fermé : rien ne s'y lit sans réglages.
    args = {"title": "x", "assignee": "redacteur-essai"}
    assert (
        portes.pre_tool_call(tool_name="kanban_create", args=args)["action"] == "block"
    )


def test_reglages_illisibles_et_base_illisible_refusent(espace):
    espace.db.write_bytes(b"pas une base" * 100)
    portes = Portes(espace.hermes, _casse, environ={})
    verdict = portes.pre_tool_call(tool_name="kanban_complete", args={"task_id": "t"})
    assert verdict["action"] == "block" and "réglages illisibles" in verdict["message"]

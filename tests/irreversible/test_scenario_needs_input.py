"""La carte `needs_input` avant l'acte, de bout en bout, sur le crochet de l'irréversible (X64,
R64 ; EX-107). Un worker du Tableau, sur une base à la forme de celle de Hermes
(kanban_hermes.py, cité) :
1. l'acte refusé sans go ; le refus dit comment le demander (`[go:<classe>]`) ;
2. la carte bloquée en `needs_input` par le worker, raison marquée `[go:<classe>]`
   (kanban_block, tools/kanban_tools_schemas.py:170-202) ; l'acte reste refusé ;
3. le déblocage par le worker refusé : outil, terminal, mise en attente ;
4. le déblocage hors worker, à la place du Monarque : `unblock_task` (kanban_db.py:3560-3600),
   que lancent le Desktop et `hermes kanban unblock` dans son shell (kanban.py:1020-1032), où
   aucun crochet d'agent ne tourne ; la carte repart, le répartiteur la reprend ;
5. l'acte permis, ligne `permis_go` au flux ;
6. l'acte refusé après `irreversible.validite_go`, ou après un second blocage (une seconde
   demande `needs_input` de la même carte part en triage, kanban_db.py:114, 3238-3245).
Les mêmes pas, un par un, ont aussi leur test (plus bas, et test_go.py, test_deblocage*.py).
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from empire_harnais.irreversible import crochets

from . import kanban_hermes as kh
from .conftest import charge, lignes_du_flux, profil

CLASSE = "message_agent"
MARQUE = "[go:message_agent]"
RAISON = f"{MARQUE} écrire à un fournisseur"


@dataclass
class Scene:
    kanban: kh.Tableau
    base: Path
    carte: str

    def etat(self) -> tuple[str, str | None]:
        conn = kh.ouvrir(self.base)
        try:
            ligne = kh.carte(conn, self.carte)
        finally:
            conn.close()
        return ligne["status"], ligne["block_kind"]

    def faire(self, geste: str, *args, **kwargs):
        """Un geste de Hermes sur la carte (block_task, unblock_task, prendre)."""
        conn = kh.ouvrir(self.base)
        try:
            return getattr(self.kanban, geste)(conn, self.carte, *args, **kwargs)
        finally:
            conn.close()


@pytest.fixture
def scene(configure, racine, monkeypatch) -> Scene:
    """La carte de `juriste`, prise par le répartiteur : la séance de son worker, avec les
    variables qu'il pose (hermes_cli/kanban_db_dispatch.py:2812, 2848, 2852)."""
    base = racine / "hermes" / "kanban.db"
    kanban = kh.Tableau()
    conn = kh.ouvrir(base)
    ident = kanban.create_task(
        conn, title="écrire à l'avocat", assignee="juriste", created_by="default"
    )
    conn.close()
    s = Scene(kanban, base, ident)
    s.faire("prendre")
    profil(monkeypatch, racine, "juriste")
    monkeypatch.setenv("HERMES_KANBAN_TASK", ident)
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "default")
    return s


def acte() -> dict | None:
    return crochets.pre_tool_call(**charge(CLASSE, {"message": "CONTENU"}))


def refuse(rendu: dict | None, motif: str) -> bool:
    return (
        rendu is not None and rendu["action"] == "block" and motif in rendu["message"]
    )


def demander(scene: Scene) -> None:
    """Pas 2 : le worker demande le go ; le crochet laisse passer kanban_block, Hermes bloque."""
    args = {"kind": "needs_input", "reason": RAISON}
    assert crochets.pre_tool_call(**charge("kanban_block", args)) is None
    assert scene.faire("block_task", reason=RAISON, kind="needs_input")


def lever_par_le_monarque(scene: Scene) -> None:
    """Pas 4 : hors de tout agent, le Monarque débloque ; le répartiteur reprend la carte."""
    assert scene.faire("unblock_task")
    assert scene.etat()[0] == "ready"
    scene.faire("prendre", run_id=2)


def juger_a(reglages: dict, decalage: dt.timedelta) -> bool:
    maintenant = dt.datetime.now().astimezone() + decalage
    verdict = crochets.juger(CLASSE, {}, reglages=reglages, environ=os.environ,
                             maintenant=maintenant, ecrire_flux=False)  # fmt: skip
    return verdict.permis


# ------------------------------------------------------------- le scénario, d'un tenant


def test_le_scenario_needs_input_de_bout_en_bout(scene, racine, reglages):
    # 1. Sans go, l'acte est refusé ; le refus dit comment demander.
    rendu = acte()
    assert refuse(rendu, "Action irréversible refusée")
    assert MARQUE in rendu["message"] and "needs_input" in rendu["message"]
    # 2. La carte bloquée en needs_input, marquée ; l'acte reste refusé.
    demander(scene)
    assert scene.etat() == ("blocked", "needs_input")
    assert refuse(acte(), "Action irréversible refusée")
    # 3. Le worker ne lève pas sa propre demande, ni ne la met en attente.
    ident = scene.carte
    assert refuse(
        crochets.pre_tool_call(**charge("kanban_unblock", {"task_id": ident})),
        "Déblocage refusé",
    )
    commande = {"command": f"hermes kanban unblock {ident}"}
    assert refuse(
        crochets.pre_tool_call(**charge("terminal", commande)), "Déblocage refusé"
    )
    assert refuse(
        crochets.pre_tool_call(**charge("kanban_schedule", {})), "Déblocage refusé"
    )
    assert scene.etat() == ("blocked", "needs_input")
    # 4. Le Monarque lève la carte hors de tout agent.
    lever_par_le_monarque(scene)
    # 5. L'acte est permis, sa ligne au flux.
    assert acte() is None
    derniere = lignes_du_flux(racine)[-1]
    assert (derniere["statut"], derniere["carte"]) == ("permis_go", ident)
    # 6. Refusé après validite_go (24 h par défaut), puis après un second blocage.
    assert juger_a(reglages, dt.timedelta(hours=1))
    assert not juger_a(reglages, dt.timedelta(hours=25))
    assert scene.faire("block_task", reason=RAISON, kind="needs_input")
    assert scene.etat() == ("triage", "needs_input")
    assert refuse(acte(), "Action irréversible refusée")


# ------------------------------------------------------------- les pas neufs, un par un


def test_le_refus_dit_comment_demander_le_go(scene):
    """Pas 1 : le message nomme le marqueur de la classe et le genre needs_input."""
    rendu = acte()
    assert refuse(rendu, MARQUE) and "kind=needs_input" in rendu["message"]


def test_le_worker_demande_le_go_par_kanban_block(scene):
    """Pas 2 : le crochet laisse le worker bloquer sa carte ; la demande seule n'est pas un go."""
    demander(scene)
    assert scene.etat() == ("blocked", "needs_input")
    assert refuse(acte(), "Action irréversible refusée")


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("kanban_unblock", {"task_id": "{carte}"}),
        ("kanban_schedule", {}),
        ("terminal", {"command": "hermes kanban unblock {carte}"}),
        ("terminal", {"command": "hermes kanban promote {carte}"}),
    ],
    ids=["outil", "attente-du-worker", "terminal", "promote"],
)
def test_le_worker_ne_leve_pas_sa_propre_demande(scene, outil, args):
    """Pas 3 : dans la séance de son worker, aucune voie ne lève la carte qui attend le go."""
    demander(scene)
    args = {k: v.replace("{carte}", scene.carte) for k, v in args.items()}
    assert refuse(crochets.pre_tool_call(**charge(outil, args)), "Déblocage refusé")
    assert scene.etat() == ("blocked", "needs_input")


def test_une_seconde_demande_sur_la_meme_carte_part_en_triage_sans_go(scene):
    """Pas 6 : après le go, un second blocage needs_input de la même carte part en triage
    (block_loop_detected) ; le go ne survit pas, et l'acte suivant demande sa propre carte."""
    demander(scene)
    lever_par_le_monarque(scene)
    assert acte() is None
    assert scene.faire("block_task", reason=RAISON, kind="needs_input")
    assert scene.etat()[0] == "triage"
    assert refuse(acte(), "Action irréversible refusée")

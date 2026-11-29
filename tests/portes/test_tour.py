"""Le tour réel d'une porte (EX-058) : compté par carte et par porte, jamais déclaré seul.

Le tour réel est 1, plus les changements demandés sur la carte (`changes_requested`,
hermes_cli/kanban_db.py:3459-3469), plus les refus de la porte elle-même, qui ne laissent aucun
`task_event` et se relisent au flux. Une sortie dont `tour` ment est refusée ; au-delà de la
borne de boucle du patron (`patron.boucle_max_tours`, `patron.p4_tours_max` à P4), la porte
refuse et le dit.
"""

from __future__ import annotations

from . import kanban_hermes as kh
from .test_cloture import ENTETE_9, _clore, _sortie


def test_le_premier_passage_est_le_tour_un(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    assert _clore(espace, _sortie(espace, tour=1)) is None


def test_un_tour_qui_ment_est_refuse(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    _clore(espace)  # refus 1 : sortie absente
    verdict = _clore(espace, _sortie(espace, tour=1))
    assert verdict["action"] == "block"
    assert "tour déclaré 1, tour réel 2 à la porte P6" in verdict["message"]
    assert "au prochain passage : tour 3" in verdict["message"]


def test_le_tour_juste_passe_apres_les_refus(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    _clore(espace)
    _clore(espace, _sortie(espace, tour=1))
    assert _clore(espace, _sortie(espace, tour=3)) is None


def test_les_changements_demandes_comptent(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    for _ in range(2):
        kh.evenement(
            espace.db,
            "t_p9",
            "changes_requested",
            {"reason": "r", "implementer": "a", "reviewer": "b", "status": "ready"},
        )
    verdict = _clore(espace, _sortie(espace, tour=1))
    assert "tour réel 3" in verdict["message"]
    assert _clore(espace, _sortie(espace, tour=4)) is not None  # 4 > borne 3


def test_au_dela_de_la_borne_la_porte_refuse_et_le_dit(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    for _ in range(3):
        _clore(espace)
    verdict = _clore(espace, _sortie(espace, tour=4))
    assert (
        "boucle bornée : tour réel 4 au-delà de 3 à la porte P6" in verdict["message"]
    )
    assert "remonter à l'orchestrateur" in verdict["message"]


def test_la_borne_se_regle_dans_empire_yaml(espace):
    espace.reglages["patron"] = {"boucle_max_tours": 5}
    kh.carte(espace.db, "t_p9", ENTETE_9)
    for _ in range(3):
        _clore(espace)
    assert _clore(espace, _sortie(espace, tour=4)) is None


def test_les_refus_d_une_autre_carte_ne_comptent_pas(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    kh.carte(espace.db, "t_autre", ENTETE_9)
    espace.appeler("kanban_complete", {"task_id": "t_autre", "summary": "x"})
    assert _clore(espace, _sortie(espace, tour=1)) is None


def test_les_refus_d_avant_la_carte_ne_comptent_pas(espace):
    """Le flux se relit depuis la création de la carte (tasks.created_at)."""
    vieux = espace.racine / "Empire" / "Flux"
    vieux.mkdir(parents=True)
    (vieux / "2020-01-01.jsonl").write_text(
        '{"ts":"2020-01-01T10:00:00.000+01:00","carte":"t_p9","porte":"P6","type":"porte",'
        '"statut":"bloque","source":"pre_tool_call"}\n',
        encoding="utf-8",
    )
    kh.carte(espace.db, "t_p9", ENTETE_9)
    assert _clore(espace, _sortie(espace, tour=1)) is None

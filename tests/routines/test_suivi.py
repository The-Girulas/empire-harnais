"""A2-3, le suivi sorte par sorte, et A2-4, les cartes qui ne réveillent personne.

Le suivi balaie les boards de `boards.production` et de `boards.campagne`, aux bases que
Hermes leur donne, sur un relevé figé (tables tasks, task_events, task_runs, kanban_notify_subs).
Chaque signal entre dans la boîte de la Vigie, à son niveau, une seule fois. Le contenu des
charges n'est ni lu ni recopié.
"""

from __future__ import annotations

import pytest

from .conftest import alertes_du_flux, niveaux_de, octets_sous
from .tableau import charger_releve

REVEILLENT = [
    "completed",
    "blocked",
    "gave_up",
    "crashed",
    "timed_out",
    "review_requested",
]


# ---------------------------------------------------------------- A2-3, une ligne du tableau par test


def test_a2_3_le_completed_d_une_carte_abonnee_donne_fin_de_carte_n5(routines, scene):
    """A2-3, ligne 1 : `completed` d'une carte abonnée, fin de carte, N5."""
    t = scene.tableau()
    t.carte("t_fin", statut="done", abonnee=True)
    t.evenement("t_fin", "created", {"assignee": "default", "status": "ready"})
    t.evenement("t_fin", "claimed", {"lock": "x", "expires": 1, "run_id": 1})
    t.evenement("t_fin", "completed", {"result_len": 2})
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_fin") == ["N5"]


@pytest.mark.parametrize("abonnee", [True, False])
def test_a2_3_block_loop_detected_donne_enlisement_n3_un_seul_signal(
    routines, scene, abonnee
):
    """A2-3, ligne 2 : `block_loop_detected`, enlisement, N3. Sans abonnement, A2-4 donne aussi
    un N3 au même événement : un seul signal sort, au plus haut des deux niveaux."""
    t = scene.tableau()
    t.carte("t_boucle", statut="triage", abonnee=abonnee)
    t.evenement(
        "t_boucle",
        "block_loop_detected",
        {"reason": "x", "kind": "needs_input", "recurrences": 2, "limit": 2},
    )
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_boucle") == ["N3"]


def test_a2_3_une_carte_au_statut_triage_sans_block_loop_detected_donne_n3(
    routines, scene
):
    """A2-3, ligne 3 : une carte au statut `triage` sans `block_loop_detected`, triage à
    classer, N3."""
    t = scene.tableau()
    t.carte("t_triage", statut="triage", abonnee=True)
    t.evenement("t_triage", "created", {"assignee": "default", "status": "triage"})
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_triage") == ["N3"]


def test_a2_3_skipped_nonspawnable_donne_assigne_inconnu_n3(routines, scene):
    """A2-3, ligne 4 : `skipped_nonspawnable`, assigné inconnu, N3."""
    t = scene.tableau()
    t.carte("t_inconnu", statut="ready", assigne="fantome", abonnee=True)
    t.evenement("t_inconnu", "created", {"assignee": "fantome", "status": "ready"})
    t.evenement("t_inconnu", "skipped_nonspawnable", {"assignee": "fantome"})
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_inconnu") == ["N3"]


def test_a2_3_une_sorte_hors_des_tableaux_ne_donne_rien(routines, scene):
    """A2-3 : une sorte hors des tableaux d'A2-3 et d'A2-4, et hors des règles d'A2-11 et
    d'A2-12, ne donne rien (carte abonnée)."""
    t = scene.tableau()
    t.carte("t_calme", statut="running", abonnee=True)
    for sorte in (
        "created",
        "promoted",
        "claimed",
        "spawned",
        "heartbeat",
        "edited",
        "sorte_future",
    ):
        t.evenement("t_calme", sorte, None)
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_calme") == []


def test_a2_3_un_second_passage_sur_le_meme_releve_n_emet_rien_de_plus(routines, scene):
    """A2-3 : un second passage sur le même relevé n'émet aucun signal de plus."""
    t = scene.tableau()
    charger_releve(t, "naissances")
    charger_releve(t, "charges")
    routines.suivre(scene.reglages, scene.etat)
    premier = routines.boite(scene.etat)
    assert premier, "le premier passage devait émettre"
    routines.suivre(scene.reglages, scene.etat)
    assert len(routines.boite(scene.etat)) == len(premier)


def test_a2_3_le_contenu_des_charges_n_atteint_ni_la_boite_ni_le_flux(routines, scene):
    """A2-3 : une chaîne repérable dans chaque champ de charge (summary, reason, error,
    worker_output) ne se retrouve ni dans la boîte, ni au flux, ni dans une sortie de la Vigie
    ou d'un briefing."""
    charger_releve(scene.tableau(), "charges")
    routines.suivre(scene.reglages, scene.etat)
    assert routines.boite(scene.etat), "le relevé devait donner des signaux"
    sortie_vigie = routines.vigie(scene.reglages, scene.etat)
    sortie_briefing = routines.briefing(scene.reglages, scene.etat, "matin")
    assert alertes_du_flux(scene.flux), "la Vigie laisse une ligne au flux par alerte"
    for lieu, octets in (
        ("la boîte", octets_sous(scene.etat)),
        ("le flux", octets_sous(scene.flux)),
        ("la sortie de la Vigie", sortie_vigie.encode("utf-8")),
        ("le briefing", sortie_briefing.encode("utf-8")),
    ):
        assert b"REPERE-CHARGE" not in octets, f"un contenu de charge a atteint {lieu}"


def test_a2_3_le_suivi_balaie_production_et_campagne_aux_bases_de_hermes(
    routines, scene
):
    """A2-3 : `<chemins.hermes>/kanban.db` pour default, `<chemins.hermes>/kanban/boards/<slug>/
    kanban.db` pour le board de campagne ; un board hors des deux réglages n'est pas balayé."""
    reglages = scene.avec(
        {"boards": {"production": ["default"], "campagne": "chantier"}}
    )
    for board, carte in (
        ("default", "t_prod"),
        ("chantier", "t_camp"),
        ("autre", "t_hors"),
    ):
        t = scene.tableau(board)
        t.carte(carte, statut="triage", abonnee=True)
        t.evenement(carte, "created", {"assignee": "default", "status": "triage"})
    routines.suivre(reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_prod") == ["N3"]
    assert niveaux_de(routines, scene.etat, "t_camp") == ["N3"]
    assert niveaux_de(routines, scene.etat, "t_hors") == []


# ---------------------------------------------------------------- A2-4


def test_a2_4_les_cartes_sans_abonnement_donnent_n4_puis_n3_l_abonnee_seulement_n5(
    routines, scene
):
    """A2-4 : sur le relevé figé, une carte d'`instancier-playbook`, une carte sans abonnement
    d'un autre créateur et une carte abonnée, chacune avec `created` puis `completed` : les deux
    premières donnent N4 (carte à suivre) puis N3 (personne ne l'a reçu), la troisième seulement
    le N5 d'A2-3."""
    charger_releve(scene.tableau(), "naissances")
    routines.suivre(scene.reglages, scene.etat)
    assert sorted(niveaux_de(routines, scene.etat, "t_playbook")) == ["N3", "N4"]
    assert sorted(niveaux_de(routines, scene.etat, "t_script")) == ["N3", "N4"]
    assert niveaux_de(routines, scene.etat, "t_abonnee") == ["N5"]


@pytest.mark.parametrize("sorte", REVEILLENT + ["block_loop_detected"])
def test_a2_4_chaque_evenement_qui_reveille_donne_n3_sans_abonnement(
    routines, scene, sorte
):
    """A2-4 : sur une carte sans abonnement, chacun des événements qui réveillent (kanban.md:1293)
    donne « personne ne l'a reçu », N3, un seul signal."""
    t = scene.tableau()
    t.carte("t_seule", statut="ready", cree_par="orion-veilleur", abonnee=False)
    t.evenement("t_seule", sorte, {})
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_seule") == ["N3"]


@pytest.mark.parametrize(
    "sorte", ["created"] + [s for s in REVEILLENT if s != "completed"]
)
def test_a2_4_une_carte_abonnee_ne_recoit_aucun_de_ces_signaux(routines, scene, sorte):
    """A2-4 : une carte abonnée ne reçoit ni « carte à suivre » ni « personne ne l'a reçu »."""
    t = scene.tableau()
    t.carte("t_suivie", statut="running", abonnee=True)
    t.evenement("t_suivie", sorte, {})
    routines.suivre(scene.reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_suivie") == []

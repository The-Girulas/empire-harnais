"""V2-2, les gardes des cartes : V22-2 (la fin sans action), V22-3 (la carte finie), V22-4 (la
revue sans Contrôleur), V22-5 (le blocage sans nature).

Spécification : [source privée].
"""

from __future__ import annotations

import pytest

from .montage_v2_2 import (
    ARCHIVE,
    BLOQUEE,
    COURS,
    CTRL,
    FINI,
    MOI,
    REVUE,
    banc,
    permis,
    refuse,
)

NATURES = ("dependency", "needs_input", "capability", "transient")

# ------------------------------------------------------------------ V22-2, la fin sans action


@pytest.mark.parametrize(
    "outil,args",
    [
        ("kanban_complete", {"summary": "fini"}),
        ("kanban_request_review", {"summary": "fini", "reviewer": CTRL}),
    ],
)
def test_v22_2_fin_sans_action_refusee(outil, args):
    b = banc()
    refuse(b.pre(outil, args), "fin_sans_action")


@pytest.mark.parametrize(
    "outil,args",
    [
        ("kanban_complete", {"summary": "fini"}),
        ("kanban_complete", {"summary": "fini", "task_id": MOI}),
        ("kanban_request_review", {"summary": "fini", "reviewer": CTRL}),
    ],
)
def test_v22_2_une_action_suffit(outil, args):
    b = banc()
    b.post("read_file", "ok")
    permis(b.pre(outil, args))


def test_v22_2_une_action_en_erreur_compte():
    b = banc()
    b.post("terminal", "error", args={"command": "false"})
    permis(b.pre("kanban_complete", {"summary": "fini"}))


@pytest.mark.parametrize("statut", ["blocked", "cancelled"])
def test_v22_2_un_appel_refuse_ou_annule_ne_compte_pas(statut):
    b = banc()
    b.post("write_file", statut, args={"path": "x", "content": "y"})
    refuse(b.pre("kanban_complete", {"summary": "fini"}), "fin_sans_action")


@pytest.mark.parametrize(
    "outil",
    [
        "kanban_comment",
        "kanban_heartbeat",
        "kanban_block",
        "kanban_complete",
        "kanban_request_review",
    ],
)
def test_v22_2_les_outils_hors_actions_ne_comptent_pas(outil):
    b = banc()
    b.post(outil, "ok", args={"task_id": MOI})
    refuse(b.pre("kanban_complete", {"summary": "fini"}), "fin_sans_action")


def test_v22_2_lire_la_carte_est_une_action():
    """Le Contrôleur n'a ni terminal ni fichiers : lire la carte et ses pièces compte."""
    b = banc()
    b.post("kanban_show", "ok", args={"task_id": MOI})
    permis(b.pre("kanban_complete", {"summary": "approuvé"}))


def test_v22_2_hors_actions_vide_un_commentaire_compte():
    """Essai à deux valeurs de `gardes.fin_sans_action.hors_actions` (défaut, puis [])."""
    defaut = banc()
    defaut.post("kanban_comment", "ok", args={"task_id": MOI, "body": "x"})
    refuse(defaut.pre("kanban_complete", {"summary": "fini"}), "fin_sans_action")
    vide = banc({"fin_sans_action": {"hors_actions": []}})
    vide.post("kanban_comment", "ok", args={"task_id": MOI, "body": "x"})
    permis(vide.pre("kanban_complete", {"summary": "fini"}))


def test_v22_2_hors_actions_par_motif():
    b = banc({"fin_sans_action": {"hors_actions": ["kanban_*"]}})
    b.post("kanban_show", "ok", args={"task_id": MOI})
    refuse(b.pre("kanban_complete", {"summary": "fini"}), "fin_sans_action")


def test_v22_2_l_action_compte_pour_la_carte_du_moment():
    b = banc()
    b.post("read_file", "ok")
    b.environ["HERMES_KANBAN_TASK"] = COURS
    refuse(b.pre("kanban_complete", {"summary": "fini"}), "fin_sans_action")
    b.environ["HERMES_KANBAN_TASK"] = MOI
    permis(b.pre("kanban_complete", {"summary": "fini"}))


def test_v22_2_une_autre_carte_n_est_pas_jugee():
    b = banc()
    permis(b.pre("kanban_complete", {"summary": "fini", "task_id": COURS}))


def test_v22_2_hors_worker_rien_n_est_juge():
    b = banc(carte_du_worker=None)
    permis(b.pre("kanban_complete", {"summary": "fini", "task_id": COURS}))
    permis(b.pre("kanban_complete", {"summary": "fini"}))


def test_v22_2_le_compte_des_actions_est_lisible():
    """`actions(carte)` rend le compte que `fin.juger_cloture` de V2-1 attend
    (`actions_executees`)."""
    b = banc()
    assert b.gardes.actions(MOI) == 0
    b.post("read_file", "ok")
    b.post("terminal", "error", args={"command": "false"})
    b.post("write_file", "blocked", args={"path": "x", "content": "y"})
    b.post("kanban_comment", "ok", args={"task_id": MOI, "body": "x"})
    assert b.gardes.actions(MOI) == 2
    assert b.gardes.actions(COURS) == 0
    assert b.gardes.actions(None) == 0


# ------------------------------------------------------------------ V22-3, la carte finie

OUTILS_DE_CARTE = [
    ("kanban_complete", {"summary": "encore"}),
    ("kanban_block", {"reason": "x", "kind": "needs_input"}),
    ("kanban_request_review", {"summary": "x", "reviewer": CTRL}),
    ("kanban_request_changes", {"reason": "x"}),
    ("kanban_schedule", {"reason": "x"}),
    ("kanban_unblock", {}),
    ("kanban_heartbeat", {"note": "x"}),
    ("kanban_attach", {"path": "/tmp/x"}),
    ("kanban_attach_url", {"url": "https://exemple.invalid/x"}),
]


@pytest.mark.parametrize(
    "outil,args", OUTILS_DE_CARTE, ids=[o for o, _ in OUTILS_DE_CARTE]
)
@pytest.mark.parametrize("carte", [FINI, ARCHIVE])
def test_v22_3_carte_finie_non_rouverte(outil, args, carte):
    b = banc()
    b.post("read_file", "ok")
    message = refuse(b.pre(outil, {**args, "task_id": carte}), "carte_finie")
    assert "kanban_create" in message, "le message dit d'ouvrir une carte fille"


@pytest.mark.parametrize(
    "outil,args", OUTILS_DE_CARTE, ids=[o for o, _ in OUTILS_DE_CARTE]
)
@pytest.mark.parametrize("carte", [COURS, REVUE, BLOQUEE])
def test_v22_3_carte_ouverte_permise(outil, args, carte):
    b = banc()
    b.post("read_file", "ok")
    permis(b.pre(outil, {**args, "task_id": carte}))


def test_v22_3_la_carte_du_worker_par_l_environnement():
    b = banc(carte_du_worker=FINI)
    b.post("read_file", "ok")
    refuse(b.pre("kanban_heartbeat", {"note": "x"}), "carte_finie")


@pytest.mark.parametrize(
    "outil,args",
    [
        ("kanban_comment", {"task_id": FINI, "body": "note d'histoire"}),
        ("kanban_show", {"task_id": FINI}),
        ("kanban_attachments", {"task_id": FINI}),
        (
            "kanban_create",
            {"title": "suite", "parents": [FINI], "assignee": "general-x"},
        ),
    ],
)
def test_v22_3_lire_commenter_et_ouvrir_une_fille_restent_permis(outil, args):
    b = banc()
    permis(b.pre(outil, args))


def test_v22_3_le_lien_vers_un_enfant_fini_est_refuse():
    b = banc()
    refuse(b.pre("kanban_link", {"parent_id": COURS, "child_id": FINI}), "carte_finie")
    permis(b.pre("kanban_link", {"parent_id": FINI, "child_id": COURS}))


def test_v22_3_carte_inconnue_non_jugee():
    b = banc()
    permis(b.pre("kanban_unblock", {"task_id": "t_inconnue"}))


def test_v22_3_la_carte_lue_comme_objet():
    """Une carte de Hermes est un objet à attributs (`Task`), pas un mapping."""
    from types import SimpleNamespace

    def lire(ident):
        return SimpleNamespace(status="done", body="") if ident == FINI else None

    b = banc(lire_carte=lire)
    refuse(b.pre("kanban_unblock", {"task_id": FINI}), "carte_finie")


def test_v22_3_etats_a_deux_valeurs():
    """Essai de `gardes.carte_finie.etats` : défaut, puis [done]."""
    refuse(banc().pre("kanban_unblock", {"task_id": ARCHIVE}), "carte_finie")
    b = banc({"carte_finie": {"etats": ["done"]}})
    permis(b.pre("kanban_unblock", {"task_id": ARCHIVE}))
    refuse(b.pre("kanban_unblock", {"task_id": FINI}), "carte_finie")


def test_v22_3_outils_a_deux_valeurs():
    """Essai de `gardes.carte_finie.outils` : défaut, puis [kanban_block]."""
    refuse(banc().pre("kanban_schedule", {"task_id": FINI}), "carte_finie")
    b = banc({"carte_finie": {"outils": ["kanban_block"]}})
    permis(b.pre("kanban_schedule", {"task_id": FINI}))
    refuse(
        b.pre("kanban_block", {"task_id": FINI, "kind": "needs_input", "reason": "x"}),
        "carte_finie",
    )


@pytest.mark.parametrize(
    "commande",
    [
        f"hermes kanban unblock {FINI}",
        f"hermes -p general-x kanban edit {FINI} --body autre",
        f"hermes --profile general-x kanban assign {FINI} autre",
        f"hermes --profile=general-x kanban promote {FINI}",
        f"cd /tmp && hermes kanban reopen-review {FINI}",
        f"echo ok; hermes kanban complete {FINI} --result x",
        f"FOO=1 env hermes kanban heartbeat {FINI}",
        f"/opt/bin/hermes kanban claim {FINI}",
        f"hermes kanban link {COURS} {FINI}",
        f"hermes kanban unblock {COURS} {FINI}",
        f"ls\nhermes kanban schedule {FINI} plus tard",
        f'hermes kanban unblock "{FINI}',
    ],
)
def test_v22_3_au_terminal_refuse(commande):
    b = banc()
    refuse(b.pre("terminal", {"command": commande}), "carte_finie")


@pytest.mark.parametrize(
    "commande",
    [
        f"hermes kanban comment {FINI} 'note; avec point-virgule'",
        f"hermes kanban show {FINI}",
        f"hermes kanban link {FINI} {COURS}",
        f"hermes kanban unblock {COURS}",
        f"echo hermes kanban unblock {FINI}",
        f"grep kanban notes.txt && hermes kanban show {FINI}",
        "ls -la",
    ],
)
def test_v22_3_au_terminal_permis(commande):
    b = banc()
    permis(b.pre("terminal", {"command": commande}))


def test_v22_3_le_programme_vient_des_reglages():
    """Essai de `commandes.hermes` : [hermes], puis [herm]."""
    from .montage_v2_2 import reglages_base

    b = banc(reglages=reglages_base(commandes={"hermes": ["herm"]}))
    permis(b.pre("terminal", {"command": f"hermes kanban unblock {FINI}"}))
    refuse(b.pre("terminal", {"command": f"herm kanban unblock {FINI}"}), "carte_finie")


def test_v22_3_verbes_a_deux_valeurs():
    """Essai de `gardes.carte_finie.verbes` : défaut, puis [edit]."""
    b = banc({"carte_finie": {"verbes": ["edit"]}})
    permis(b.pre("terminal", {"command": f"hermes kanban unblock {FINI}"}))
    refuse(
        b.pre("terminal", {"command": f"hermes kanban edit {FINI} --body x"}),
        "carte_finie",
    )


# ------------------------------------------------------------------ V22-4, la revue sans Contrôleur


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"reviewer": ""},
        {"reviewer": "  "},
        {"reviewer": None},
        {"reviewer": "autre"},
        {"reviewer": "general-x"},
    ],
)
def test_v22_4_revue_sans_controleur_refusee(args):
    b = banc()
    b.post("read_file", "ok")
    message = refuse(
        b.pre("kanban_request_review", {"summary": "fait", **args}),
        "revue_sans_controleur",
    )
    assert CTRL in message, "le message nomme le profil du Contrôleur"


def test_v22_4_revue_vers_le_controleur_permise():
    b = banc()
    b.post("read_file", "ok")
    permis(b.pre("kanban_request_review", {"summary": "fait", "reviewer": CTRL}))


def test_v22_4_le_controleur_vient_des_reglages():
    """Essai de `profils.controleur` : ctrl, puis verif."""
    from .montage_v2_2 import reglages_base

    b = banc(
        reglages=reglages_base(profils={"orchestrateur": "orch", "controleur": "verif"})
    )
    b.post("read_file", "ok")
    permis(b.pre("kanban_request_review", {"summary": "fait", "reviewer": "verif"}))
    refuse(
        b.pre("kanban_request_review", {"summary": "fait", "reviewer": CTRL}),
        "revue_sans_controleur",
    )


@pytest.mark.parametrize(
    "commande,attendu",
    [
        (f"hermes kanban request-review {MOI} --summary fait --reviewer {CTRL}", None),
        (f"hermes kanban request-review {MOI} --reviewer={CTRL}", None),
        (f"hermes kanban request-review {MOI} --summary fait", "revue_sans_controleur"),
        (
            f"hermes kanban request-review {MOI} --reviewer autre",
            "revue_sans_controleur",
        ),
    ],
)
def test_v22_4_au_terminal(commande, attendu):
    b = banc()
    resultat = b.pre("terminal", {"command": commande})
    if attendu is None:
        permis(resultat)
    else:
        refuse(resultat, attendu)


# ------------------------------------------------------------------ V22-5, le blocage sans nature


@pytest.mark.parametrize("nature", NATURES)
def test_v22_5_blocage_avec_nature_permis(nature):
    b = banc()
    permis(b.pre("kanban_block", {"reason": "attente", "kind": nature}))


@pytest.mark.parametrize(
    "args", [{}, {"kind": None}, {"kind": ""}, {"kind": "autre"}, {"kind": 3}]
)
def test_v22_5_blocage_sans_nature_refuse(args):
    b = banc()
    message = refuse(
        b.pre("kanban_block", {"reason": "attente", **args}), "blocage_sans_nature"
    )
    for nature in NATURES:
        assert nature in message, "le message liste les natures permises"


def test_v22_5_natures_a_deux_valeurs():
    """Essai de `gardes.blocage.natures` : les quatre, puis [dependency]."""
    permis(banc().pre("kanban_block", {"reason": "x", "kind": "needs_input"}))
    b = banc({"blocage": {"natures": ["dependency"]}})
    refuse(
        b.pre("kanban_block", {"reason": "x", "kind": "needs_input"}),
        "blocage_sans_nature",
    )
    permis(b.pre("kanban_block", {"reason": "x", "kind": "dependency"}))


@pytest.mark.parametrize(
    "commande,attendu",
    [
        (f"hermes kanban block {MOI} il manque une pièce --kind needs_input", None),
        (f"hermes kanban block {MOI} attente --kind=transient", None),
        (f"hermes kanban block {MOI} il manque une pièce", "blocage_sans_nature"),
        (f"hermes kanban block {MOI} attente --kind autre", "blocage_sans_nature"),
    ],
)
def test_v22_5_au_terminal(commande, attendu):
    b = banc()
    resultat = b.pre("terminal", {"command": commande})
    if attendu is None:
        permis(resultat)
    else:
        refuse(resultat, attendu)

"""V2-2, ce qui vaut pour toutes les gardes : V22-1 (l'API), V22-10 (vite, sans jamais lever),
V22-11 (la panne), V22-13 (le flux).

Un rappel `pre_tool_call` qui lève ou dépasse 30 s bloque l'outil (Hermes v0.22.5,
hermes_cli/plugins_dispatch.py:59, :164, :290-293) : chaque rappel rend vite et ne lève jamais.

Spécification : [source privée].
"""

from __future__ import annotations

import inspect
import json
import threading
import time

import pytest

from .montage_v2_2 import (
    CTRL,
    FINI,
    GENERAL,
    MOI,
    ORCH,
    banc,
    cartes_defaut,
    corps,
    module,
    permis,
    reglages_base,
    refuse,
)

IDS = (
    "fin_sans_action",
    "carte_finie",
    "revue_sans_controleur",
    "blocage_sans_nature",
    "ecriture_avant_p5",
    "skill_manage",
    "statut_hors_enumeration",
    "carte_sans_intention",
)

# ------------------------------------------------------------------ V22-1, l'API


def test_v22_1_les_noms_exportes():
    mod = module()
    assert mod.SOURCE == "gardes"
    assert tuple(mod.IDS) == IDS
    signature = inspect.signature(mod.Gardes)
    for nom in ("lire_carte", "profil", "environ", "ecrire_flux"):
        assert signature.parameters[nom].kind is inspect.Parameter.KEYWORD_ONLY, nom
        assert signature.parameters[nom].default is None, nom


def test_v22_1_les_rappels_acceptent_toute_cle_de_hermes():
    b = banc()
    charge = {
        "task_id": "agent-1",
        "session_id": "s",
        "tool_call_id": "c",
        "turn_id": "t",
        "api_request_id": "a",
        "middleware_trace": [],
        "cle_future": 1,
    }
    permis(b.gardes.pre_tool_call(tool_name="read_file", args={"path": "x"}, **charge))
    assert (
        b.gardes.post_tool_call(
            tool_name="read_file",
            args={},
            result="{}",
            status="ok",
            duration_ms=3,
            **charge,
        )
        is None
    )


def test_v22_1_le_task_id_de_hermes_n_est_pas_la_carte():
    """`task_id` du crochet est la tâche de l'agent ; la carte est `args.task_id`, sinon
    `HERMES_KANBAN_TASK`."""
    b = banc()
    refuse(
        b.gardes.pre_tool_call(
            tool_name="kanban_unblock", args={"task_id": FINI}, task_id="agent-1"
        ),
        "carte_finie",
    )
    permis(b.gardes.pre_tool_call(tool_name="kanban_unblock", args={}, task_id=FINI))


def test_v22_1_la_premiere_garde_dans_l_ordre_parle():
    b = banc()
    resultat = b.pre("kanban_request_review", {"summary": "x"})
    refuse(resultat, "fin_sans_action")


def test_v22_1_les_reglages_se_relisent_a_chaque_appel():
    courant = {"r": reglages_base()}
    b = banc(reglages=lambda: courant["r"])
    permis(b.pre("kanban_block", {"reason": "x", "kind": "needs_input"}))
    courant["r"] = reglages_base({"blocage": {"natures": ["dependency"]}})
    refuse(
        b.pre("kanban_block", {"reason": "x", "kind": "needs_input"}),
        "blocage_sans_nature",
    )


# ------------------------------------------------------------------ V22-10, vite, sans jamais lever

ENTREES = [
    {},
    {"tool_name": None},
    {"tool_name": 3, "args": {}},
    {"tool_name": "kanban_block"},
    {"tool_name": "kanban_block", "args": None},
    {"tool_name": "kanban_block", "args": ["kind", "x"]},
    {"tool_name": "kanban_block", "args": "kind=needs_input"},
    {"tool_name": "kanban_complete", "args": {"task_id": 12}},
    {"tool_name": "kanban_complete", "args": {"task_id": ["a"]}},
    {"tool_name": "kanban_request_review", "args": {"reviewer": {"x": 1}}},
    {"tool_name": "kanban_link", "args": {"child_id": None, "parent_id": 5}},
    {"tool_name": "kanban_create", "args": {"body": 12}},
    {"tool_name": "kanban_create", "args": {"body": "---\npatron: [\n---\n"}},
    {"tool_name": "write_file", "args": {"path": None}},
    {"tool_name": "write_file", "args": {"path": "\x00"}},
    {"tool_name": "patch", "args": {"mode": "patch", "patch": None}},
    {"tool_name": "patch", "args": {"mode": "patch", "patch": 7}},
    {"tool_name": "terminal", "args": {"command": None}},
    {"tool_name": "terminal", "args": {"command": ["hermes", "kanban"]}},
    {"tool_name": "terminal", "args": {"command": "hermes kanban"}},
    {"tool_name": "terminal", "args": {"command": "hermes -p"}},
    {"tool_name": "terminal", "args": {"command": "hermes kanban link"}},
    {"tool_name": "skill_manage", "args": None},
    {"tool_name": "store", "args": {"op": None}},
]


def _valide(resultat):
    if resultat is None:
        return
    assert isinstance(resultat, dict) and resultat.get("action") == "block"
    assert isinstance(resultat.get("message"), str) and resultat["message"].strip()


@pytest.mark.parametrize("entree", ENTREES, ids=[str(i) for i in range(len(ENTREES))])
def test_v22_10_entrees_bizarres_sans_lever(entree, tmp_path):
    regle = {
        "outil": "store",
        "quand": {"op": "set_status"},
        "champ": "status",
        "valeurs": ["a"],
    }
    cartes = cartes_defaut(etape_moi=5)
    b = banc({"enumerations": [regle]}, cartes=cartes, espace=tmp_path)
    _valide(b.gardes.pre_tool_call(**entree))
    assert b.gardes.post_tool_call(**entree) is None


def _qui_leve(*_a, **_k):
    raise RuntimeError("panne injectée")


@pytest.mark.parametrize("entree", ENTREES, ids=[str(i) for i in range(len(ENTREES))])
def test_v22_10_pannes_injectees_sans_lever(entree):
    mod = module()
    g = mod.Gardes(
        _qui_leve,
        lire_carte=_qui_leve,
        profil=_qui_leve,
        environ={"HERMES_KANBAN_TASK": MOI},
        ecrire_flux=_qui_leve,
    )
    _valide(g.pre_tool_call(**entree))
    assert g.post_tool_call(**entree) is None


def test_v22_10_environ_qui_leve_sans_lever():
    class Leve(dict):
        def get(self, *_a, **_k):
            raise RuntimeError("environ illisible")

        def __getitem__(self, _k):
            raise RuntimeError("environ illisible")

    mod = module()
    g = mod.Gardes(
        reglages_base(),
        lire_carte=lambda _i: None,
        profil=lambda: GENERAL,
        environ=Leve(),
    )
    _valide(g.pre_tool_call(tool_name="kanban_complete", args={"summary": "x"}))
    assert g.post_tool_call(tool_name="read_file", args={}, status="ok") is None


def _lent(attente: float, rendu=None):
    fin = threading.Event()

    def lire(*_a, **_k):
        fin.wait(attente)
        return rendu

    return lire, fin


def test_v22_10_lecteur_lent_abandonne(tmp_path):
    """Essai de `gardes.delai_s` : 5 (un lecteur de 0,6 s attendu), puis 0.3 (abandonné)."""
    carte = {"status": "running", "body": corps(5)}
    lire, fin = _lent(0.6, carte)
    fin2 = threading.Event()
    attend = banc(lire_carte=lire, espace=tmp_path)
    try:
        refuse(
            attend.pre("write_file", {"path": "/ailleurs/x.py", "content": "x"}),
            "ecriture_avant_p5",
        )
        lire2, fin2 = _lent(3.0, carte)
        court = banc({"delai_s": 0.3}, lire_carte=lire2, espace=tmp_path)
        debut = time.monotonic()
        resultat = court.pre("write_file", {"path": "/ailleurs/x.py", "content": "x"})
        duree = time.monotonic() - debut
        refuse(resultat, "ecriture_avant_p5", panne=True)
        assert duree < 1.3, f"{duree:.2f} s"
    finally:
        fin.set()
        fin2.set()


def test_v22_10_carte_lente_au_terminal(tmp_path):
    lire, fin = _lent(3.0, {"status": "done", "body": ""})
    b = banc({"delai_s": 0.3}, lire_carte=lire)
    try:
        debut = time.monotonic()
        resultat = b.pre("terminal", {"command": f"hermes kanban unblock {FINI}"})
        assert time.monotonic() - debut < 1.3
        refuse(resultat, "carte_finie", panne=True)
    finally:
        fin.set()


def test_v22_10_flux_lent_abandonne():
    ecrire, fin = _lent(3.0)
    b = banc({"delai_s": 0.3}, flux=ecrire)
    try:
        debut = time.monotonic()
        resultat = b.pre("kanban_block", {"reason": "x"})
        assert time.monotonic() - debut < 1.3
        refuse(resultat, "blocage_sans_nature")
    finally:
        fin.set()


def test_v22_10_cinq_cents_appels_en_moins_de_2_5_s(tmp_path):
    b = banc(
        {"enumerations": [{"outil": "store", "champ": "status", "valeurs": ["a"]}]},
        espace=tmp_path,
    )
    appels = [
        ("read_file", {"path": "x"}),
        ("kanban_block", {"reason": "x", "kind": "needs_input"}),
        ("kanban_block", {"reason": "x"}),
        ("terminal", {"command": f"hermes kanban show {FINI} && ls -la"}),
        ("write_file", {"path": str(tmp_path / "x"), "content": "x"}),
        ("skill_manage", {"action": "patch"}),
        ("store", {"status": "b"}),
        ("kanban_create", {"title": "t", "body": corps(9)}),
        ("kanban_unblock", {"task_id": FINI}),
        ("kanban_request_review", {"summary": "x", "reviewer": CTRL}),
    ]
    debut = time.monotonic()
    for i in range(500):
        outil, args = appels[i % len(appels)]
        b.pre(outil, args)
        b.post(outil, "ok", args=args)
    duree = time.monotonic() - debut
    assert duree < 2.5, f"{duree:.2f} s pour 500 appels"


# ------------------------------------------------------------------ V22-11, la panne


def test_v22_11_reglages_illisibles():
    def illisibles():
        raise OSError("empire.yaml illisible")

    b = banc(reglages=illisibles, profil=ORCH)
    refuse(b.pre("skill_manage", {"action": "patch"}), "skill_manage", panne=True)
    b.post("read_file", "ok")
    message = refuse(
        b.pre("kanban_request_review", {"summary": "x", "reviewer": CTRL}),
        "revue_sans_controleur",
        panne=True,
    )
    assert "empire.yaml illisible" in message
    refuse(b.pre("kanban_block", {"reason": "x"}), "blocage_sans_nature")
    permis(b.pre("kanban_block", {"reason": "x", "kind": "needs_input"}))
    permis(b.pre("store", {"op": "set_status", "status": "n-importe"}))
    permis(b.pre("read_file", {"path": "x"}))
    refuse(b.pre("kanban_unblock", {"task_id": FINI}), "carte_finie")
    refuse(
        b.pre("terminal", {"command": f"hermes kanban unblock {FINI}"}), "carte_finie"
    )


def test_v22_11_reglage_refuse_nomme_la_cle():
    b = banc({"delai_s": 0}, profil=ORCH)
    message = refuse(
        b.pre("skill_manage", {"action": "patch"}), "skill_manage", panne=True
    )
    assert "gardes.delai_s" in message


def test_v22_11_lecteur_absent_ou_qui_leve(tmp_path):
    mod = module()
    for lecteur in (None, _qui_leve):
        g = mod.Gardes(
            reglages_base(),
            lire_carte=lecteur,
            profil=lambda: GENERAL,
            environ={
                "HERMES_KANBAN_TASK": MOI,
                "HERMES_KANBAN_WORKSPACE": str(tmp_path),
            },
        )
        refuse(
            g.pre_tool_call(tool_name="kanban_unblock", args={"task_id": FINI}),
            "carte_finie",
            panne=True,
        )
        refuse(
            g.pre_tool_call(
                tool_name="write_file", args={"path": "/ailleurs/x", "content": "x"}
            ),
            "ecriture_avant_p5",
            panne=True,
        )
        # Les gardes qui ne lisent aucune carte jugent encore.
        refuse(
            g.pre_tool_call(tool_name="skill_manage", args={"action": "patch"}),
            "skill_manage",
        )
        refuse(
            g.pre_tool_call(
                tool_name="kanban_create", args={"body": corps(9, texte="x\n")}
            ),
            "carte_sans_intention",
        )
        permis(g.pre_tool_call(tool_name="read_file", args={"path": "x"}))


# ------------------------------------------------------------------ V22-13, le flux

CHAMPS = {"source", "type", "statut", "outil", "profil", "carte"}


def test_v22_13_un_refus_un_evenement():
    b = banc()
    refuse(b.pre("kanban_unblock", {"task_id": FINI}), "carte_finie")
    assert len(b.flux.evenements) == 1
    ev = b.flux.evenements[0]
    assert set(ev) <= CHAMPS
    assert (
        ev["source"] == "gardes"
        and ev["type"] == "carte_finie"
        and ev["statut"] == "bloque"
    )
    assert (
        ev["outil"] == "kanban_unblock"
        and ev["carte"] == FINI
        and ev["profil"] == GENERAL
    )


def test_v22_13_un_refus_de_panne():
    def illisibles():
        raise OSError("x")

    b = banc(reglages=illisibles, profil=GENERAL)
    refuse(b.pre("skill_manage", {"action": "patch"}), "skill_manage", panne=True)
    assert [e["statut"] for e in b.flux.evenements] == ["panne"]
    assert b.flux.evenements[0]["type"] == "skill_manage"


def test_v22_13_aucune_valeur_d_argument(tmp_path):
    marque = "VALEUR-ARGUMENT-0099"
    cartes = cartes_defaut(etape_moi=5)
    b = banc(cartes=cartes, espace=tmp_path / "espace")
    refuse(
        b.pre("write_file", {"path": f"/ailleurs/{marque}.py", "content": marque}),
        "ecriture_avant_p5",
    )
    b.post("read_file", "ok")
    refuse(
        b.pre("kanban_request_review", {"summary": marque, "reviewer": marque}),
        "revue_sans_controleur",
    )
    refuse(
        b.pre("kanban_block", {"reason": marque, "kind": marque}), "blocage_sans_nature"
    )
    assert len(b.flux.evenements) == 3
    for ev in b.flux.evenements:
        assert set(ev) <= CHAMPS
        assert marque not in json.dumps(ev, ensure_ascii=False)


def test_v22_13_un_appel_permis_n_ecrit_rien():
    b = banc()
    permis(b.pre("kanban_block", {"reason": "x", "kind": "needs_input"}))
    permis(b.pre("read_file", {"path": "x"}))
    assert b.flux.evenements == []


def test_v22_13_flux_a_deux_valeurs():
    """Essai de `gardes.flux` : vrai, puis faux."""
    oui = banc()
    refuse(oui.pre("kanban_block", {"reason": "x"}), "blocage_sans_nature")
    assert len(oui.flux.evenements) == 1
    non = banc({"flux": False})
    refuse(non.pre("kanban_block", {"reason": "x"}), "blocage_sans_nature")
    assert non.flux.evenements == []


def test_v22_13_ecrivain_qui_leve_ne_change_rien():
    b = banc(flux=_qui_leve)
    refuse(b.pre("kanban_block", {"reason": "x"}), "blocage_sans_nature")
    permis(b.pre("kanban_block", {"reason": "x", "kind": "transient"}))


def test_v22_13_sans_ecrivain():
    b = banc(flux=None)
    refuse(b.pre("kanban_block", {"reason": "x"}), "blocage_sans_nature")

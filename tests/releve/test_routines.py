"""Les routines : relevé, commandes de décision, et remise comme avant sans double passage."""

from __future__ import annotations

import copy
import fcntl
import json
import os
import subprocess
import sys
import textwrap
import time

import pytest

from empire_harnais.releve import routines as R

from .conftest import JOBS_POSTE, job, octets_jobs


def test_les_champs_de_definition_sont_ceux_de_hermes():
    # cron/job_definition.py:13-18 (v0.22.5)
    assert R.CHAMPS_DEFINITION == frozenset({
        "name", "prompt", "skills", "skill", "model", "provider", "base_url",
        "script", "no_agent", "monitor_script", "monitor_url", "context_from",
        "schedule", "schedule_display", "deliver", "origin", "enabled_toolsets",
        "workdir", "attach_to_session", "reasoning_effort", "failure_deliver",
    })  # fmt: skip


def test_relever_lit_le_fichier_sans_le_toucher(poste):
    chemin = poste / "cron" / "jobs.json"
    avant = chemin.stat().st_mtime_ns
    octets, jobs = R.lire_jobs(chemin)
    assert octets == octets_jobs(JOBS_POSTE)
    assert [j["id"] for j in jobs] == ["aaaaaaaaaa01", "aaaaaaaaaa02", "aaaaaaaaaa03"]
    assert chemin.stat().st_mtime_ns == avant


def test_relever_un_profil_sans_routine():
    assert R.lire_jobs(R.Path("/nexiste/pas/jobs.json")) == (None, [])


def test_rien_n_a_change_rend_l_avant_tel_quel():
    assert R.fusion_retour(JOBS_POSTE, copy.deepcopy(JOBS_POSTE)) == JOBS_POSTE


def test_une_routine_ajoutee_par_la_releve_part():
    present = copy.deepcopy(JOBS_POSTE) + [job("bbbbbbbbbb04", "ajout", "every 2h")]
    assert R.fusion_retour(JOBS_POSTE, present) == JOBS_POSTE


def test_definitions_et_pause_reviennent_si_rien_n_a_tourne():
    present = copy.deepcopy(JOBS_POSTE)
    present[1].update(
        schedule={"kind": "cron", "expr": "0 10 * * *", "display": "0 10 * * *"}
    )
    present[2].update(
        enabled=False, state="paused", paused_at="2026-10-28T19:00:00+01:00"
    )
    assert R.fusion_retour(JOBS_POSTE, present) == JOBS_POSTE


def test_une_routine_qui_a_tourne_garde_son_avancement():
    """Elle a tourné après la relève : remettre l'ancien next_run_at la ferait rejouer
    (rattrapage, cron/jobs.py:937-956), donc son état d'exécution reste celui du présent."""
    present = copy.deepcopy(JOBS_POSTE)
    present[1].update(
        prompt="Prompt modifié",
        last_run_at="2026-10-29T10:00:05+01:00",
        next_run_at="2026-10-30T10:00:00+01:00",
        last_status="ok",
        repeat={"times": None, "completed": 1},
    )
    fusion = R.fusion_retour(JOBS_POSTE, present)
    r = fusion[1]
    assert r["prompt"] == JOBS_POSTE[1]["prompt"]  # définition d'avant
    assert r["last_run_at"] == "2026-10-29T10:00:05+01:00"  # avancement gardé
    assert r["next_run_at"] == "2026-10-30T10:00:00+01:00"
    assert r["repeat"] == {"times": None, "completed": 1}
    assert R.a_tourne(JOBS_POSTE[1], present[1])


def test_une_routine_mise_en_pause_puis_qui_a_tourne_est_reprise_comme_avant():
    present = copy.deepcopy(JOBS_POSTE)
    present[2].update(enabled=False, state="paused", paused_at="x", paused_reason="relève",
                      last_run_at="2026-10-29T08:00:00+01:00")  # fmt: skip
    r = R.fusion_retour(JOBS_POSTE, present)[2]
    assert (r["enabled"], r["state"], r["paused_at"], r["paused_reason"]) == (
        True,
        "scheduled",
        None,
        None,
    )
    assert r["last_run_at"] == "2026-10-29T08:00:00+01:00"


def test_une_routine_terminee_ne_redevient_pas_active():
    avant = [job("cccccccccc01", "unique", "once", repeat={"times": 1, "completed": 0})]
    present = copy.deepcopy(avant)
    present[0].update(enabled=False, state="completed", next_run_at=None,
                      last_run_at="2026-10-29T08:00:00+01:00", repeat={"times": 1, "completed": 1})  # fmt: skip
    r = R.fusion_retour(avant, present)[0]
    assert (
        r["state"] == "completed" and r["enabled"] is False and r["next_run_at"] is None
    )


def test_une_routine_retiree_revient_telle_quelle():
    present = copy.deepcopy(JOBS_POSTE[:2])
    assert R.fusion_retour(JOBS_POSTE, present) == JOBS_POSTE


@pytest.mark.parametrize(
    "decision, attendu",
    [
        ({"decision": "pause", "id": "aaaaaaaaaa03"}, ["-p", "poste", "cron", "pause", "aaaaaaaaaa03"]),
        ({"decision": "modifier", "id": "aaaaaaaaaa02",
          "changements": {"schedule": "0 10 * * *", "skills": ["a", "b"], "no_agent": False}},
         ["-p", "poste", "cron", "edit", "aaaaaaaaaa02", "--schedule", "0 10 * * *",
          "--skill", "a", "--skill", "b", "--agent"]),
        ({"decision": "ajouter", "nom": "ajout", "schedule": "every 2h", "prompt": "P",
          "deliver": "local"},
         ["-p", "poste", "cron", "create", "every 2h", "P", "--name", "ajout",
          "--deliver", "local", "--paused", "--paused-reason", "relève C3-x : en pause jusqu'à la reprise"]),
        ({"decision": "garder", "id": "aaaaaaaaaa01"}, None),
    ],
)  # fmt: skip
def test_chaque_decision_donne_sa_commande_hermes(decision, attendu):
    from empire_harnais.releve.manifeste import Decision

    assert R.argv_decision("poste", Decision.depuis(decision), "C3-x") == attendu


def test_ecrire_rend_les_octets_d_avant_quand_rien_n_a_tourne(poste):
    chemin = poste / "cron" / "jobs.json"
    octets_avant = chemin.read_bytes()
    chemin.write_bytes(octets_jobs(JOBS_POSTE[:1], updated_at="autre"))
    identique, retirees = R.remettre_comme_avant(chemin, octets_avant, attente_s=5)
    assert identique is True and retirees == []
    assert chemin.read_bytes() == octets_avant
    assert chemin.stat().st_mode & 0o777 == 0o600


def test_ecrire_serialise_comme_hermes_quand_il_faut_fusionner(poste):
    chemin = poste / "cron" / "jobs.json"
    octets_avant = chemin.read_bytes()
    autre = copy.deepcopy(JOBS_POSTE)
    autre[0]["last_run_at"] = "2026-10-29T08:00:00+01:00"
    chemin.write_bytes(octets_jobs(autre + [job("bbbbbbbbbb04", "ajout", "every 2h")]))
    identique, retirees = R.remettre_comme_avant(chemin, octets_avant, attente_s=5)
    assert identique is False and retirees == ["bbbbbbbbbb04"]
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    assert donnees["jobs"] == autre and set(donnees) == {"jobs", "updated_at"}
    assert chemin.read_text(encoding="utf-8").startswith('{\n  "jobs": [\n')


def test_ecrire_attend_le_verrou_de_hermes(poste):
    """Le verrou de Hermes : flock exclusif sur cron/.jobs.lock (cron/jobs.py:250-252, 290-341).
    Un autre processus le tient 1,5 s : l'écriture attend qu'il le rende."""
    verrou = poste / "cron" / ".jobs.lock"
    script = textwrap.dedent(f"""
        import fcntl, sys, time
        f = open({str(verrou)!r}, "a+")
        fcntl.flock(f, fcntl.LOCK_EX)
        print("tenu", flush=True)
        time.sleep(1.5)
    """)
    tiers = subprocess.Popen(
        [sys.executable, "-c", script], stdout=subprocess.PIPE, text=True
    )
    assert tiers.stdout.readline().strip() == "tenu"
    debut = time.monotonic()
    chemin = poste / "cron" / "jobs.json"
    R.remettre_comme_avant(chemin, chemin.read_bytes(), attente_s=10)
    assert time.monotonic() - debut >= 1.0
    tiers.wait(timeout=10)


def test_ecrire_renonce_si_le_verrou_reste_tenu(poste):
    verrou = poste / "cron" / ".jobs.lock"
    with open(verrou, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        pid = os.fork()
        if pid == 0:  # l'enfant essaie d'écrire pendant que le parent tient le verrou
            try:
                chemin = poste / "cron" / "jobs.json"
                R.remettre_comme_avant(chemin, chemin.read_bytes(), attente_s=0.3)
            except R.VerrouOccupe:
                os._exit(7)
            os._exit(0)
        _, statut = os.waitpid(pid, 0)
    assert os.waitstatus_to_exitcode(statut) == 7


def test_un_profil_sans_routine_reste_sans_dossier_cron(tmp_path):
    chemin = tmp_path / "profil" / "cron" / "jobs.json"
    (tmp_path / "profil").mkdir()
    assert R.remettre_comme_avant(chemin, None, attente_s=1) == (True, [])
    assert not (tmp_path / "profil" / "cron").exists()


# Au tir, Hermes pose last_dispatch (cron/jobs.py:3280-3296), avance next_run_at avant toute
# réclamation (cron/scheduler_tick.py:62-73), puis pose fire_claim (cron/jobs.py:2716-2781) ;
# une routine unique porte run_claim (cron/jobs.py:3264-3275) ; `cron run` pose manual_run_at
# (cron/jobs.py:2181-2203). La complétion est jetée si fire_claim a changé de propriétaire
# (cron/jobs.py:2463-2468).
RECLAMATION = {"at": "2026-10-29T09:00:01+01:00", "by": "hote:4242:0f0f0f0f"}


def test_une_routine_en_cours_garde_sa_reclamation_et_son_avancement():
    present = copy.deepcopy(JOBS_POSTE)
    present[0].update(
        fire_claim=RECLAMATION,
        next_run_at="2026-10-29T15:00:00+01:00",
        last_dispatch={"scheduled_at": "2026-10-29T09:00:00+01:00", "dispatched_at": "2026-10-29T09:00:01+01:00"},
    )  # fmt: skip
    r = R.fusion_retour(JOBS_POSTE, present)[0]
    assert r["fire_claim"] == RECLAMATION
    assert r["next_run_at"] == "2026-10-29T15:00:00+01:00"
    assert R.a_tourne(JOBS_POSTE[0], present[0])


@pytest.mark.parametrize(
    "trace",
    [
        {"fire_claim": RECLAMATION},
        {"run_claim": {"at": "2026-10-29T09:00:01+01:00", "by": "hote:4242"}},
        {"next_run_at": "2026-10-29T15:00:00+01:00"},
        {"last_dispatch": {"scheduled_at": "2026-10-29T09:00:00+01:00"}},
        {"manual_run_at": "2026-10-29T08:30:00+01:00", "next_run_at": "2026-10-29T08:30:00+01:00"},
    ],
)
def test_chaque_trace_du_planificateur_compte_comme_un_passage(trace):
    present = copy.deepcopy(JOBS_POSTE[0])
    present.update(trace)
    assert R.a_tourne(JOBS_POSTE[0], present)
    r = R.fusion_retour(JOBS_POSTE[:1], [present])[0]
    assert all(r.get(k) == v for k, v in trace.items())


def test_un_horaire_change_par_la_releve_revient_tel_quel():
    """`cron edit --schedule` recalcule next_run_at (cron/jobs.py:2055-2065) : sans autre trace
    du planificateur, ce n'est pas un passage, et l'enregistrement d'avant revient."""
    present = copy.deepcopy(JOBS_POSTE)
    present[1].update(
        schedule={"kind": "cron", "expr": "0 10 * * *", "display": "0 10 * * *"},
        schedule_display="0 10 * * *", next_run_at="2026-10-29T10:00:00+01:00",
    )  # fmt: skip
    assert not R.a_tourne(JOBS_POSTE[1], present[1])
    assert R.fusion_retour(JOBS_POSTE, present) == JOBS_POSTE

"""Les routines d'un profil à la relève : relevé, commandes des décisions, retour comme avant.

Faits Hermes v0.22.5 (code installé) :
- le magasin est `<profil>/cron/jobs.json`, `{"jobs": [...], "updated_at": ...}`, sérialisé
  `indent=2, ensure_ascii=False` (cron/jobs.py:1531-1538), en mode 0600 (cron/jobs.py:582-586) ;
- toute écriture passe sous un verrou exclusif `flock` sur `cron/.jobs.lock`
  (cron/jobs.py:250-252, 290-341), que Hermes attend 30 s au plus (cron/jobs.py:110-113) ;
- Hermes sépare les champs écrits par l'auteur (JOB_DEFINITION_FIELDS) de l'état que le
  planificateur fait avancer (cron/job_definition.py:1-18) ; `last_run_at` et
  `repeat.completed` avancent à chaque passage (cron/jobs.py:2439-2445) ;
- une occurrence passée est rejouée au tic suivant (rattrapage, cron/jobs.py:937-956), et
  `resume` garde un next_run_at passé comme dû (cron/jobs.py:2141-2178) ;
- au tir, avant d'exécuter, Hermes pose last_dispatch (cron/jobs.py:3280-3296), avance
  next_run_at (cron/scheduler_tick.py:62-73), puis pose fire_claim (cron/jobs.py:2716-2781) ;
  une routine unique porte run_claim (cron/jobs.py:3264-3275), `cron run` pose manual_run_at
  (cron/jobs.py:2181-2203) ; à la fin, il jette la complétion si fire_claim a changé de
  propriétaire (cron/jobs.py:2463-2468) et efface les réclamations (cron/jobs.py:2367-2371).
D'où la règle du retour : une routine qui n'a ni tourné ni été tirée depuis la relève reprend
son enregistrement d'avant, octet pour octet ; une routine tirée (même en cours) reprend sa
définition et sa pause d'avant mais garde son avancement et ses réclamations, sinon remettre
l'ancien next_run_at, déjà passé, la ferait tourner deux fois. Le fichier se relit, se fusionne
et s'écrit sous un seul verrou, comme chez Hermes (cron/jobs.py:290-341).
"""

from __future__ import annotations

import contextlib
import copy
import datetime as dt
import fcntl
import json
import os
import time
from pathlib import Path
from typing import Any

from empire_harnais.releve.manifeste import OPTIONS_AJOUT, OPTIONS_EDIT, Decision

# cron/job_definition.py:13-18 (v0.22.5).
CHAMPS_DEFINITION = frozenset({
    "name", "prompt", "skills", "skill", "model", "provider", "base_url",
    "script", "no_agent", "monitor_script", "monitor_url", "context_from",
    "schedule", "schedule_display", "deliver", "origin", "enabled_toolsets",
    "workdir", "attach_to_session", "reasoning_effort", "failure_deliver",
})  # fmt: skip
# Ce que le retour remet comme avant : la définition, et `interpreter`, que la relève pose par
# `cron edit --interpreter` (B1, M8-3) et que Hermes écrit au magasin (cron/jobs.py:1754, 1911)
# sans le ranger dans sa définition (cron/job_definition.py:13-18).
CHAMPS_RETOUR = CHAMPS_DEFINITION | {"interpreter"}
# Ce que pause et reprise écrivent (cron/jobs.py:2128-2138, 2173-2178).
CHAMPS_PAUSE = ("enabled", "state", "paused_at", "paused_reason")
# États terminaux (cron/jobs.py:554-556) : une routine finie ne redevient pas active.
TERMINAUX = frozenset({"completed", "error"})
# Ce que seul le planificateur écrit, au tir ou à la fin d'un passage (voir l'en-tête).
TRACES_DE_TIR = (
    "last_run_at",
    "last_dispatch",
    "fire_claim",
    "run_claim",
    "manual_run_at",
)


class VerrouOccupe(RuntimeError):
    """Le verrou des routines de Hermes est resté tenu au-delà de l'attente réglée."""


def lire_jobs(chemin: Path) -> tuple[bytes | None, list[dict[str, Any]]]:
    """(octets du fichier, routines) ; (None, []) quand le profil n'a pas de jobs.json."""
    try:
        octets = Path(chemin).read_bytes()
    except FileNotFoundError:
        return None, []
    donnees = json.loads(octets.decode("utf-8"))
    jobs = donnees.get("jobs", []) if isinstance(donnees, dict) else donnees
    return octets, [j for j in jobs if isinstance(j, dict)]


def _repeat(job: dict[str, Any]) -> dict[str, Any]:
    r = job.get("repeat")
    return r if isinstance(r, dict) else {}


def a_tourne(avant: dict[str, Any], present: dict[str, Any]) -> bool:
    """La routine a-t-elle tourné, ou été tirée (même en cours), depuis le relevé d'avant ?

    next_run_at avance au tir, avant toute réclamation ; la relève ne le change qu'en changeant
    l'horaire (`cron edit --schedule` le recalcule, cron/jobs.py:2055-2065) : un next_run_at
    changé sous le même horaire est donc un tir."""
    if any(avant.get(k) != present.get(k) for k in TRACES_DE_TIR):
        return True
    if _repeat(avant).get("completed") != _repeat(present).get("completed"):
        return True
    return avant.get("next_run_at") != present.get("next_run_at") and avant.get(
        "schedule"
    ) == present.get("schedule")


def _retour(a: dict[str, Any], p: dict[str, Any]) -> dict[str, Any]:
    r = copy.deepcopy(p)
    for champ in CHAMPS_RETOUR:
        if champ in a:
            r[champ] = copy.deepcopy(a[champ])
        else:
            r.pop(champ, None)
    r["repeat"] = {
        "times": _repeat(a).get("times"),
        "completed": _repeat(p).get("completed", 0),
    }
    if p.get("state") not in TERMINAUX:
        r.update({k: copy.deepcopy(a.get(k)) for k in CHAMPS_PAUSE})
    return r


def fusion_retour(avant: list[dict], present: list[dict]) -> list[dict]:
    """Les routines remises comme avant : celles qu'a ajoutées la relève partent."""
    presents = {j.get("id"): j for j in present}
    resultat = []
    for a in avant:
        p = presents.get(a.get("id"))
        resultat.append(
            copy.deepcopy(a) if p is None or not a_tourne(a, p) else _retour(a, p)
        )
    return resultat


@contextlib.contextmanager
def verrou(dossier_cron: Path, attente_s: float):
    """Le verrou de Hermes sur cron/.jobs.lock, pris comme lui (flock exclusif, sans bloquer)."""
    dossier_cron.mkdir(parents=True, exist_ok=True)
    with open(dossier_cron / ".jobs.lock", "a+", encoding="utf-8") as f:
        fin = time.monotonic() + attente_s
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= fin:
                    raise VerrouOccupe(
                        f"verrou des routines tenu ({dossier_cron / '.jobs.lock'})"
                    ) from None
                time.sleep(0.1)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _remplacer(chemin: Path, octets: bytes, mode: int) -> None:
    tmp = chemin.parent / f".jobs_releve_{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        f.write(octets)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, chemin)
    fd = os.open(chemin.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _ecrire(chemin: Path, jobs: list[dict], octets_avant: bytes | None) -> bool:
    """Écrit les routines (verrou déjà tenu) ; rend True si l'état d'avant revient tel quel."""
    identique = lire_jobs_octets(octets_avant) == jobs
    if identique and octets_avant is None:
        chemin.unlink(missing_ok=True)  # le profil n'avait pas de jobs.json
        return True
    if identique:
        octets = octets_avant
    else:
        maintenant = dt.datetime.now().astimezone().isoformat()
        texte = json.dumps(
            {"jobs": jobs, "updated_at": maintenant}, indent=2, ensure_ascii=False
        )
        octets = texte.encode("utf-8")
    mode = chemin.stat().st_mode & 0o777 if chemin.exists() else 0o600
    _remplacer(chemin, octets, mode)
    return identique


def remettre_comme_avant(
    chemin: Path, octets_avant: bytes | None, attente_s: float
) -> tuple[bool, list[str]]:
    """Relit les routines présentes, les fusionne avec celles d'avant et écrit le résultat, le
    tout sous le verrou de Hermes (cron/jobs.py:290-341), pour qu'aucun tir ne passe entre la
    lecture et l'écriture. Rend (état d'avant revenu tel quel, routines retirées)."""
    chemin = Path(chemin)
    avant = lire_jobs_octets(octets_avant)
    if octets_avant is None and not chemin.exists():
        return True, []  # ni avant ni maintenant : rien à écrire, pas même le verrou
    with verrou(chemin.parent, attente_s):
        actuelles = lire_jobs(chemin)[1]
        fusion = fusion_retour(avant, actuelles)
        identique = _ecrire(chemin, fusion, octets_avant)
    retirees = sorted({j.get("id") for j in actuelles} - {j.get("id") for j in fusion})
    return identique, retirees


def lire_jobs_octets(octets: bytes | None) -> list[dict]:
    if octets is None:
        return []
    donnees = json.loads(octets.decode("utf-8"))
    return donnees.get("jobs", []) if isinstance(donnees, dict) else donnees


def _options(valeurs: dict[str, Any], table: dict[str, str | None]) -> list[str]:
    argv: list[str] = []
    for cle, valeur in valeurs.items():
        if cle not in table:
            continue
        option = table[cle]
        if option is None:  # no_agent : --no-agent ou --agent
            argv.append("--no-agent" if valeur else "--agent")
        elif isinstance(valeur, list):
            for v in valeur:
                argv += [option, str(v)]
        else:
            argv += [option, str(valeur)]
    return argv


def argv_decision(profil: str, d: Decision, fiche: str) -> list[str] | None:
    """La commande `hermes` d'une décision ; None pour « garder »."""
    if d.decision == "garder":
        return None
    if d.decision == "pause":
        return ["-p", profil, "cron", "pause", str(d.id)]
    if (
        d.decision == "supprimer"
    ):  # hermes_cli/subcommands/cron.py:168-170 (remove, rm, delete)
        return ["-p", profil, "cron", "remove", str(d.id)]
    if d.decision == "modifier":
        return [
            "-p",
            profil,
            "cron",
            "edit",
            str(d.id),
            *_options(d.changements, OPTIONS_EDIT),
        ]
    a = d.ajout
    argv = ["-p", profil, "cron", "create", str(a["schedule"])]
    if a.get("prompt"):
        argv.append(str(a["prompt"]))
    argv += _options({k: a[k] for k in OPTIONS_AJOUT if k in a}, OPTIONS_AJOUT)
    # Une routine naît en pause (la spécification, corrections de J0 : --paused, sans course).
    return argv + [
        "--paused",
        "--paused-reason",
        f"relève {fiche} : en pause jusqu'à la reprise",
    ]


def argv_reprise(profil: str, ident: str) -> list[str]:
    return ["-p", profil, "cron", "resume", ident]

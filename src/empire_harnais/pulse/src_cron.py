"""Deux sources de tirs planifiés : les routines Hermes de chaque profil et la crontab.

Routines : `<profil>/cron/jobs.json`, lu en lecture seule (Hermes v0.22.5, cron/jobs.py:77-90).
Champs lus : id, name, schedule, schedule_display, enabled, state, paused_at, no_agent,
script, monitor_script, monitor_url, model, skills, deliver, workdir (cron/jobs.py:1868-1905).
Le prompt, l'origine et les erreurs ne sont jamais lus dans le catalogue.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.pulse.masque import (
    masquer_cible,
    masquer_formes,
    masquer_motifs,
    masquer_texte,
)
from empire_harnais.pulse.reglages import abreger

CADENCE_CRON = re.compile(
    r"^\s*((?:@(?:reboot|yearly|annually|monthly|weekly|daily|midnight|hourly))"
    r"|(?:\S+\s+\S+\s+\S+\s+\S+\s+\S+))\s+(\S.*)$"
)
CHAMP_NUM = re.compile(r"^[\d*?][\d*/,\-LW#?]*$")
CHAMP_NOM = re.compile(r"^[\d*?][\d*/,\-LW#?]*$|^[A-Za-z]{3}(?:[-,][A-Za-z]{3})*$")
SCRIPT = re.compile(r"(?:^|[\s'\"=])((?:~|/)?[\w./~-]*\.(?:py|sh|bash|zsh|js|rb|pl))\b")
MODULE = re.compile(r"\s-m\s+([\w.]+)")


# ---------------------------------------------------------------- routines Hermes


def lire_jobs(fichier: Path) -> list[dict[str, Any]]:
    """Les routines d'un jobs.json (forme `{"jobs": [...]}` ou liste)."""
    if not fichier.is_file():
        return []
    donnees = json.loads(fichier.read_text(encoding="utf-8-sig"))
    jobs = donnees.get("jobs") if isinstance(donnees, dict) else donnees
    return [j for j in jobs or [] if isinstance(j, dict)]


def etat_job(job: dict[str, Any]) -> str:
    """L'état comme Hermes l'affiche (cron/jobs.py:527-552, effective_job_state)."""
    stocke = str(job.get("state") or "").strip()
    pause = stocke == "paused" or bool(job.get("paused_at"))
    if stocke == "completed":
        return "termine"
    if not job.get("enabled", True):
        return "en_pause" if pause or not stocke else "desactive"
    return "actif"


def modele_du_profil(dossier: Path) -> str | None:
    """Modèle par défaut d'un profil : cron.model, puis model.default (cron/scheduler.py:1626-1655)."""
    fichier = dossier / "config.yaml"
    if not fichier.is_file():
        return None
    with open(fichier, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cron = cfg.get("cron") if isinstance(cfg.get("cron"), dict) else {}
    if cron.get("model"):
        return str(cron["model"])
    modele = cfg.get("model")
    if isinstance(modele, str):
        return modele
    if isinstance(modele, dict):
        nom = modele.get("default") or modele.get("model") or modele.get("name")
        return str(nom) if nom else None
    return None


def _appel(job: dict[str, Any]) -> tuple[str, str | None]:
    """(appel_modele, garde) : no_agent = jamais ; monitor ou script = si le garde le décide."""
    if job.get("no_agent"):
        return "non", None
    monitor = job.get("monitor_script") or job.get("monitor_url")
    if monitor:
        return "si_garde", masquer_motifs(f"monitor {monitor}")
    if job.get("script"):
        return "si_garde", f"script {job['script']} (wakeAgent)"
    return "oui", None


def _lance(job: dict[str, Any]) -> str:
    if job.get("no_agent"):
        return f"script {job.get('script')}"
    skills = job.get("skills") or ([job["skill"]] if job.get("skill") else [])
    texte = "agent"
    if skills:
        texte += " (skills : " + ", ".join(skills) + ")"
    if job.get("script"):
        texte += f", script de pré-vérification {job['script']}"
    return texte


def planification(schedule: Any) -> dict[str, Any] | None:
    """La planification d'une routine, tirée de `schedule` (cron/jobs.py:776-780, :828, :845) :
    un intervalle de N minutes, une expression cron ou un tir unique ; None pour toute autre
    forme (J3, C4-4). Pulse s'en sert pour juger un déclencheur muet (pulse/chiffrage.py)."""
    if not isinstance(schedule, dict):
        return None
    genre = schedule.get("kind")
    if genre == "interval":
        minutes = schedule.get("minutes")
        if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0:
            return {"genre": "interval", "minutes": minutes}
    elif genre == "cron":
        expr = schedule.get("expr")
        if isinstance(expr, str) and expr.strip():
            return {"genre": "cron", "expr": expr}
    elif genre == "once":
        return {"genre": "once"}
    return None


def scripts_du_job(job: dict[str, Any]) -> list[str]:
    noms = [job.get("script"), job.get("monitor_script")]
    return sorted({n for n in noms if isinstance(n, str) and n.strip()})


def declencheur_job(
    job: dict[str, Any], profil: str, dossier: Path, modele_profil: str | None
) -> dict[str, Any]:
    appel, garde = _appel(job)
    schedule = job.get("schedule") or {}
    cadence = (
        job.get("schedule_display")
        or schedule.get("display")
        or schedule.get("expr")
        or "?"
    )
    fichier = dossier / "cron" / "jobs.json"
    modele = None
    if appel != "non":
        modele = job.get("model") or (
            f"{modele_profil} (défaut du profil)" if modele_profil else None
        )
    return {
        "id": f"cron_hermes:{profil}:{job.get('id')}",
        "categorie": "cron_hermes",
        "profil": profil,
        "nom": job.get("name") or job.get("id"),
        "cadence": str(cadence),
        "lance": _lance(job),
        "appel_modele": appel,
        "modele": modele,
        "garde": garde,
        "etat": etat_job(job),
        "sans_agent": bool(job.get("no_agent")),
        "livraison": masquer_cible(job.get("deliver") or "local"),
        "scripts": scripts_du_job(job),
        "preuve": f"{abreger(fichier)}, routine {job.get('id')}",
        "au_releve": True,
        "planification": planification(schedule),
    }


def recenser_routines(profils: dict[str, Path]) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    for profil, dossier in profils.items():
        modele = modele_du_profil(dossier)
        for job in lire_jobs(dossier / "cron" / "jobs.json"):
            sortie.append(declencheur_job(job, profil, dossier, modele))
    return sortie


# ---------------------------------------------------------------- crontab


def _champs_valides(champs: list[str]) -> bool:
    """Minute, heure, jour : nombres ou jokers ; mois et jour de semaine : aussi des noms."""
    return all(CHAMP_NUM.match(c) for c in champs[:3]) and all(
        CHAMP_NOM.match(c) for c in champs[3:]
    )


def analyser_ligne(ligne: str) -> dict[str, Any] | None:
    """Une ligne de crontab : (cadence, commande, etat), ou None si ce n'est pas un tir."""
    brute = ligne.strip()
    if not brute or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", brute):
        return None
    etat = "actif"
    if brute.startswith("#"):
        etat = "commente"
        brute = re.sub(r"^#+\s*(\[[^\]]*\]\s*)?", "", brute)
    m = CADENCE_CRON.match(brute)
    if not m:
        return None
    cadence, commande = m.group(1), m.group(2).strip()
    if not cadence.startswith("@") and not _champs_valides(cadence.split()):
        return None
    return {"cadence": " ".join(cadence.split()), "commande": commande, "etat": etat}


def cible_commande(commande: str) -> str:
    """Ce que lance la commande : `-m module`, sinon le premier script, sinon le premier mot."""
    m = MODULE.search(commande)
    if m:
        return m.group(1)
    s = SCRIPT.search(commande)
    if s:
        return s.group(1)
    return commande.split()[0] if commande.split() else "?"


def chemins_scripts(commande: str) -> list[str]:
    """Les scripts nommés par chemin dans une commande (pour la catégorie scripts)."""
    return [s for s in SCRIPT.findall(commande) if s.startswith(("/", "~"))]


def variables_crontab(texte: str) -> list[str]:
    noms = re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)=", texte, flags=re.MULTILINE)
    return sorted(set(noms))


def recenser_crontab(texte: str, motifs_secrets: list[str]) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    vus: dict[str, int] = {}
    for numero, ligne in enumerate(texte.splitlines(), start=1):
        analyse = analyser_ligne(ligne)
        if not analyse:
            continue
        # Le nom, l'identifiant et les scripts se lisent après le masque des formes fixes : le
        # motif des scripts lirait `x.sh` dans `://u:p'x.sh@hôte` (second tour du 27/11).
        lue = masquer_formes(analyse["commande"])
        cible = cible_commande(lue)
        base = Path(cible).name if "/" in cible else cible
        vus[base] = vus.get(base, 0) + 1
        ident = base if vus[base] == 1 else f"{base}#{vus[base]}"
        commande = masquer_texte(analyse["commande"], motifs_secrets)
        sortie.append(
            {
                "id": f"crontab:{ident}",
                "categorie": "crontab",
                "profil": None,
                "nom": base,
                "cadence": analyse["cadence"],
                "lance": commande,
                "appel_modele": "non",
                "modele": None,
                "garde": None,
                "etat": analyse["etat"],
                "scripts": chemins_scripts(lue),
                "preuve": f"crontab -l, ligne {numero}",
                "au_releve": True,
            }
        )
    return sortie

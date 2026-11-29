"""Les tâches internes de la passerelle, trouvées dans le code installé de Hermes.

Relevés dans le code, en lecture seule (Hermes v0.22.5) :
- les corvées de `_start_gateway_housekeeping` (gateway/run.py:4498-4549) : tuples
  `(n, "Libellé", ...)`, `n` tics d'un intervalle de 60 s par défaut ;
- les veilleurs `_PRE_RECONNECT_WATCHERS` et `_POST_RECONNECT_WATCHERS`
  (gateway/run_startup.py:1584-1590) ;
- tous les `_spawn_supervised(fabrique, "nom")` de gateway/*.py, sur plusieurs lignes
  (code_passerelle.supervisees) : hosted_room_worker, process_watcher:<session>,
  runtime_downgrade_watcher, scale_to_zero_watcher, drain_control_watcher
  (gateway/run_startup.py:1507-1623), platform_reconnect_watcher (gateway/run_adapters.py:683),
  unmanaged_idle_exit_watcher (gateway/run_idle_exit.py:224) ;
- les `create_task(` des fonctions de démarrage (code_passerelle.demarrage), dont la reprise
  automatique des sessions (gateway/run_startup.py:600-646) ;
- le ticker des routines : `SupervisedTickerThread(cron_provider.start, ...)`
  (gateway/run_bootstrap.py:426), intervalle de `InProcessCronScheduler.start`
  (cron/scheduler_provider.py:438-439) ;
- les tâches déclarées dans `pulse.passerelle.supplementaires`, retrouvées par motif.
Les adaptateurs de messagerie viennent de `gateway_state.json` (état par profil).
Une tâche du code absente de `pulse.passerelle.taches` sort « inconnu ».
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from empire_harnais.pulse.code_passerelle import (
    demarrage,
    ligne,
    lire,
    sources_gateway,
    supervisees,
)
from empire_harnais.pulse.reglages import PROFIL_RACINE, abreger

CORVEE = re.compile(r"\((\d+),\s*(?:\"([^\"]+)\"|([A-Z_][A-Z0-9_]*))\s*,")
CONSTANTE = re.compile(r"^([A-Z_][A-Z0-9_]*)\s*=\s*\"([^\"]+)\"", re.MULTILINE)
VEILLEURS = re.compile(r"_(?:PRE|POST)_RECONNECT_WATCHERS\s*=\s*\(([^)]*)\)", re.DOTALL)
INTERVALLE_DEF = re.compile(
    r"def (_?[a-z_]+)\((?:self|runner)?,?\s*\*?,?\s*(?:interval|poll_s):\s*\w+\s*=\s*([\w.]+)"
)
INTERVALLE_HK = re.compile(
    r"def _start_gateway_housekeeping\((?:[^)]*?)interval:\s*int\s*=\s*(\d+)", re.DOTALL
)
ANCIEN_TICKER = re.compile(
    r"def _start_cron_ticker\((?:[^)]*?)interval:\s*int\s*=\s*(\d+)", re.DOTALL
)
INTERVALLE_START = re.compile(r"def start\((?:[^)]*?)\binterval=(\d+)", re.DOTALL)
NUMERO = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*([\d.]+)", re.MULTILINE)
DEF = re.compile(r"(?:async )?def (_?[a-z_]+)\(")


def _secondes(valeur: str | None) -> str | None:
    return None if valeur is None else valeur.removesuffix(".0")


def corvees(code: Path) -> tuple[list[dict[str, Any]], int]:
    """Les corvées de la passerelle et l'intervalle d'un tic, lus dans gateway/run.py."""
    texte = lire(code / "gateway" / "run.py")
    i = texte.find("def _start_gateway_housekeeping(")
    if i < 0:
        return [], 0
    j = texte.find("    queue_watch = None", i)
    bloc = texte[i : j if j > 0 else len(texte)]
    m = INTERVALLE_HK.search(bloc)
    constantes: dict[str, str] = {}
    for f in sources_gateway(code):
        for nom, valeur in CONSTANTE.findall(lire(f)):
            constantes.setdefault(nom, valeur)
    sortie = []
    for c in CORVEE.finditer(bloc):
        libelle = c.group(2) or constantes.get(c.group(3) or "", c.group(3))
        lieu = f"gateway/run.py:{ligne(texte, i + c.start())}"
        sortie.append({"nom": libelle, "tics": int(c.group(1)), "lieu": lieu})
    return sortie, int(m.group(1)) if m else 60


def _definitions(code: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Intervalle déclaré par chaque fonction de gateway/, et le fichier:ligne de sa définition."""
    intervalles: dict[str, str] = {}
    lieux: dict[str, str] = {}
    for fichier in sources_gateway(code):
        texte = lire(fichier)
        nombres = dict(NUMERO.findall(texte))
        for m in INTERVALLE_DEF.finditer(texte):
            intervalles.setdefault(m.group(1), nombres.get(m.group(2), m.group(2)))
        for m in DEF.finditer(texte):
            lieux.setdefault(
                m.group(1), f"gateway/{fichier.name}:{ligne(texte, m.start())}"
            )
    return intervalles, lieux


def _cadence(intervalle: str | None) -> str:
    return (
        f"toutes les {intervalle} s" if intervalle else "boucle propre (voir le code)"
    )


def veilleurs(code: Path) -> list[dict[str, Any]]:
    """Veilleurs des deux tuples, puis chaque tâche supervisée nommée de gateway/*.py."""
    texte = lire(code / "gateway" / "run_startup.py")
    intervalles, lieux = _definitions(code)
    sortie = []
    for m in VEILLEURS.finditer(texte):
        for nom in re.findall(r"\"(_[a-z_]+)\"", m.group(1)):
            sortie.append(
                {
                    "nom": nom.lstrip("_"),
                    "cadence": _cadence(_secondes(intervalles.get(nom))),
                    "lieu": lieux.get(nom, "gateway/run_startup.py"),
                }
            )
    for t in supervisees(code):
        fonction = t["fonction"] or ""
        defini = lieux.get(fonction)
        lieu = t["lieu"] + (f" (lance {fonction}, {defini})" if defini else "")
        sortie.append(
            {
                "nom": t["nom"],
                "cadence": _cadence(_secondes(intervalles.get(fonction))),
                "lieu": lieu,
            }
        )
    return sortie


def taches_de_demarrage(code: Path, reglage: dict[str, Any]) -> list[dict[str, Any]]:
    """Les tâches lancées par `create_task(` dans les fonctions de démarrage."""
    return [
        {
            "nom": t["nom"],
            "cadence": "lancée au démarrage (voir le code)",
            "lieu": f"{t['lieu']} ({t['fonction']} lance {t['coroutine']})",
        }
        for t in demarrage(code, reglage)
    ]


def ticker(code: Path) -> tuple[int, str] | None:
    """Intervalle et lieu du ticker des routines dans la passerelle."""
    amorce = lire(code / "gateway" / "run_bootstrap.py")
    fournisseur = lire(code / "cron" / "scheduler_provider.py")
    i, k = (
        amorce.find("SupervisedTickerThread("),
        fournisseur.find("class InProcessCronScheduler"),
    )
    m = INTERVALLE_START.search(fournisseur, k) if k >= 0 else None
    if i >= 0 and m:
        lieu = (
            f"gateway/run_bootstrap.py:{ligne(amorce, i)} ; "
            f"cron/scheduler_provider.py:{ligne(fournisseur, m.start())}"
        )
        return int(m.group(1)), lieu
    ancien = ANCIEN_TICKER.search(lire(code / "gateway" / "run.py"))
    return (
        (int(ancien.group(1)), "gateway/run.py:_start_cron_ticker") if ancien else None
    )


def supplementaires(
    code: Path, declarees: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Tâches déclarées par fichier et motif : retrouvées dans le code, ou « introuvable »."""
    sortie = []
    for d in declarees or []:
        texte = lire(code / d["fichier"])
        i = texte.find(d["motif"])
        lieu = (
            f"{d['fichier']}:{ligne(texte, i)}"
            if i >= 0
            else f"{d['fichier']} (motif absent)"
        )
        sortie.append(
            {
                "nom": d["nom"],
                "cadence": d.get("cadence") or "?",
                "lieu": lieu,
                "trouve": i >= 0,
            }
        )
    return sortie


def _tache(
    nom: str,
    cadence: str,
    preuve: str,
    annotations: dict[str, Any],
    trouve: bool = True,
) -> dict[str, Any]:
    note = annotations.get(nom) or {}
    return {
        "id": f"passerelle:{nom}",
        "categorie": "passerelle",
        "profil": None,
        "nom": nom,
        "cadence": note.get("cadence") or cadence,
        "lance": note.get("role") or "à qualifier",
        "appel_modele": note.get("appel_modele") or "inconnu",
        "condition": note.get("condition"),
        "modele": None,
        "garde": None,
        "etat": (note.get("etat") or "actif") if trouve else "introuvable",
        "preuve": preuve,
        "au_releve": False,
    }


def recenser_taches(
    code: Path,
    annotations: dict[str, Any],
    declarees: list[dict[str, Any]] | None = None,
    reglage_demarrage: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Corvées, veilleurs, tâches supervisées et de démarrage, ticker, tâches déclarées."""
    liste, intervalle = corvees(code)
    brutes = [
        (c["nom"], f"tous les {c['tics']} tic(s) de {intervalle} s", c["lieu"], True)
        for c in liste
    ]
    brutes += [(w["nom"], w["cadence"], w["lieu"], True) for w in veilleurs(code)]
    brutes += [
        (t["nom"], t["cadence"], t["lieu"], True)
        for t in taches_de_demarrage(code, reglage_demarrage or {})
    ]
    tic = ticker(code)
    if tic is not None:
        brutes.append(("cron_ticker", f"toutes les {tic[0]} s", tic[1], True))
    brutes += [
        (s["nom"], s["cadence"], s["lieu"], s["trouve"])
        for s in supplementaires(code, declarees or [])
    ]
    vus: set[str] = set()
    sortie = []
    for nom, cadence, preuve, trouve in brutes:
        if nom in vus:
            continue  # une tâche citée deux fois reste une tâche
        vus.add(nom)
        sortie.append(_tache(nom, cadence, preuve, annotations, trouve))
    return sortie


def recenser_adaptateurs(racine: Path) -> list[dict[str, Any]]:
    """Plateformes de messagerie vues par la passerelle (`gateway_state.json`, état seulement)."""
    fichier = racine / "gateway_state.json"
    try:
        etat = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    sortie = []
    for cle, info in sorted((etat.get("platforms") or {}).items()):
        profil, _, plateforme = cle.rpartition(":")
        connecte = isinstance(info, dict) and info.get("state") == "connected"
        sortie.append(
            {
                "id": f"passerelle:adaptateur:{profil or PROFIL_RACINE}:{plateforme}",
                "categorie": "passerelle",
                "profil": profil or PROFIL_RACINE,
                "nom": f"adaptateur {plateforme}",
                "cadence": "à chaque message entrant",
                "lance": "un tour du profil par message reçu",
                "appel_modele": "a_la_demande",
                "modele": None,
                "garde": None,
                "etat": "actif" if connecte else "deconnecte",
                "preuve": f"{abreger(fichier)}, platforms.{cle}.state",
                "au_releve": False,
            }
        )
    return sortie

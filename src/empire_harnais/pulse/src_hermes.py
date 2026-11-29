"""Webhooks et Tableau, lus dans la configuration de chaque profil (lecture seule).

Webhooks : `platforms.webhook.enabled` et `platforms.webhook.extra.routes` de config.yaml
(gateway/platforms/webhook.py:221 ; hermes_cli/webhook.py:108-119), plus les abonnements
dynamiques de `<profil>/webhook_subscriptions.json` (hermes_cli/webhook.py:20, 31-33), dont
seuls le nom et les clés `deliver_only`, `cron_job`, `profile` sont lus (jamais `secret`).

Tableau : un seul dispatcher par machine (verrou `kanban/.dispatcher.lock`,
gateway/kanban_watchers.py:240-253), réglé par la configuration racine
(gateway/kanban_watchers.py:225-232 ; kanban_watchers_common.py:66-85). Boards : le board
default (`<racine>/kanban.db`) et `<racine>/kanban/boards/<slug>/board.json` non archivés
(hermes_cli/kanban_db.py:409-413, 562-565).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.pulse.reglages import PROFIL_RACINE, abreger


def lire_config(dossier: Path) -> dict[str, Any]:
    fichier = dossier / "config.yaml"
    if not fichier.is_file():
        return {}
    with open(fichier, encoding="utf-8") as f:
        donnees = yaml.safe_load(f) or {}
    return donnees if isinstance(donnees, dict) else {}


def section(cfg: dict[str, Any], *cles: str) -> dict[str, Any]:
    noeud: Any = cfg
    for cle in cles:
        noeud = noeud.get(cle) if isinstance(noeud, dict) else None
    return noeud if isinstance(noeud, dict) else {}


# ---------------------------------------------------------------- webhooks


def _abonnements(dossier: Path) -> dict[str, dict[str, Any]]:
    fichier = dossier / "webhook_subscriptions.json"
    if not fichier.is_file():
        return {}
    try:
        donnees = json.loads(fichier.read_text(encoding="utf-8-sig"))
    except ValueError:
        return {}
    if not isinstance(donnees, dict):
        return {}
    gardes = ("deliver_only", "cron_job", "profile")
    return {
        str(nom): {k: r.get(k) for k in gardes if isinstance(r, dict) and k in r}
        for nom, r in donnees.items()
    }


def recenser_webhooks(profils: dict[str, Path]) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    for profil, dossier in profils.items():
        cfg = lire_config(dossier)
        wh = section(cfg, "platforms", "webhook")
        actif = bool(wh.get("enabled"))
        statiques = sorted(section(wh, "extra", "routes"))
        dynamiques = _abonnements(dossier)
        preuve = f"{abreger(dossier / 'config.yaml')}, platforms.webhook.enabled"
        sortie.append(
            {
                "id": f"webhooks:{profil}",
                "categorie": "webhooks",
                "profil": profil,
                "nom": "plateforme webhook",
                "cadence": "à chaque requête HTTP reçue",
                "lance": f"{len(statiques)} route(s) statique(s), {len(dynamiques)} abonnement(s)",
                "appel_modele": "a_la_demande" if actif else "non",
                "modele": None,
                "garde": None,
                "etat": "actif" if actif else "desactive",
                "routes_statiques": statiques,
                "abonnements": sorted(dynamiques),
                "preuve": preuve,
                "au_releve": True,
            }
        )
        for nom, route in sorted(dynamiques.items()):
            sortie.append(_route(profil, dossier, nom, route, actif))
    return sortie


def _route(
    profil: str, dossier: Path, nom: str, route: dict[str, Any], actif: bool
) -> dict[str, Any]:
    if route.get("deliver_only"):
        appel = "non"
    elif route.get("cron_job"):
        appel = "selon_routine"
    else:
        appel = "a_la_demande"
    return {
        "id": f"webhooks:{profil}:{nom}",
        "categorie": "webhooks",
        "profil": route.get("profile") or profil,
        "nom": nom,
        "cadence": "à chaque requête HTTP reçue",
        "lance": f"routine {route['cron_job']}"
        if route.get("cron_job")
        else "un tour d'agent",
        "appel_modele": appel,
        "modele": None,
        "garde": None,
        "etat": "actif" if actif else "desactive",
        "preuve": f"{abreger(dossier / 'webhook_subscriptions.json')}, route {nom}",
        "au_releve": True,
    }


# ---------------------------------------------------------------- Tableau


def boards(racine: Path) -> list[str]:
    noms = ["default"] if (racine / "kanban.db").is_file() else []
    dossier = racine / "kanban" / "boards"
    if dossier.is_dir():
        for sous in sorted(dossier.iterdir()):
            fiche = sous / "board.json"
            if not fiche.is_file():
                continue
            try:
                meta = json.loads(fiche.read_text(encoding="utf-8"))
            except ValueError:
                meta = {}
            if not meta.get("archived"):
                noms.append(str(meta.get("slug") or sous.name))
    return noms


def reglage_kanban(cfg: dict[str, Any], defauts: dict[str, Any], cle: str) -> Any:
    valeur = section(cfg, "kanban").get(cle)
    return defauts.get(cle) if valeur is None else valeur


def recenser_kanban(racine: Path, defauts: dict[str, Any]) -> list[dict[str, Any]]:
    cfg = lire_config(racine)
    r = {
        cle: reglage_kanban(cfg, defauts.get("kanban") or {}, cle)
        for cle in (defauts.get("kanban") or {})
    }
    preuve = f"{abreger(racine / 'config.yaml')}, kanban.*"
    liste = boards(racine)
    commun = {
        "categorie": "kanban",
        "profil": PROFIL_RACINE,
        "modele": None,
        "garde": None,
        "au_releve": False,
    }
    dispatcher = {
        **commun,
        "id": "kanban:dispatcher",
        "nom": "dispatcher du Tableau",
        "cadence": f"toutes les {r.get('dispatch_interval_seconds')} s",
        "lance": "un worker (profil assigné) par carte prête ; revues : "
        + ("oui" if r.get("review_dispatch") else "non")
        + " ; boards : "
        + (", ".join(liste) or "aucun"),
        "appel_modele": "a_la_demande",
        "etat": "actif" if r.get("dispatch_in_gateway") else "desactive",
        "boards": liste,
        "preuve": f"{preuve} ; gateway/kanban_watchers.py:257-330",
        "au_releve": True,
    }
    decomposeur = {
        **commun,
        "id": "kanban:decomposeur",
        "nom": "décomposeur automatique",
        "cadence": f"à chaque tic du dispatcher, {r.get('auto_decompose_per_tick')} carte(s) en triage au plus",
        "lance": "découpe d'une carte en triage par un modèle auxiliaire",
        "appel_modele": "a_la_demande",
        "modele": "un appel par carte en triage (auxiliary.kanban_decomposer)",
        "etat": "actif"
        if r.get("auto_decompose") and r.get("dispatch_in_gateway")
        else "desactive",
        "preuve": f"{preuve} ; gateway/kanban_watchers.py:304-307",
    }
    notificateur = {
        **commun,
        "id": "kanban:notificateur",
        "nom": "notificateur du Tableau",
        "cadence": f"toutes les {defauts.get('intervalle_notificateur_s')} s",
        "lance": "livraison des événements de cartes aux sessions abonnées",
        "appel_modele": "non",
        "etat": "actif" if r.get("notify_in_gateway") else "desactive",
        "preuve": f"{preuve} ; gateway/kanban_watchers.py:60",
    }
    return [dispatcher, decomposeur, notificateur]

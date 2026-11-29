"""Pulse : le recensement de tout ce qui déclenche l'Empire (R49, EX-015).

`recenser(reglages)` lit les sources en lecture seule et rend le catalogue : une liste de
déclencheurs, chacun avec son identifiant, sa catégorie, son profil, sa cadence, ce qu'il
lance, s'il appelle un modèle, son état et la source de la preuve. `ecrire_catalogue`
l'écrit en `catalogue.json` et `catalogue.md`.
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse import (
    src_cron,
    src_desktop,
    src_hermes,
    src_launchd,
    src_passerelle,
    src_plugins,
    src_scripts,
)
from empire_harnais.pulse.masque import contient_secret

VERSION_CATALOGUE = 1
ORDRE = (
    "launchagents",
    "crontab",
    "cron_hermes",
    "scripts",
    "webhooks",
    "kanban",
    "passerelle",
)


class CatalogueRefuse(ValueError):
    """Le catalogue porterait une valeur qui ressemble à un secret."""


def lire_crontab() -> str:
    """`crontab -l` ; une crontab absente rend un texte vide."""
    try:
        r = subprocess.run(
            ["crontab", "-l"], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


def version_hermes(code: Path) -> dict[str, Any]:
    """Version installée, lue dans `install-stamp.json` (hermes_cli/__init__.py:33-35)."""
    fichier = code / "install-stamp.json"
    try:
        tampon = json.loads(fichier.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {"version": None, "commit": None, "preuve": rg.abreger(fichier)}
    commit = tampon.get("commit")
    return {
        "version": tampon.get("baseVersion"),
        "commit": commit[:10] if isinstance(commit, str) else None,
        "preuve": rg.abreger(fichier),
    }


def _collecter(
    reglages: dict[str, Any], crontab_texte: str | None
) -> list[dict[str, Any]]:
    voulues = set(rg.sources(reglages))
    profils = rg.profils(reglages)
    motifs_secrets = rg.motifs_secrets(reglages)
    defauts = rg.v(reglages, "hermes_defauts", {}) or {}
    racine = rg.dossier_hermes(reglages)
    code = rg.dossier_code(reglages)
    sortie: list[dict[str, Any]] = []
    if "launchagents" in voulues:
        sortie += src_launchd.recenser_launchd(rg.launchd(reglages), motifs_secrets)
    if "crontab" in voulues:
        texte = lire_crontab() if crontab_texte is None else crontab_texte
        sortie += src_cron.recenser_crontab(texte, motifs_secrets)
    if "cron_hermes" in voulues:
        sortie += src_cron.recenser_routines(profils)
    if "webhooks" in voulues:
        sortie += src_hermes.recenser_webhooks(profils)
    if "kanban" in voulues:
        sortie += src_hermes.recenser_kanban(racine, defauts)
    if "passerelle" in voulues:
        annotations = rg.v(reglages, "passerelle.taches", {}) or {}
        taches = src_passerelle.recenser_taches(
            code,
            annotations,
            rg.v(reglages, "passerelle.supplementaires", []) or [],
            rg.v(reglages, "passerelle.demarrage", {}) or {},
        )
        sortie += [_resoudre_condition(t, profils, defauts) for t in taches]
        sortie += src_desktop.recenser_desktop(racine, code)
        sortie += src_passerelle.recenser_adaptateurs(racine)
        # X49 : les plugins activés tournent dans la passerelle (fils, crochets, sommeil)
        sortie += src_plugins.recenser_plugins(profils)
    if "scripts" in voulues:
        scripts = src_scripts.recenser_scripts(
            sortie,
            profils,
            rg.v(reglages, "motifs_modele", []) or [],
            rg.v(reglages, "motifs_chaines", []) or [],
            rg.v(reglages, "profils_scripts", []) or [],
        )
        sortie = src_scripts.propager_appels(sortie, scripts) + scripts
    return sortie


def _resoudre_condition(
    tache: dict[str, Any], profils: dict[str, Path], defauts: dict[str, Any]
) -> dict[str, Any]:
    """`selon_config` : la valeur réelle de la clé (par profil) dit oui ou non."""
    cle = tache.get("condition")
    if tache["appel_modele"] != "selon_config" or not cle:
        return tache
    section, _, nom = cle.partition(".")
    valeurs = {}
    for profil, dossier in profils.items():
        valeur = src_hermes.section(src_hermes.lire_config(dossier), section).get(nom)
        valeurs[profil] = (
            (defauts.get(section) or {}).get(nom) if valeur is None else valeur
        )
    oui = sorted(p for p, x in valeurs.items() if x)
    detail = f"{cle} : " + ", ".join(f"{p}={valeurs[p]}" for p in sorted(valeurs))
    return {**tache, "appel_modele": "oui" if oui else "non", "modele": detail}


def _cle_tri(d: dict[str, Any]) -> tuple:
    rang = ORDRE.index(d["categorie"]) if d["categorie"] in ORDRE else len(ORDRE)
    return (rang, d.get("profil") or "", d["id"])


def resumer(declencheurs: list[dict[str, Any]]) -> dict[str, Any]:
    par_categorie: dict[str, Any] = {}
    for cat in ORDRE:
        lot = [d for d in declencheurs if d["categorie"] == cat]
        if lot:
            par_categorie[cat] = {
                "total": len(lot),
                "par_etat": dict(sorted(Counter(d["etat"] for d in lot).items())),
                "par_appel_modele": dict(
                    sorted(Counter(d["appel_modele"] for d in lot).items())
                ),
            }
    return {
        "total": len(declencheurs),
        "par_categorie": par_categorie,
        "a_qualifier": [
            d["id"] for d in declencheurs if d["appel_modele"] == "inconnu"
        ],
    }


def recenser(
    reglages: dict[str, Any], crontab_texte: str | None = None
) -> dict[str, Any]:
    """Le catalogue, sans écrire nulle part."""
    declencheurs = sorted(_collecter(reglages, crontab_texte), key=_cle_tri)
    catalogue = {
        "version": VERSION_CATALOGUE,
        "genere_le": datetime.now().astimezone().isoformat(timespec="seconds"),
        "outil": "empire pulse recenser",
        "hermes": version_hermes(rg.dossier_code(reglages)),
        "sources": rg.sources(reglages),
        "profils": {p: rg.abreger(d) for p, d in rg.profils(reglages).items()},
        "declencheurs": declencheurs,
        "resume": resumer(declencheurs),
    }
    verifier_sans_secret(catalogue, rg.motifs_secrets(reglages))
    return catalogue


def verifier_sans_secret(donnees: dict[str, Any], motifs: list[str]) -> None:
    texte = json.dumps(donnees, ensure_ascii=False)
    if contient_secret(texte, motifs):
        raise CatalogueRefuse(
            "une valeur du catalogue ressemble à un secret : rien n'est écrit"
        )


def ecrire_catalogue(catalogue: dict[str, Any], dossier: Path) -> tuple[Path, Path]:
    from empire_harnais.pulse.rendu import rendre_catalogue

    dossier.mkdir(parents=True, exist_ok=True)
    json_ = dossier / "catalogue.json"
    md = dossier / "catalogue.md"
    json_.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md.write_text(rendre_catalogue(catalogue), encoding="utf-8")
    return json_, md

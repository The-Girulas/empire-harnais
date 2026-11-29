"""Ce qui a changé depuis une base : un catalogue Pulse antérieur, ou l'inventaire de J0.

L'inventaire de J0 (`[source privée]`) est un document : on n'en lit que les
tableaux à identifiants, § 3 (routines), § 4 (crontab) et § 5 (launchd). Les autres
catégories n'y ont pas d'identifiant : si la base porte le § 6, elles se comparent par la clé
que choisit pulse/base_j0.py (X49) ; sinon elles sont déclarées « non comparées ».
"""

from __future__ import annotations

import fnmatch
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais.pulse import base_j0

MOIS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12, "decembre": 12,
}  # fmt: skip
DATE_J0 = re.compile(r"Relevé du (\d{1,2}) (\w+) (\d{4}), entre (\d{1,2}) h (\d{2})")
HERMES_J0 = re.compile(r"Hermes v(\S+?)\s*\(")
SECTION = re.compile(r"^## (\d+)\.")
PROFIL = re.compile(r"^### Profil (\S+)")
ROUTINE = re.compile(r"^\| ([0-9a-f]{12}) \|")
CODE = re.compile(r"`([^`]+)`")
CATEGORIES_J0 = ("launchagents", "crontab", "cron_hermes")


def lire_base(chemin: Path) -> dict[str, Any]:
    if chemin.suffix == ".json":
        return lire_catalogue(chemin)
    return lire_inventaire_j0(chemin)


def lire_catalogue(chemin: Path) -> dict[str, Any]:
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    entrees = {d["id"]: d for d in donnees.get("declencheurs") or []}
    return {
        "source": str(chemin),
        "date": donnees.get("genere_le"),
        "hermes": (donnees.get("hermes") or {}).get("version"),
        "categories": sorted({d["categorie"] for d in entrees.values()}),
        "entrees": entrees,
    }


def _date_j0(texte: str) -> str | None:
    m = DATE_J0.search(texte)
    if not m or m.group(2).lower() not in MOIS:
        return None
    jour, mois, an, h, mn = (
        int(m.group(1)),
        MOIS[m.group(2).lower()],
        int(m.group(3)),
        int(m.group(4)),
        int(m.group(5)),
    )
    return datetime(an, mois, jour, h, mn).astimezone().isoformat(timespec="minutes")


def _cellules(ligne: str) -> list[str]:
    return [c.strip() for c in ligne.strip().strip("|").split("|")]


def _ligne_crontab(cellules: list[str], numero: int) -> dict[str, Any] | None:
    codes = CODE.findall(cellules[1]) if len(cellules) > 1 else []
    if not codes:
        return None
    cible = codes[0].split()[0]
    base = Path(cible).name if "/" in cible else cible
    etat = "commente" if "comment" in cellules[0].lower() else "actif"
    return {
        "id": f"crontab:{base}",
        "categorie": "crontab",
        "etat": etat,
        "ligne": numero,
    }


def _lignes_launchd(cellules: list[str], numero: int) -> list[dict[str, Any]]:
    tete = cellules[0]
    codes = CODE.findall(tete)
    if tete.startswith("Désactivés"):
        return [_ld(c, "desactive", numero) for c in codes]
    if tete.startswith("Rangés"):
        dossier = next((c.rstrip("/") for c in codes if c.startswith(".")), "")
        return [
            _ld(f"{c}@{dossier}", "range", numero)
            for c in codes
            if not c.startswith(".")
        ]
    return [_ld(Path(codes[0]).name, "installe", numero)] if codes else []


def _ld(libelle: str, etat: str, numero: int) -> dict[str, Any]:
    return {
        "id": f"launchagents:{libelle}",
        "categorie": "launchagents",
        "etat": etat,
        "ligne": numero,
    }


def lire_inventaire_j0(chemin: Path) -> dict[str, Any]:
    texte = chemin.read_text(encoding="utf-8")
    entrees: dict[str, dict[str, Any]] = {}
    section, profil = 0, ""
    for numero, ligne in enumerate(texte.splitlines(), start=1):
        if m := SECTION.match(ligne):
            section = int(m.group(1))
        elif m := PROFIL.match(ligne):
            profil = m.group(1)
        elif section == 3 and (m := ROUTINE.match(ligne)):
            etat = "en_pause" if "en pause" in ligne else "actif"
            ident = f"cron_hermes:{profil}:{m.group(1)}"
            entrees[ident] = {
                "id": ident,
                "categorie": "cron_hermes",
                "etat": etat,
                "ligne": numero,
            }
        elif (
            section in (4, 5)
            and ligne.startswith("| ")
            and not ligne.startswith("| ---")
        ):
            cellules = _cellules(ligne)
            trouves = (
                [_ligne_crontab(cellules, numero)]
                if section == 4
                else _lignes_launchd(cellules, numero)
            )
            for e in trouves:
                if e:
                    entrees[e["id"]] = e
    hermes = HERMES_J0.search(texte)
    # X49 : passerelle, Tableau, scripts et webhooks, par leur clé de comparaison (pulse/base_j0.py)
    sans_identifiant = base_j0.lire(texte)
    return {
        "source": str(chemin),
        "date": _date_j0(texte),
        "hermes": hermes.group(1) if hermes else None,
        "categories": list(CATEGORIES_J0)
        + (list(base_j0.CATEGORIES) if sans_identifiant else []),
        "entrees": {**entrees, **sans_identifiant},
        "regroupe": bool(sans_identifiant),
    }


# ---------------------------------------------------------------- comparaison


def _note(ident: str, notes: list[dict[str, Any]]) -> dict[str, Any] | None:
    for n in notes:
        if fnmatch.fnmatch(ident, str(n.get("cle", ""))):
            return {"raison": n.get("raison"), "source": n.get("source")}
    return None


def _note_auto(d: dict[str, Any], date_base: str | None) -> dict[str, Any] | None:
    modifie = d.get("fichier_modifie_le")
    if (
        date_base
        and modifie
        and datetime.fromisoformat(modifie) < datetime.fromisoformat(date_base)
    ):
        return {
            "raison": f"fichier antérieur à la base ({modifie[:10]}) : présent à la base sans y être listé",
            "source": d.get("preuve"),
        }
    return None


def comparer(
    base: dict[str, Any], catalogue: dict[str, Any], notes: list[dict[str, Any]]
) -> dict[str, Any]:
    cats = set(base["categories"])
    groupees = cats & set(base_j0.CATEGORIES) if base.get("regroupe") else set()
    actuel = {
        d["id"]: d
        for d in catalogue["declencheurs"]
        if d["categorie"] in cats - groupees
    }
    actuel.update(base_j0.regrouper(catalogue["declencheurs"], groupees))
    avant = base["entrees"]
    hermes_apres = (catalogue.get("hermes") or {}).get("version")
    changements: list[dict[str, Any]] = []
    for ident in sorted(set(actuel) - set(avant)):
        note = (
            _note(ident, notes)
            or _note_auto(actuel[ident], base.get("date"))
            or (
                base_j0.note_non_inventoriee(
                    actuel[ident], base.get("hermes"), hermes_apres
                )
                if groupees
                else None
            )
        )
        changements.append(
            {
                "cle": ident,
                "type": "apparu",
                "apres": actuel[ident]["etat"],
                "note": note,
            }
        )
    for ident in sorted(set(avant) - set(actuel)):
        changements.append(
            {
                "cle": ident,
                "type": "disparu",
                "avant": avant[ident]["etat"],
                "note": _note(ident, notes),
            }
        )
    for ident in sorted(set(avant) & set(actuel)):
        for champ in ("etat", "cadence", "appel_modele"):
            a, b = avant[ident].get(champ), actuel[ident].get(champ)
            if a is not None and a != b:
                changements.append(
                    {
                        "cle": ident,
                        "type": f"{champ}_change",
                        "avant": a,
                        "apres": b,
                        "note": _note(ident, notes),
                    }
                )
    hermes_avant, hermes_apres = (
        base.get("hermes"),
        (catalogue.get("hermes") or {}).get("version"),
    )
    return {
        "base": base["source"],
        "date_base": base.get("date"),
        "hermes": {
            "avant": hermes_avant,
            "apres": hermes_apres,
            "change": bool(hermes_avant and hermes_avant != hermes_apres),
        },
        "categories_comparees": sorted(cats),
        "categories_non_comparees": sorted(
            {d["categorie"] for d in catalogue["declencheurs"]} - cats
        ),
        "changements": changements,
    }

"""Les services launchd : les plists des dossiers réglés (`chemins.services_demarrage`, socle).

Lecture par `plistlib`, clés de déclenchement seulement (RunAtLoad, KeepAlive, StartInterval,
StartCalendarInterval, WatchPaths, QueueDirectories, Disabled). Un plist que plistlib refuse
(expat est plus strict que plutil) est relu par `plutil -convert json -o -`, en lecture seule,
et n'en garde que ces clés, le libellé et le programme. Les variables d'environnement ne
sortent que par leur nom. Un plist `.disabled` est « desactive », un plist rangé dans un
sous-dossier est « range », un plist installé que ni plistlib ni plutil ne lisent est
« illisible » ; `lisible` dit si le plist a pu être lu, `lecteur` par quel outil.
"""

from __future__ import annotations

import fnmatch
import json
import plistlib
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.parsers.expat import ExpatError

from empire_harnais.pulse.masque import masquer_argv
from empire_harnais.pulse.reglages import abreger, developper

SUFFIXES_DESACTIVES = (".plist.disabled", ".disabled")
CLES_DECLENCHEMENT = (
    "RunAtLoad",
    "KeepAlive",
    "StartInterval",
    "StartCalendarInterval",
    "WatchPaths",
    "QueueDirectories",
    "Disabled",
)
CLES_GARDEES = ("Label", "Program", "ProgramArguments", *CLES_DECLENCHEMENT)


def _libelle_du_nom(fichier: Path) -> str:
    nom = fichier.name
    for suffixe in SUFFIXES_DESACTIVES + (".plist",):
        if nom.endswith(suffixe):
            return nom[: -len(suffixe)]
    return nom


def _est_plist(fichier: Path) -> bool:
    return fichier.is_file() and (
        fichier.name.endswith(".plist") or fichier.name.endswith(SUFFIXES_DESACTIVES)
    )


def _cadence(d: dict[str, Any]) -> str:
    morceaux = []
    if d.get("RunAtLoad"):
        morceaux.append("au chargement")
    keep = d.get("KeepAlive")
    if keep is True:
        morceaux.append("maintenu en vie")
    elif isinstance(keep, dict) and keep:
        morceaux.append(
            "relancé si " + ", ".join(f"{k}={v}" for k, v in sorted(keep.items()))
        )
    if d.get("StartInterval"):
        morceaux.append(f"toutes les {d['StartInterval']} s")
    if d.get("StartCalendarInterval"):
        morceaux.append(f"calendrier {d['StartCalendarInterval']}")
    if d.get("WatchPaths"):
        morceaux.append("à la modification de " + ", ".join(map(str, d["WatchPaths"])))
    if d.get("QueueDirectories"):
        morceaux.append(
            "à l'arrivée dans " + ", ".join(map(str, d["QueueDirectories"]))
        )
    return " ; ".join(morceaux) or "à la demande"


def _programme(d: dict[str, Any], motifs: list[str]) -> list[str]:
    """L'argv masqué : `--api-key VALEUR` en deux éléments ne laisse pas passer VALEUR."""
    args = d.get("ProgramArguments") or ([d["Program"]] if d.get("Program") else [])
    return masquer_argv(args, motifs)


def _resume(args: list[str], limite: int = 200) -> str:
    texte = " ".join(args)
    return texte if len(texte) <= limite else texte[: limite - 1] + "…"


def _scripts(args: list[str]) -> list[str]:
    sortie = []
    for a in args:
        if a.startswith(("/", "~")) and a.endswith((".py", ".sh", ".bash", ".js")):
            sortie.append(a)
    return sortie


def _plutil(fichier: Path, format_: str, lire: Any) -> Any:
    """`plutil -convert <format> -o - <fichier>`, lu par `lire` ; None en cas d'échec."""
    try:
        r = subprocess.run(
            ["plutil", "-convert", format_, "-o", "-", str(fichier)],
            capture_output=True, text=True, timeout=30, check=False,
        )  # fmt: skip
        return lire(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError, ExpatError):
        return None


def lire_par_plutil(fichier: Path) -> dict[str, Any] | None:
    """Relecture d'un plist que plistlib refuse : `plutil -convert json -o - <fichier>`, puis xml1.

    Lecture seule (`-o -` écrit sur la sortie standard). plutil passe par CoreFoundation, plus
    tolérant qu'expat (un `--` dans un commentaire, un `\\>` dans le DOCTYPE). Seules les clés
    gardées (CLES_GARDEES) sortent, et les noms des variables ; None si plutil manque ou échoue.
    """
    donnees = _plutil(fichier, "json", json.loads)
    if (
        donnees is None
    ):  # json refuse les dates et les données binaires : xml1 les garde
        donnees = _plutil(fichier, "xml1", lambda s: plistlib.loads(s.encode("utf-8")))
    if not isinstance(donnees, dict):
        return None
    garde = {k: donnees[k] for k in CLES_GARDEES if k in donnees}
    if isinstance(donnees.get("EnvironmentVariables"), dict):
        garde["EnvironmentVariables"] = dict.fromkeys(donnees["EnvironmentVariables"])
    return garde


def lire_plist(fichier: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Le plist et son lecteur : plistlib, sinon plutil ; (None, None) s'il reste illisible."""
    try:
        with open(fichier, "rb") as f:
            donnees = plistlib.load(f)
        return (donnees, "plistlib") if isinstance(donnees, dict) else (None, None)
    except (OSError, ValueError, plistlib.InvalidFileException, ExpatError):
        pass  # mal formé pour expat : plutil peut encore le lire
    donnees = lire_par_plutil(fichier)
    return (donnees, "plutil") if donnees is not None else (None, None)


def _etat(fichier: Path, dossier: Path, d: dict[str, Any] | None) -> str:
    """Le rangement et le suffixe priment : un plist mal formé mais désactivé reste désactivé."""
    if fichier.parent != dossier:
        return "range"
    if fichier.name.endswith(SUFFIXES_DESACTIVES) or (d or {}).get("Disabled") is True:
        return "desactive"
    return "illisible" if d is None else "installe"


def declencheur_plist(
    fichier: Path,
    dossier: Path,
    systeme: bool,
    reglages_launchd: dict[str, Any],
    motifs: list[str],
) -> dict[str, Any]:
    d, lecteur = lire_plist(fichier)
    libelle = (d or {}).get("Label") or _libelle_du_nom(fichier)
    etat = _etat(fichier, dossier, d)
    ident = libelle if fichier.parent == dossier else f"{libelle}@{fichier.parent.name}"
    args = _programme(d or {}, motifs)
    passerelle = any(
        fnmatch.fnmatch(libelle, m) for m in reglages_launchd.get("passerelle") or []
    )
    modifie = datetime.fromtimestamp(fichier.stat().st_mtime).astimezone()
    return {
        "id": f"launchagents:{ident}",
        "categorie": "launchagents",
        "profil": None,
        "nom": libelle,
        "cadence": _cadence(d or {}) if d is not None else "?",
        "lance": _resume(args) if args else "?",
        "appel_modele": "a_la_demande" if passerelle else "non",
        "modele": None,
        "garde": None,
        "etat": etat,
        "lisible": d is not None,
        "lecteur": lecteur,
        "domaine": "systeme" if systeme else "utilisateur",
        "variables": sorted((d or {}).get("EnvironmentVariables") or {}),
        "scripts": _scripts(args),
        "fichier_modifie_le": modifie.isoformat(timespec="seconds"),
        "preuve": abreger(fichier),
        "au_releve": not systeme,
    }


def recenser_launchd(
    reglages_launchd: dict[str, Any], motifs: list[str]
) -> list[dict[str, Any]]:
    systeme = {
        str(developper(p)) for p in reglages_launchd.get("domaine_systeme") or []
    }
    sortie: list[dict[str, Any]] = []
    for brut in reglages_launchd.get("dossiers") or []:
        dossier = developper(brut)
        if not dossier.is_dir():
            continue
        candidats = [f for f in sorted(dossier.iterdir()) if _est_plist(f)]
        for sous in sorted(p for p in dossier.iterdir() if p.is_dir()):
            candidats += [f for f in sorted(sous.iterdir()) if _est_plist(f)]
        for fichier in candidats:
            sortie.append(
                declencheur_plist(
                    fichier, dossier, str(dossier) in systeme, reglages_launchd, motifs
                )
            )
    return sortie

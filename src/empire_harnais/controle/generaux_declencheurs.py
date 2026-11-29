"""Les déclencheurs des scripts de la recherche de R19 (J3, C7-17) : la crontab et les routines.

La crontab ne se lit pas par un agent : la recherche part du relevé du Monarque, le texte de
`crontab -l` ou ses lignes réduites à la cadence et au chemin du script. Chaque ligne se lit par
`pulse.src_cron` ; le rapport ne recopie jamais le texte d'une commande, seulement son numéro,
son état, le nom de ce qu'elle lance (masqué) et les scripts qu'elle nomme. Les routines : chaque
`<profil>/cron/jobs.json`, dont `script` et `monitor_script` se résolvent sous
`<profil>/scripts/` s'ils sont relatifs (Hermes v0.22.5, `cron/scheduler_script.py:323-350`).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from empire_harnais.pulse import src_cron
from empire_harnais.pulse.masque import masquer_formes, masquer_texte

from .generaux_commun import ErreurUsage, developper, lire_texte, rendu

# Ce que fait la recherche d'un script nommé qui existe : le lire, puis y poser le déclencheur.
Poser = Callable[[Path, dict[str, Any]], None]


def lire_crontab(
    fichier: Path, secrets: list[str], poser: Poser
) -> tuple[list[dict[str, Any]], list[str]]:
    """Un `{"ligne", "etat", "nom", "scripts"}` par tir, et les scripts introuvables."""
    tirs: list[dict[str, Any]] = []
    introuvables: list[str] = []
    for numero, ligne in enumerate(lire_texte(fichier).splitlines(), start=1):
        analyse = src_cron.analyser_ligne(ligne)
        if analyse is None:
            continue
        # Le nom et les scripts se lisent après le masque des formes fixes, comme dans Pulse : le
        # motif des scripts lirait `x.sh` dans `://u:p'x.sh@hôte` (second tour du 27/11).
        commande = masquer_formes(analyse["commande"])
        cible = src_cron.cible_commande(commande)
        nom = Path(cible).name if "/" in cible else cible
        scripts = [developper(s) for s in src_cron.chemins_scripts(commande)]
        tirs.append(
            {
                "ligne": numero,
                "etat": analyse["etat"],
                "nom": masquer_texte(nom, secrets),
                "scripts": [rendu(s) for s in scripts],
            }
        )
        declencheur = {"type": "crontab", "ligne": numero, "etat": analyse["etat"]}
        for script in scripts:
            if script.is_file():
                poser(script, declencheur)
            else:
                introuvables.append(rendu(script))
    return tirs, introuvables


def _jobs(fichier: Path) -> list[dict[str, Any]]:
    try:
        return src_cron.lire_jobs(fichier)
    except (OSError, UnicodeDecodeError, ValueError, AttributeError, TypeError):
        raise ErreurUsage(f"routines illisibles : {fichier}") from None


def lire_routines(profils: dict[str, Path], poser: Poser) -> list[str]:
    """Pose chaque routine sur le script qu'elle nomme ; rend les scripts introuvables."""
    introuvables: list[str] = []
    for profil, dossier in profils.items():
        for job in _jobs(dossier / "cron" / "jobs.json"):
            declencheur = {
                "type": "routine",
                "profil": profil,
                "routine": job.get("id"),
                "etat": src_cron.etat_job(job),
            }
            for nom in src_cron.scripts_du_job(job):
                chemin = developper(nom)
                if not chemin.is_absolute():
                    chemin = dossier / "scripts" / nom
                if chemin.is_file():
                    poser(chemin, declencheur)
                else:
                    introuvables.append(rendu(chemin))
    return introuvables

"""L'interpréteur et le dossier de travail des routines de la relève (B1, M8).

`empire releve preparer` prend `--interpreteur-routines <chemin>` et `--dossier-routines <chemin>`.
Chaque valeur se juge avant toute écriture. Acceptée, elle entre au plan (`plan.json`) telle que
donnée, sans résolution de lien, et `appliquer` la relit du plan. Chaque routine dont le script
finit par `.py` (une entrée « ajouter », ou un « modifier » dont les `changements` posent un script
`.py`) reçoit `interpreter` et `workdir`, sauf le champ que l'entrée porte déjà : sa valeur propre
l'emporte, champ par champ. Une entrée à `prompt` sans script, ou à script `.sh`, ne reçoit rien.

Faits Hermes v0.22.5 (code installé) :
- `cron create` et `cron edit` prennent `--interpreter` et `--workdir`
  (hermes_cli/subcommands/cron.py:63-65, 80-83, 133-135, 151-153) ;
- l'interpréteur se juge au passage, pas à la création : absolu, un fichier ordinaire exécutable,
  son nom et celui de sa cible à la forme `^pythonw?(\\d+(\\.\\d+)*)?(\\.exe)?$`, jamais `pythonw`
  (cron/scheduler_script.py:369-397 ; cron/lifecycle_guard.py:76) ;
- sans interpréteur, un script `.py` tourne sous le Python de Hermes
  (cron/scheduler_script.py:400-407), qui ne charge pas le harnais ;
- le dossier de travail est absolu et existe à la création (cron/jobs.py:1633-1652).
La relève exige en plus un chemin absolu sans `~`, et un `empire.yaml` dans le dossier de travail
(le dossier de l'instance).
"""

from __future__ import annotations

import dataclasses
import re
import stat
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from empire_harnais.releve.manifeste import Decision

OPTION_INTERPRETEUR = "--interpreteur-routines"
OPTION_DOSSIER = "--dossier-routines"
# Le champ d'une entrée, l'option de `preparer` qui le donne, la clé du plan qui le garde.
OPTIONS = {"interpreter": OPTION_INTERPRETEUR, "workdir": OPTION_DOSSIER}
CLES_PLAN = {"interpreter": "interpreteur_routines", "workdir": "dossier_routines"}
ABSENCE = "sans interpréteur : le Python de Hermes, qui ne charge pas le harnais"
# cron/lifecycle_guard.py:76 (v0.22.5), `_INTERPRETER_IMAGE_RE`.
_FORME_PYTHON = re.compile(r"^pythonw?(?:\d+(?:\.\d+)*)?(?:\.exe)?$")


def _motif_interpreteur(valeur: str) -> str | None:
    """Le motif de refus d'un interpréteur, ou None (cron/scheduler_script.py:369-397)."""
    chemin = Path(valeur)
    if not chemin.is_absolute():
        return "chemin absolu attendu"
    try:
        mode = chemin.stat().st_mode
        noms = {chemin.name.lower(), chemin.resolve().name.lower()}
    except FileNotFoundError:
        return "introuvable"
    except (RuntimeError, OSError) as e:  # boucle de liens, parent illisible
        return f"illisible ({e.__class__.__name__})"
    if not stat.S_ISREG(mode):
        return "pas un fichier ordinaire"
    if not mode & 0o111:
        return "pas exécutable"
    if not all(_FORME_PYTHON.match(n) and not n.startswith("pythonw") for n in noms):
        return (
            "pas un Python : son nom et celui de sa cible ont la forme python, python3 ou "
            "python3.14, jamais pythonw"
        )
    return None


def _motif_dossier(valeur: str) -> str | None:
    """Le motif de refus d'un dossier de travail, ou None (cron/jobs.py:1633-1652)."""
    chemin = Path(valeur)
    if not chemin.is_absolute():
        return "chemin absolu attendu"
    if not chemin.is_dir():
        return "dossier introuvable"
    if not (chemin / "empire.yaml").is_file():
        return (
            "aucun empire.yaml dans ce dossier (le dossier de l'instance est attendu)"
        )
    return None


def juger(interpreteur: str | None, dossier: str | None) -> list[str]:
    """Une ligne par valeur refusée, l'option nommée ; vide : les valeurs données sont admises."""
    refus = []
    for option, valeur, motif in (
        (OPTION_INTERPRETEUR, interpreteur, _motif_interpreteur),
        (OPTION_DOSSIER, dossier, _motif_dossier),
    ):
        if valeur is not None and (m := motif(valeur)):
            refus.append(f"{option} : {m} ({valeur})")
    return refus


def champs(interpreteur: str | None, dossier: str | None) -> dict[str, str]:
    """Les champs que reçoivent les routines à script `.py` : les seuls donnés, tels quels."""
    valeurs = {"interpreter": interpreteur, "workdir": dossier}
    return {c: v for c, v in valeurs.items() if v is not None}


def au_plan(champs_routines: dict[str, str]) -> dict[str, str]:
    """Les clés que `preparer` écrit au plan (`plan.json`, `donnees` de `--json`)."""
    return {CLES_PLAN[c]: v for c, v in champs_routines.items()}


def du_plan(plan: dict[str, Any]) -> dict[str, str]:
    """Les champs relus du plan par `appliquer`, qui ne prend pas les options (M8-4)."""
    return {c: str(plan[cle]) for c, cle in CLES_PLAN.items() if plan.get(cle)}


def _table(d: Decision) -> dict[str, Any] | None:
    """Les champs d'une décision qui reçoit une commande de routine, ou None."""
    if d.decision == "ajouter":
        return d.ajout
    if d.decision == "modifier":
        return d.changements
    return None


def script_py(d: Decision) -> bool:
    table = _table(d)
    return table is not None and str(table.get("script") or "").endswith(".py")


def completer(d: Decision, champs_routines: dict[str, str]) -> Decision:
    """La décision avec les champs qui lui manquent, si son script finit par `.py`."""
    if not champs_routines or not script_py(d):
        return d
    table = _table(d)
    neuve = {**table, **{c: v for c, v in champs_routines.items() if c not in table}}
    if d.decision == "ajouter":
        return dataclasses.replace(d, ajout=neuve)
    return dataclasses.replace(d, changements=neuve)


def lignes(
    decisions: Iterable[Decision], champs_routines: dict[str, str], essai: bool
) -> list[str]:
    """Les lignes du plan en texte : les valeurs données, puis, pour chaque routine à script
    `.py` jouée sans interpréteur, la ligne d'absence avec son nom (son identifiant, pour un
    « modifier »). Sur l'essai, un « modifier » est sans objet (F-B3) : aucune ligne."""
    sortie = []
    if champs_routines:
        donnees = " ; ".join(f"{OPTIONS[c]} {v}" for c, v in champs_routines.items())
        sortie.append(
            f"Routines à script .py : {donnees} (la valeur propre d'une entrée l'emporte)"
        )
    for d in decisions:
        if (essai and d.decision != "ajouter") or not script_py(d):
            continue
        table = _table(completer(d, champs_routines))
        if "interpreter" in table:
            continue
        nom = d.ajout.get("nom") if d.decision == "ajouter" else d.id
        sortie.append(
            f"Routine {nom} (script {table['script']}) : {ABSENCE} ; "
            f"{OPTION_INTERPRETEUR} le donne à la préparation"
        )
    return sortie

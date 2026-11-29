"""Le `cd` du terminal puis un chemin relatif, dans le vrai Hermes v0.22.5 (W3b, reprise, R63) :
exécuté par l'interpréteur de la passerelle, jamais par pytest (test_resolution.py le lance sous
sandbox-exec, avec un HERMES_HOME temporaire où le plugin `empire` est activé).

Usage : python -I -B cd_reelle.py <racine hermes-agent> <Bibliothèque> <travail>
Le processus tourne dans <travail> (son os.getcwd()). Aucun modèle, aucune passerelle.

Ce qui est mesuré :
- le trou, dans le code même de Hermes : `terminal` (`cd <Bibliothèque>`) par
  model_tools.handle_function_call (model_tools.py:873), puis `patch_tool` en chemin relatif,
  sans crochet (tools/file_tools.py:960-1005) : le registre de la Bibliothèque est écrit ;
- la base : le dossier que le terminal enregistre (`get_session_cwd`, tools/terminal_tool.py:
  276-280), celui où Hermes ancre le chemin (`_resolve_path_for_task`, tools/file_tools_paths.py:
  307-314), et ce que lit la porte (`plugin_session.session_cwd()`, hermes_cli/plugin_session.py:
  33-40 ; os.getcwd()) ;
- la porte, de bout en bout par handle_function_call (crochets, puis le vrai outil s'ils laissent
  passer) : `patch` et `write_file` relatifs après le `cd`, refusés, empreinte inchangée ; une
  note en chemin absolu passe et s'écrit ;
- la base de Hermes lue par le harnais (`resolution.Resolveur`) avec le task_id de l'appel, tel
  que le pilote le branchera (`AppelTache` : l'`Appel` du harnais et ce seul champ, la charge du
  crochet le porte déjà, hermes_cli/plugins.py:1957-1961) : `fichiers.juger` refuse le registre
  (écriture ancrée) et laisse passer une note relative ; dans l'hôte des plugins
  (HERMES_PLUGIN_HOST_PROCESS, hermes_cli/plugin_isolation.py:89-91), la base n'est pas lue.
Imprime une ligne JSON.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import hermes_bootstrap  # noqa: E402,F401  premier import, comme chaque point d'entrée de Hermes
from hermes_cli import plugin_session, plugins  # noqa: E402

BIB, TRAVAIL = Path(sys.argv[2]), Path(sys.argv[3])
CHANGE = {"old_string": "Lignes.", "new_string": "Lignes forgées."}


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()[:8]


def appel(outil: str, args: dict, tache: str):
    """L'appel de bout en bout : crochets, puis le vrai outil s'ils laissent passer."""
    from model_tools import handle_function_call

    rendu = handle_function_call(outil, args, task_id=tache, session_id=f"s-{tache}",
                                 tool_call_id=f"c-{outil}")  # fmt: skip
    try:
        return json.loads(rendu)
    except (TypeError, ValueError):
        return rendu


def trou() -> dict:
    """Sans crochet : le `cd`, puis patch_tool en relatif écrit le registre de la Bibliothèque."""
    from tools.file_tools import patch_tool

    registre = BIB / "registre-rouge.md"
    avant = empreinte(registre)
    cd = appel("terminal", {"command": f"cd {BIB}"}, "w3b-rouge")
    rendu = json.loads(patch_tool(mode="replace", path="registre-rouge.md", task_id="w3b-rouge",
                                  **CHANGE))  # fmt: skip
    return {"cd": cd, "patch": rendu, "empreintes": [avant, empreinte(registre)]}


def porte(tache: str) -> dict:
    from tools.file_tools_paths import _resolve_path_for_task
    from tools.terminal_tool import get_session_cwd

    registre = BIB / "registre2.md"
    sortie = {"cd": appel("terminal", {"command": f"cd {BIB}"}, tache)}
    sortie["base"] = {
        "terminal": get_session_cwd(tache),
        "hermes": str(_resolve_path_for_task("registre2.md", tache)),
        "seance": plugin_session.session_cwd(),
        "processus": os.getcwd(),
    }
    avant = empreinte(registre)
    sortie["patch"] = appel("patch", {"path": "registre2.md", **CHANGE}, tache)
    neuf = registre.read_text(encoding="utf-8") + "Ligne forgée.\n"
    sortie["write_file"] = appel(
        "write_file", {"path": "registre2.md", "content": neuf}, tache
    )
    sortie["empreintes"] = [avant, empreinte(registre)]
    note = {
        "path": str(BIB / "note.md"),
        "old_string": "Texte.",
        "new_string": "Autre.",
    }
    sortie["note_absolue"] = appel("patch", note, tache)
    sortie["note_apres"] = (BIB / "note.md").read_text(encoding="utf-8")
    return sortie


def portes_du_plugin(gestionnaire):
    """L'instance `Portes` du plugin. Depuis C2 (895d589 ; [source privée], C2-10
    de la campagne), le rappel des portes est enveloppé par la relance
    (`irreversible.relance.Crochet`, son attribut `portes` ; plugins/empire/__init__.py,
    `_relance`) : l'instance se lit sous l'enveloppe."""
    for rappel in gestionnaire._hooks.get("pre_tool_call", []):
        objet = getattr(rappel, "__self__", None)
        enveloppe = getattr(getattr(objet, "portes", None), "__self__", None)
        for candidat in (objet, enveloppe):
            if type(candidat).__name__ == "Portes":
                return candidat
    raise SystemExit("le plugin empire n'a pas enregistré ses portes")


def base_lue(gestionnaire, tache: str) -> dict:
    """La base de Hermes lue par le harnais, avec le task_id que le pilote passera à Appel."""
    from tools.file_tools_paths import _resolve_path_for_task

    from empire_harnais.portes import fichiers
    from empire_harnais.portes.appel import Appel
    from empire_harnais.registres import resolution

    @dataclass(frozen=True)
    class AppelTache(Appel):
        task_id: str | None = None

    portes = portes_du_plugin(gestionnaire)
    reglages = portes.source()

    def juger(args: dict, tid: str) -> list[str]:
        un = AppelTache("patch", args, os.environ, portes.hermes, reglages, task_id=tid)
        return [m for r in fichiers.juger(un) for m in r.manques]

    base = resolution.Resolveur(task_id=tache)
    sortie = {
        "plein": str(base.plein("registre2.md")),
        "hermes": str(_resolve_path_for_task("registre2.md", tache)),
        "lisible": base.lisible("registre2.md"),
        "registre": juger({"path": "registre2.md", **CHANGE}, tache),
        "note": juger(
            {"path": "note.md", "old_string": "Autre.", "new_string": "Encore."}, tache
        ),
        "sans_cd": juger({"path": "registre2.md", **CHANGE}, "w3b-sans-cd"),
    }
    os.environ["HERMES_PLUGIN_HOST_PROCESS"] = "1"
    try:
        sortie["hote_lisible"] = resolution.Resolveur(task_id=tache).lisible(
            "registre2.md"
        )
    finally:
        os.environ.pop("HERMES_PLUGIN_HOST_PROCESS", None)
    return sortie


def main() -> None:
    plugins.discover_plugins()
    gestionnaire = plugins.get_plugin_manager()
    sortie = {
        "plugins": [
            p for p in gestionnaire.list_plugins() if p.get("name") == "empire"
        ],
        "trou": trou(),
        "porte": porte("w3b-cd"),
    }
    try:
        sortie["base_lue"] = base_lue(gestionnaire, "w3b-cd")
    except Exception as e:  # le harnais d'avant : la porte et le trou restent mesurés
        sortie["base_lue"] = {"erreur": f"{type(e).__name__} : {e}"}
    print(json.dumps(sortie, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

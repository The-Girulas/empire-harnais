"""Extraits enregistrés du code installé de Hermes et des scripts (pour `enregistrer.py`).

Code de Hermes : un extrait `<fichier>.txt` garde, à leur numéro de ligne d'origine, les lignes
que Pulse lit (signatures, constantes, appels `_spawn_supervised(`, `create_task(` des
fonctions de démarrage, tuples de veilleurs, bloc des corvées, motifs déclarés) et vide les
autres : les lieux cités par le catalogue de la fixture sont ceux du code réel.

Scripts : seuls les appels et citations trouvés par `appels.detecter` sont gardés, réécrits
sous une forme que la même détection relit (un argv Python, une ligne de shell, un texte cité).
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path
from typing import Any

from empire_harnais.pulse import code_passerelle as cp
from empire_harnais.pulse import src_desktop, src_passerelle
from empire_harnais.pulse.appels import detecter
from empire_harnais.pulse.masque import masquer_texte

LIGNE = re.compile(
    r"^\s*(?:async\s+)?def\s|^\s*class\s|^\s*[A-Z_][A-Z0-9_]*\s*=\s*[\"\d]"
)
APPELS_GARDES = re.compile(
    r"\bdef\s+\w+\s*\(|\b_spawn_supervised\(|\bcreate_task\(|\bSupervisedTickerThread\("
    r"|\bDeliveryQueueWatch\(|_RECONNECT_WATCHERS\s*=\s*\("
)
FICHIER_CITE = re.compile(r"\b((?:gateway|cron|hermes_cli)/[\w.]+\.py)\b")
AUTRES = ("cron/scheduler_provider.py", "gateway/run_bootstrap.py",
          "hermes_cli/web_server_app.py", "hermes_cli/web_server.py")  # fmt: skip
FICHIERS_BASE = ("run.py", "run_startup.py", "run_watchers.py", "kanban_watchers.py",
                 "run_adapters.py", "run_goals.py", "run_notifications.py",
                 "run_profile_reconcile.py", "run_shutdown.py", "runtime_downgrade_exit.py",
                 "run_delivery_queue_watch.py")  # fmt: skip


def _portee(texte: str, debut: int) -> tuple[int, int]:
    """Lignes (première, dernière) de l'appel qui commence à `debut` (jusqu'à sa parenthèse)."""
    ouvrante = texte.find("(", debut)
    fin = cp.fin_appel(texte, ouvrante) if ouvrante >= 0 else debut
    return cp.ligne(texte, debut), cp.ligne(texte, fin)


def lignes_gardees(
    texte: str, motifs: list[str], bloc: tuple[str, str] | None
) -> set[int]:
    gardees = {
        i for i, lg in enumerate(texte.splitlines(), start=1) if LIGNE.search(lg)
    }
    for m in APPELS_GARDES.finditer(texte):
        a, b = _portee(texte, m.start())
        gardees.update(range(a, b + 1))
    for motif in motifs:
        i = texte.find(motif)
        if i >= 0:
            a, b = (
                _portee(texte, i) if motif.endswith("(") else (cp.ligne(texte, i),) * 2
            )
            gardees.update(range(a, b + 1))
    if bloc and (i := texte.find(bloc[0])) >= 0 and (j := texte.find(bloc[1], i)) >= 0:
        gardees.update(range(cp.ligne(texte, i), cp.ligne(texte, j) + 1))
    return gardees


def extrait_code(
    texte: str, motifs: list[str], bloc: tuple[str, str] | None = None
) -> str:
    gardees = lignes_gardees(texte, motifs, bloc)
    lignes = texte.splitlines()
    return (
        "\n".join(lg if i in gardees else "" for i, lg in enumerate(lignes, start=1))
        + "\n"
    )


def fichiers_du_code(code: Path, reglages_pulse: dict[str, Any]) -> list[str]:
    """Les fichiers que le recensement réel cite, plus les fichiers de base et les autres."""
    passerelle = reglages_pulse["passerelle"]
    taches = src_passerelle.recenser_taches(
        code,
        passerelle["taches"],
        passerelle["supplementaires"],
        passerelle["demarrage"],
    )
    cites = {f for t in taches for f in FICHIER_CITE.findall(t["preuve"])}
    spawn = {f"gateway/{f.name}" for f in cp.sources_gateway(code)
             if "_spawn_supervised(" in cp.lire(f) or "def _start_" in cp.lire(f)}  # fmt: skip
    base = {f"gateway/{n}" for n in FICHIERS_BASE}
    return sorted(cites | spawn | base | set(AUTRES))


def motifs_declares(reglages_pulse: dict[str, Any]) -> list[str]:
    motifs = [d["motif"] for d in reglages_pulse["passerelle"]["supplementaires"]]
    return motifs + [src_desktop.MOTIF_LANCEMENT, src_desktop.MOTIF_DEFINITION,
                     src_desktop.MOTIF_GARDE, "class InProcessCronScheduler"]  # fmt: skip


def ecrire_code(code: Path, sortie: Path, reglages_pulse: dict[str, Any]) -> list[str]:
    motifs = motifs_declares(reglages_pulse)
    bloc = ("def _start_gateway_housekeeping(", "def _start_cron_ticker(")
    ecrits = []
    for relatif in fichiers_du_code(code, reglages_pulse):
        source = code / relatif
        if not source.is_file():
            continue
        texte = source.read_text(encoding="utf-8")
        cible = sortie / f"{relatif}.txt"
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(
            extrait_code(texte, motifs, bloc if relatif == "gateway/run.py" else None),
            encoding="utf-8",
        )
        ecrits.append(relatif)
    return ecrits


# ---------------------------------------------------------------- scripts


def _forme(d: dict[str, Any], python: bool, secrets: list[str]) -> str:
    """Une ligne que `detecter` relit comme l'original : appel direct ou texte cité."""
    if python:
        if d["direct"] and d["source"].lstrip().startswith(("[", "(")):
            return "appel = " + masquer_texte(" ".join(d["source"].split()), secrets)
        if d["direct"]:
            return f"os.system({d['motif']!r})"
        return f"cite = {('(texte) ' + d['motif'])!r}"
    if d["direct"]:
        return masquer_texte(d["motif"], secrets)
    return f"echo {shlex.quote('(texte) ' + d['motif'])}"


def extrait_script(
    source: Path, cible: Path, motifs: list[str], chaines: list[dict[str, Any]],
    secrets: list[str],
) -> None:  # fmt: skip
    cible.parent.mkdir(parents=True, exist_ok=True)
    python = source.suffix == ".py"
    entete = "# extrait enregistré par tests/pulse/enregistrer.py : appels et citations seulement"
    # ruff: noqa (en tête d'un extrait Python) : des données relues par `ast`, jamais exécutées
    lignes = [entete] + (["# ruff: noqa"] if python else [])
    vus: set[str] = set()
    for d in detecter(source, motifs, chaines) if source.is_file() else []:
        ligne = _forme(d, python, secrets)
        if ligne not in vus:
            vus.add(ligne)
            lignes.append(ligne)
    cible.write_text("\n".join(lignes) + "\n", encoding="utf-8")

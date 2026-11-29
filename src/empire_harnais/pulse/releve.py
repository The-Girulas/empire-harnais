"""Le relevé brut indépendant : ce que disent les outils du système et de Hermes.

Commandes en lecture seule : `launchctl list`, `crontab -l`, `hermes profile list`,
`hermes -p <p> cron list --all` (l'option inclut les routines désactivées et terminées,
hermes_cli/cron.py:177-206), `hermes -p <p> webhook list`, `hermes kanban boards list`, et,
pour chaque board relevé, `hermes kanban --board <b> diagnostics --json` (W2, R62 ;
pulse/diagnostics.py), réduite à des jetons.
Les sorties sont masquées (cibles de livraison, affectations, motifs de clés) avant d'être
gardées ou analysées ; un relevé enregistré se relit tel quel (fixtures, preuves).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais.garde import profil_hermes
from empire_harnais.pulse import diagnostics
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse.masque import (
    masquer_cibles_dans,
    masquer_motifs,
    masquer_texte,
)
from empire_harnais.pulse.src_cron import analyser_ligne

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
BLOC_ROUTINE = re.compile(r"^\s{2}([0-9a-f]{6,})\s+\[(\w+)\]\s*$")
CHAMP_ROUTINE = re.compile(
    r"^\s{4}(Name|Schedule|Script|Monitor|Mode|Deliver|Skills):\s+(.*)$"
)
NOM_PROFIL = re.compile(r"^[A-Za-z0-9][\w.-]*$")
BADGES = {
    "active": "actif",
    "paused": "en_pause",
    "disabled": "desactive",
    "completed": "termine",
}
# Le début du texte gardé quand une commande n'a pas pu tourner (voir _executer).
ECHEC = "# commande en échec"
# Ce que `cron list` imprime pour un profil sans routine (hermes_cli/cron.py:190-193).
SANS_ROUTINE = "No scheduled jobs in profile"


def _executer(argv: list[str], delai: int, racine: Path | None = None) -> str:
    """`racine` (`chemins.hermes`) marque un appel de hermes (M10, garde/profil_hermes.py) :
    son environnement vise le profil nommé, et une marque du repli de Hermes, quel que soit le
    code de retour, en fait une commande en échec."""
    env = (
        None
        if racine is None
        else profil_hermes.environnement(argv, racine, os.environ)
    )
    try:
        r = subprocess.run(
            argv, capture_output=True, text=True, timeout=delai, check=False, env=env
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"{ECHEC} : {' '.join(argv)} ({type(exc).__name__})\n"
    if racine is not None:
        try:
            profil_hermes.verifier(profil_hermes.profil_nomme(argv), r.stdout, r.stderr)
        except profil_hermes.ProfilIncertain as exc:
            return f"{ECHEC} : {' '.join(argv)} ({exc})\n"
    return ANSI.sub("", r.stdout + (r.stderr if r.returncode else ""))


def defaut_de_capture(nom: str, texte: str) -> str | None:
    """Pourquoi une capture ne prouve rien, ou None si elle se lit.

    Une liste de routines lisible porte au moins un bloc de routine ou la phrase des profils
    sans routine : un avertissement seul (magasin illisible, hermes_cli/cron.py:180-182 et
    433-444) ou une trace d'erreur ne dit rien des routines.
    """
    if not texte.strip():
        return "sortie vide"
    if texte.lstrip().startswith(ECHEC):
        return texte.strip().splitlines()[0][2:]
    sans_contenu = SANS_ROUTINE not in texte and not any(
        BLOC_ROUTINE.match(lg) for lg in texte.splitlines()
    )
    if nom.startswith("cron-") and sans_contenu:
        return f"ni bloc de routine ni « {SANS_ROUTINE} » (hermes_cli/cron.py:191)"
    return None


def masquer_fichier(nom: str, texte: str, motifs: list[str]) -> str:
    """Crontab : affectations et clés ; sorties de Hermes : cibles de livraison et clés."""
    if nom == "crontab.txt":
        return masquer_texte(texte, motifs)
    return masquer_motifs(masquer_cibles_dans(texte), motifs)


def capturer(reglages: dict[str, Any]) -> dict[str, str]:
    """Le relevé brut, un texte par fichier, masqué."""
    voulues = set(rg.sources(reglages))
    hermes = rg.commande_hermes(reglages)
    racine = rg.dossier_hermes(reglages)
    delai = int(rg.v(reglages, "commandes.delai_s", 120))
    motifs = rg.motifs_secrets(reglages)
    textes: dict[str, str] = {}
    if "launchagents" in voulues:
        textes["launchctl.txt"] = _executer(["launchctl", "list"], delai)
    if "crontab" in voulues:
        textes["crontab.txt"] = _executer(["crontab", "-l"], delai)
    if voulues & {"cron_hermes", "webhooks"}:
        textes["profils.txt"] = _executer([*hermes, "profile", "list"], delai, racine)
        for profil in profils_du_releve(textes["profils.txt"]):
            if "cron_hermes" in voulues:
                textes[f"cron-{profil}.txt"] = _executer(
                    [*hermes, "-p", profil, "cron", "list", "--all"], delai, racine
                )
            if "webhooks" in voulues:
                textes[f"webhook-{profil}.txt"] = _executer(
                    [*hermes, "-p", profil, "webhook", "list"], delai, racine
                )
    if "kanban" in voulues:
        textes["kanban-boards.txt"] = _executer(
            [*hermes, "kanban", "boards", "list"], delai, racine
        )
        textes.update(
            capturer_diagnostics(hermes, delai, textes["kanban-boards.txt"], racine)
        )
    return {nom: masquer_fichier(nom, texte, motifs) for nom, texte in textes.items()}


def capturer_diagnostics(
    hermes: list[str], delai: int, boards_txt: str, racine: Path | None = None
) -> dict[str, str]:
    """W2 (R62) : `kanban diagnostics --json` de chaque board relevé, réduit à des jetons
    (pulse/diagnostics.py). Une sortie illisible est gardée comme une commande en échec."""
    if defaut_de_capture("kanban-boards.txt", boards_txt):
        return {}
    textes = {}
    for board in analyser_boards(boards_txt):
        if diagnostics.board_du_fichier(diagnostics.nom_du_fichier(board)) is None:
            continue  # un nom hors forme ne devient pas un nom de fichier
        argv = [*hermes, "kanban", "--board", board, "diagnostics", "--json"]
        brut = _executer(argv, delai, racine)
        try:
            texte = brut if brut.startswith(ECHEC) else diagnostics.reduire(brut)
        except diagnostics.SortieIllisible as exc:
            texte = f"{ECHEC} : kanban --board {board} diagnostics --json, sortie illisible ({exc})\n"
        textes[diagnostics.nom_du_fichier(board)] = texte
    return textes


def fichiers_attendus(sources: list[str], profils: list[str]) -> list[str]:
    """Les fichiers qu'un relevé complet porte selon `pulse.sources`, comme `capturer` les nomme."""
    voulues = set(sources)
    attendus = []
    if "launchagents" in voulues:
        attendus.append("launchctl.txt")
    if "crontab" in voulues:
        attendus.append("crontab.txt")
    if voulues & {"cron_hermes", "webhooks"}:
        attendus.append("profils.txt")
    for profil in sorted(set(profils)):
        if "cron_hermes" in voulues:
            attendus.append(f"cron-{profil}.txt")
        if "webhooks" in voulues:
            attendus.append(f"webhook-{profil}.txt")
    if "kanban" in voulues:
        attendus.append("kanban-boards.txt")
    return attendus


def enregistrer(textes: dict[str, str], dossier: Path) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, texte in textes.items():
        (dossier / nom).write_text(texte, encoding="utf-8")
    meta = {
        "releve_le": datetime.now().astimezone().isoformat(timespec="seconds"),
        "fichiers": sorted(textes),
    }
    (dossier / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return dossier


def lire(dossier: Path) -> dict[str, str]:
    return {
        f.name: f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.txt"))
    }


def date_du_releve(dossier: Path | None) -> str | None:
    if dossier is None:
        return datetime.now().astimezone().isoformat(timespec="seconds")
    meta = dossier / "meta.json"
    if meta.is_file():
        return json.loads(meta.read_text(encoding="utf-8")).get("releve_le")
    return None


# ---------------------------------------------------------------- analyse


def profils_du_releve(texte: str) -> list[str]:
    noms = []
    for ligne in texte.splitlines():
        brute = ligne.strip().lstrip("◆●*→ ").strip()
        if (
            not brute
            or brute.startswith(("Profile", "─", "-"))
            or set(brute) <= set("─ ")
        ):
            continue
        nom = brute.split()[0]
        if NOM_PROFIL.match(nom):
            noms.append(nom)
    return noms


def analyser_cron_list(texte: str) -> dict[str, dict[str, Any]]:
    routines: dict[str, dict[str, Any]] = {}
    courant: dict[str, Any] | None = None
    for ligne in texte.splitlines():
        if m := BLOC_ROUTINE.match(ligne):
            courant = {
                "etat": BADGES.get(m.group(2), m.group(2)),
                "sans_agent": False,
                "monitor": None,
                "script": None,
            }
            routines[m.group(1)] = courant
        elif courant is not None and (m := CHAMP_ROUTINE.match(ligne)):
            cle, valeur = m.group(1), m.group(2).strip()
            if cle == "Mode":
                courant["sans_agent"] = valeur.startswith("no-agent")
            elif cle == "Monitor":
                courant["monitor"] = valeur.split(" (")[0]
            else:
                courant[cle.lower()] = valeur
    return routines


def analyser_launchctl(texte: str) -> dict[str, dict[str, str]]:
    sortie = {}
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) != 3 or champs[2] == "Label":
            continue
        sortie[champs[2].strip()] = {
            "pid": champs[0].strip(),
            "statut": champs[1].strip(),
        }
    return sortie


def analyser_webhook_list(texte: str) -> dict[str, Any]:
    if "not enabled" in texte:
        return {"actif": False, "routes": []}
    routes = re.findall(r"^\s+◆\s+(\S+)", texte, flags=re.MULTILINE)
    return {"actif": True, "routes": sorted(routes)}


def analyser_boards(texte: str) -> list[str]:
    slugs = []
    for ligne in texte.splitlines():
        mots = [m for m in ligne.split() if m not in ("●", "*", "→")]
        if not mots or mots[0] in ("SLUG", "Current") or mots[0].endswith(":"):
            continue
        slugs.append(mots[0])
    return slugs


def analyser(tous: dict[str, str]) -> dict[str, Any]:
    """Le relevé brut, mis en forme pour la comparaison.

    Une capture illisible (en échec, vide, liste de routines sans contenu reconnu) est dite
    dans `illisibles` et laissée hors de l'analyse : elle vaut une capture absente.
    """
    illisibles = {n: r for n, t in tous.items() if (r := defaut_de_capture(n, t))}
    textes = {n: t for n, t in tous.items() if n not in illisibles}
    analyse: dict[str, Any] = {"fichiers": sorted(tous), "illisibles": illisibles}
    if "launchctl.txt" in textes:
        analyse["launchctl"] = analyser_launchctl(textes["launchctl.txt"])
    if "crontab.txt" in textes:
        lignes = [analyser_ligne(lg) for lg in textes["crontab.txt"].splitlines()]
        analyse["crontab"] = [lg for lg in lignes if lg]
    if "profils.txt" in textes:
        analyse["profils"] = profils_du_releve(textes["profils.txt"])
    cron = {
        n[5:-4]: analyser_cron_list(t)
        for n, t in textes.items()
        if n.startswith("cron-")
    }
    if cron:
        analyse["cron"] = cron
    webhooks = {
        n[8:-4]: analyser_webhook_list(t)
        for n, t in textes.items()
        if n.startswith("webhook-")
    }
    if webhooks:
        analyse["webhooks"] = webhooks
    if "kanban-boards.txt" in textes:
        analyse["boards"] = analyser_boards(textes["kanban-boards.txt"])
    diag: dict[str, Any] = {}
    for nom, texte in textes.items():
        board = diagnostics.board_du_fichier(nom)
        if board is None:
            continue
        try:
            diag[board] = diagnostics.lire(texte)
        except diagnostics.SortieIllisible as exc:
            illisibles[nom] = str(exc)
    if diag:
        analyse["diagnostics"] = diag
    return analyse

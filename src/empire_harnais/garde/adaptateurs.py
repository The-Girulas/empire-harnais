"""Les trois adaptateurs du garde : le crochet de Claude Code, l'enrobage de `hermes`, la carte.

Le crochet suit le protocole `PreToolUse` de Claude Code (https://code.claude.com/docs/en/hooks,
relu le 28 octobre 2026, fichier `hooks.md`) :
- l'entrée arrive en JSON sur stdin : `session_id`, `cwd`, `hook_event_name`, `tool_name`,
  `tool_input`, `tool_use_id`... (« Common input fields », « PreToolUse input ») ;
- `tool_input.command` pour Bash ; `tool_input.file_path`, toujours absolu, pour Write et Edit ;
- le code de sortie 2 bloque l'appel et Claude lit stderr comme motif (« Exit code 2 »,
  « Exit code 2 behavior per event ») ; 0 sans sortie laisse le flux de permissions normal.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from typing import Any

from empire_harnais.garde import hermes_vocabulaire as vocab
from empire_harnais.garde import journal
from empire_harnais.garde import regles as _regles
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.hermes_argv import actions_hermes, resume
from empire_harnais.garde.reglages import Reglages, construire
from empire_harnais.garde.regles import Action, Verdict, verifier

CODE_BLOCAGE_CLAUDE = 2  # hooks.md, « Exit code 2 » : bloque l'appel d'outil
OUTILS_FICHIER = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path"}
OUTILS_FICHIER["NotebookEdit"] = "notebook_path"


def _reglages(reglages: dict[str, Any] | Reglages | None) -> Reglages:
    return reglages if isinstance(reglages, Reglages) else construire(reglages)


def juger_claude(
    entree: dict[str, Any], reg: Reglages, env: dict[str, str] | None = None
) -> tuple[Verdict, str]:
    """(verdict, résumé sans contenu) d'un appel d'outil de Claude Code."""
    outil = str(entree.get("tool_name") or "")
    params = entree.get("tool_input") or {}
    cwd = str(entree.get("cwd") or os.getcwd())
    if outil == "Bash":
        commande = str(params.get("command") or "")
        actions = analyser_bash(commande, cwd, reg, env)
        return verifier(actions, reg), _noms_bash(actions)
    if outil in OUTILS_FICHIER:
        chemin = str(params.get(OUTILS_FICHIER[outil]) or "")
        if not chemin:
            return Verdict(True), outil
        return verifier(Action("ecriture", chemin=chemin, detail=outil), reg), outil
    return Verdict(True), outil


def _noms_bash(actions: list[Action]) -> str:
    """Le résumé d'une commande Bash : la tête de chaque `detail`, avant « : ».

    Chaque `detail` ne porte que des mots connus : un nom de programme à la forme d'un nom
    (`bash_outils.programme`), un mot fixe du garde (« redirection >> », « sed -i »), une
    sous-commande relevée (`launchctl`, `git`) ou le résumé de `hermes_argv.resume`.
    """
    return ", ".join(sorted({a.detail.split(" : ")[0] for a in actions if a.detail}))


def message_blocage(verdict: Verdict) -> str:
    lignes = ["Garde de l'Empire : appel refusé."] + [
        f"- {m.message}" for m in verdict.motifs
    ]
    return "\n".join(lignes)


def crochet_claude(
    texte: str,
    reglages: dict[str, Any] | Reglages | None = None,
    env: dict[str, str] | None = None,
) -> tuple[int, str]:
    """(code de sortie, message pour stderr) du crochet PreToolUse. Échoue fermé."""
    try:
        reg = _reglages(reglages)
    except Exception as e:  # réglages illisibles : on bloque, faute de pouvoir juger
        return CODE_BLOCAGE_CLAUDE, f"Garde de l'Empire : réglages illisibles ({e})."
    try:
        entree = json.loads(texte)
        if not isinstance(entree, dict):
            raise ValueError("l'entrée n'est pas un objet JSON")
        verdict, resume_ = juger_claude(entree, reg, env)
    except Exception as e:  # le garde ne laisse rien passer sur une erreur
        verdict = Verdict(
            False, (_regles.Motif("erreur", "garde", f"Garde en erreur : {e}"),)
        )
        entree, resume_ = {}, "erreur"
    params = entree.get("tool_input")
    commande = params.get("command") if isinstance(params, dict) else None
    texte_journal = commande if isinstance(commande, str) else None
    ligne = journal.entree(
        "claude", verdict, str(entree.get("tool_name") or ""), resume_, texte_journal
    )
    journal.consigner(reg, ligne)
    if verdict.accepte:
        return 0, ""
    return CODE_BLOCAGE_CLAUDE, message_blocage(verdict)


def main_crochet() -> int:
    """Point d'entrée du crochet : lit stdin, écrit le motif sur stderr, rend 0 ou 2."""
    code, message = crochet_claude(sys.stdin.read())
    if message:
        print(message, file=sys.stderr)
    return code


def enrober_hermes(
    argv: list[str],
    reglages: dict[str, Any] | Reglages | None = None,
    executer: bool = True,
    cwd: str | None = None,
) -> tuple[int, Verdict]:
    """Juge un appel `hermes` ; s'il est accepté et `executer`, le lance et rend son code."""
    reg = _reglages(reglages)
    if argv[:1] == ["--"]:
        argv = argv[1:]
    mots_ = ("hermes", *argv)  # pour une autorisation qui nomme sa commande
    actions = [
        replace(a, argv=mots_) for a in actions_hermes(argv, reg, cwd or os.getcwd())
    ]
    verdict = verifier(actions, reg)
    ligne = journal.entree("hermes", verdict, "hermes", resume(argv), " ".join(argv))
    journal.consigner(reg, ligne)
    if not verdict.accepte:
        return 1, verdict
    if not executer:
        return 0, verdict
    return subprocess.call([*reg.commande_hermes, *argv]), verdict


def verifier_carte(
    board: str | None,
    assigne: str | None,
    reglages: dict[str, Any] | Reglages | None = None,
    *,
    appelant: object = None,
) -> Verdict:
    """Pour le plugin `empire` (vague 2) : refuse une carte de production vers un profil d'essai
    ou garé (Q48), et journalise le verdict. Avec `appelant` (la porte d'assignation, J2 M1),
    refuse aussi une carte d'un appelant hors service vers un profil en service, sur tout board
    (`regles.verifier_carte`) ; la même ligne du journal porte alors tous les motifs.

    Deux outils d'agent assignent une carte, le plugin appelle donc ceci dans le
    `pre_tool_call` de chacun : `kanban_create` avec `assigne = args["assignee"]`
    (tools/kanban_tools.py:1095-1100), et `kanban_request_review` avec
    `assigne = args["reviewer"]`, qui réassigne la carte avant la revue
    (tools/kanban_tools_schemas.py:244-247, tools/kanban_tools.py:890-903,
    hermes_cli/kanban_db.py:3262-3270). Sans `reviewer`, rien n'est réassigné : `assigne`
    vaut None et la carte est acceptée. `board` vient de `args["board"]`, sinon du board
    épinglé du worker (`HERMES_KANBAN_BOARD`) ; absent, il est refusé comme cible implicite.
    """
    reg = _reglages(reglages)
    verdict = _regles.verifier_carte(board, assigne, reg, appelant=appelant)
    # Le board et l'assigné viennent des arguments de l'agent : seuls des noms passent au journal.
    resume_ = f"carte board={vocab.nom(board)} assigne={vocab.nom(assigne) if assigne else '-'}"
    journal.consigner(reg, journal.entree("carte", verdict, "kanban", resume_))
    return verdict

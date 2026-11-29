"""La sortie de crise à l'approbation native de Hermes (V25-6, G10 point 7 ; arbitrage 11).

`empire crise redescendre <mode>` vers le mode de rang 0 (`crise.modes`, le premier) est la
sortie de crise : un geste que tranche le principal. Lancé par un agent, il passe la porte
d'approbation humaine de Hermes. Le Hermes installé l'offre à un plugin : un rappel `pre_tool_call`
qui rend `{"action": "approve", "message": ..., "rule_key": ...}` soumet l'outil, quel qu'il
soit, à la même porte que les commandes dangereuses du terminal (invite de la ligne de commande,
attente de la passerelle, refus à l'échéance), et un refus d'un autre rappel l'emporte
(hermes_cli/plugins.py:1939-1992, `_get_pre_tool_call_directive_details` ;
hermes_cli/plugins_dispatch.py, `_resolve_block_from_details` ;
tools/approval.py:1121-1145, `request_tool_approval`). Sans humain ni passerelle, la porte
refuse (`fail_closed_when_no_human`) ; une routine suit `approvals.cron_mode`.

Ce module rend la directive ; le plugin `empire` l'enregistre. Il ne lit que `crise.modes` et le
registre des modes (`registre.etat`, pour la clé de la règle). Il ne lève jamais.

Ce qui est jugé : l'outil `terminal` (`command`), découpé comme le ferait le shell, chaque
`crise ... redescendre <mode>` qui s'y trouve ; l'outil `execute_code` (`code`), du Python que
rien ne découpe : un code qui nomme `crise` et `redescendre` est soumis. Un mode illisible (une
variable, un texte qui ne se découpe pas, un mode absent) est soumis aussi : le doute demande.

Limites. La clé de la règle (`rule_key`) porte l'heure du mode en cours : un « toujours » donné
à l'invite ne vaut que pour cette crise, pas pour la suivante. Un `hermes kanban` ou un script
qui écrit au registre sans passer par `empire crise redescendre` n'est pas vu ici.
"""

from __future__ import annotations

import logging
import shlex
from typing import Any

from empire_harnais.crise import modes, registre

logger = logging.getLogger(__name__)

VERBE = "redescendre"
MODULE = "crise"
OUTIL_TERMINAL = "terminal"
OUTIL_CODE = "execute_code"
OPTIONS_A_VALEUR = frozenset(
    {"--auteur", "--raison", "--critere", "--accord", "--config"}
)
SEPARATEURS = frozenset({";", "&&", "||", "|", "&", "(", ")"})
REGLE = "empire_crise_sortie"


def _jetons(texte: str) -> list[str] | None:
    """Le texte découpé comme par le shell, séparateurs isolés ; None s'il ne se découpe pas."""
    lex = shlex.shlex(texte, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        return list(lex)
    except ValueError:
        return None


def _est_module(jeton: str) -> bool:
    return jeton == MODULE or jeton.endswith(f"empire_harnais.{MODULE}")


def _mode_apres(jetons: list[str], debut: int) -> str | None:
    """Le premier argument positionnel après `redescendre`, les options sautées."""
    i = debut
    while i < len(jetons) and jetons[i] not in SEPARATEURS:
        jeton = jetons[i]
        if jeton in OPTIONS_A_VALEUR:
            i += 2
            continue
        if jeton.startswith("-"):
            i += 1
            continue
        return jeton
    return None


def modes_vises(texte: str) -> list[str | None] | None:
    """Le mode visé par chaque `crise ... redescendre` d'une commande du terminal (None : mode
    illisible) ; [] s'il n'y en a aucune ; None si le texte ne se découpe pas."""
    jetons = _jetons(texte)
    if jetons is None:
        return None
    vises: list[str | None] = []
    module_vu = False
    for i, jeton in enumerate(jetons):
        if jeton in SEPARATEURS:
            module_vu = False
        elif _est_module(jeton):
            module_vu = True
        elif jeton == VERBE and module_vu:
            vises.append(_mode_apres(jetons, i + 1))
            module_vu = False
    return vises


def _rang_zero(reglages: dict[str, Any] | None) -> str:
    return modes.modes(reglages)[0]


def _cle(reglages: dict[str, Any] | None) -> str:
    try:
        depuis = registre.etat(reglages).get("depuis")
    except Exception:  # noqa: BLE001 : le registre illisible ne retient pas la demande
        depuis = None
    return f"{REGLE}:{depuis or 'sans-registre'}"


def _directive(mode: str | None, reglages: dict[str, Any] | None) -> dict[str, str]:
    cible = mode if mode else "un mode illisible"
    return {
        "action": "approve",
        "message": (
            f"Empire, sortie de crise : empire crise {VERBE} vers {cible} (rang 0, "
            f"{_rang_zero(reglages)}) est un geste du principal ; son accord est requis "
            "(skill crise, sortir.md)."
        ),
        "rule_key": _cle(reglages),
    }


def demande(
    tool_name: Any, args: Any, reglages: dict[str, Any] | None
) -> dict[str, str] | None:
    """La directive `approve` de Hermes pour une sortie de crise vers le rang 0, sinon None."""
    try:
        args = args if isinstance(args, dict) else {}
        if tool_name == OUTIL_CODE:
            code = args.get("code")
            if isinstance(code, str) and MODULE in code and VERBE in code:
                return _directive(None, reglages)
            return None
        if tool_name != OUTIL_TERMINAL:
            return None
        texte = args.get("command")
        if not isinstance(texte, str) or VERBE not in texte:
            return None
        vises = modes_vises(texte)
        if vises is None:
            return _directive(None, reglages) if MODULE in texte else None
        zero = _rang_zero(reglages)
        for mode in vises:
            if mode is None or "$" in mode or "`" in mode or mode == zero:
                return _directive(mode, reglages)
        return None
    except Exception as e:  # noqa: BLE001 : le doute demande, jamais ne lève
        logger.error("crise : approbation en panne (%s)", type(e).__name__)
        return {
            "action": "approve",
            "message": "Empire, sortie de crise : jugement en panne ; l'accord est requis.",
            "rule_key": f"{REGLE}:panne",
        }


class Crochet:
    """Le rappel `pre_tool_call` de la sortie de crise ; `source()` rend empire.yaml chargé."""

    def __init__(self, source: Any) -> None:
        self.source = source

    def pre_tool_call(
        self, tool_name: str = "", args: Any = None, **_charge: Any
    ) -> dict[str, str] | None:
        try:
            reglages = self.source()
        except Exception as e:  # noqa: BLE001 : réglages illisibles, les défauts de K
            logger.error("crise : réglages illisibles (%s)", type(e).__name__)
            reglages = None
        return demande(tool_name, args, reglages)

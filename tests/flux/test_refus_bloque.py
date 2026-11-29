"""Les refus hors du terminal s'écrivent « bloque » (W2, R23) : refus d'approbation de
computer_use, écriture de la config SSH par write_file ou patch, execute_code refusé par le juge
sans personne, et tout refus `_blocked` sans personne.

La marque : chaque refus des portes d'approbation de Hermes ouvre son message par la constante
« BLOCKED » (gabarits de tools/approval.py:618-620, 712-760, 788-793, 1004-1026, 1139-1146,
1250 ; tools/file_tools_write_guards.py:273, 379 ; tools/computer_use/tool.py:399-400), que l'outil
rend sous la clé `error` (tools/computer_use/tool.py:404 ; tools/registry.py:1075-1078 ;
tools/code_execution_tool.py:530-535). Seul ce préfixe est comparé à une constante : rien du
message n'est recopié. Le relevé des gabarits dans le code installé est figé ici (AST) ; les
vrais refus de Hermes passent par le vrai crochet dans tests/flux/test_hermes_reel.py.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from empire_harnais.flux.appels import refus_par_message
from empire_harnais.flux.crochets import Observateur

from . import charges_hermes as ch
from .conftest import lignes_du_flux, octets_du_flux

RACINE_HERMES = Path.home() / ".hermes" / "hermes-agent"
PREFIXES = ["BLOCKED"]
# Des messages tirés des gabarits réels (la suite après le préfixe est du contenu d'essai).
REFUS_COMPUTER_USE = json.dumps(
    {"error": "BLOCKED: computer_use `click` CONTENU-REFUS", "action": "click"}
)
REFUS_SSH = json.dumps(
    {"error": "BLOCKED: write to SSH config file(s) (CONTENU-REFUS)"}
)
REFUS_JUGE = json.dumps(
    {
        "status": "error",
        "error": "BLOCKED by smart approval: CONTENU-REFUS",
        "tool_calls_made": 0,
        "duration_seconds": 0,
    }
)


@pytest.fixture
def observateur(reglages, tmp_path, monkeypatch) -> Observateur:
    home = Path(reglages["chemins"]["hermes"]) / "profiles" / "juriste"
    home.mkdir(parents=True)
    for nom in (
        "HERMES_KANBAN_TASK",
        "HERMES_KANBAN_BOARD",
        "HERMES_PROFILE",
        "HERMES_PROFILE_NAME",
    ):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setenv("HERMES_HOME", str(home))
    return Observateur(reglages)


@pytest.mark.parametrize(
    "outil, resultat",
    [
        ("computer_use", REFUS_COMPUTER_USE),
        ("write_file", REFUS_SSH),
        ("patch", REFUS_SSH),
        ("execute_code", REFUS_JUGE),
    ],
    ids=["computer_use", "write_file-ssh", "patch-ssh", "execute_code-juge"],
)
def test_un_refus_hors_terminal_s_ecrit_bloque(observateur, reglages, outil, resultat):
    observateur.post_tool_call(**ch.post_tool_call_refus_hors_terminal(outil, resultat))
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["statut"], ligne["outil"]) == ("bloque", outil)
    brut = octets_du_flux(reglages).decode("utf-8")
    assert "CONTENU" not in brut and "BLOCKED" not in brut


def test_le_prefixe_est_un_reglage(observateur, reglages):
    reglages["flux"]["prefixes_refus"] = ["REFUSE"]
    observateur.post_tool_call(
        **ch.post_tool_call_refus_hors_terminal("computer_use", REFUS_COMPUTER_USE)
    )
    assert lignes_du_flux(reglages)[0]["statut"] == "erreur"


@pytest.mark.parametrize(
    "resultat",
    [
        json.dumps({"error": "NameError: x"}),
        json.dumps(
            {"error": "Blocked: cannot restart the gateway"}
        ),  # autre casse : un garde, pas une approbation
        json.dumps({"error": " BLOCKED après un blanc ? non"}),
        json.dumps({"status": "error", "error": 3}),
        json.dumps(["BLOCKED"]),
        "BLOCKED: du texte brut, pas un objet",
        "{illisible",
        None,
    ],
)
def test_une_erreur_ordinaire_n_est_pas_un_refus(resultat):
    assert refus_par_message(resultat, PREFIXES) is False


def test_le_resultat_deja_lu_en_dictionnaire_est_compris():
    assert refus_par_message({"error": "BLOCKED: x"}, PREFIXES) is True
    assert refus_par_message({"error": "BLOCKED: x"}, []) is False


# ---------------------------------------------------------------- les gabarits du code installé


def _gauche(noeud: ast.AST) -> str | None:
    """Le texte littéral de tête d'une expression de chaîne (constante, f-chaîne, concaténation)."""
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return noeud.value
    if isinstance(noeud, ast.JoinedStr):
        tete = noeud.values[0] if noeud.values else None
        return tete.value if isinstance(tete, ast.Constant) else ""
    if isinstance(noeud, ast.BinOp) and isinstance(noeud.op, ast.Add):
        return _gauche(noeud.left)
    return None


GABARITS = {"notify_failed", "gateway_refused", "transport_denied", "cli_timeout", "cli_denied",
            "no_human_block_message", "cron_deny_message", "single_query_deny_message"}  # fmt: skip


def gabarits_de_refus(source: str) -> list[tuple[int, str]]:
    """(ligne, tête) de chaque gabarit de refus : arguments nommés des portes, `blocked = …`,
    les messages de `_denied(…)`, et le `message` des dictionnaires de refus (`approved: False`)."""
    trouves: list[tuple[int, str]] = []
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.keyword) and n.arg in GABARITS:
            tete = _gauche(n.value)
            if tete:  # "" : pas de gabarit (transport_denied="")
                trouves.append((n.value.lineno, tete))
        elif isinstance(n, ast.Assign) and any(
            isinstance(c, ast.Name) and c.id == "blocked" for c in n.targets
        ):
            if (tete := _gauche(n.value)) is not None:
                trouves.append((n.lineno, tete))
        elif (
            isinstance(n, ast.Call)
            and getattr(n.func, "id", None) == "_denied"
            and n.args
            and (tete := _gauche(n.args[0])) is not None
        ):
            trouves.append((n.lineno, tete))
        elif isinstance(n, ast.Dict):
            cles = [k.value if isinstance(k, ast.Constant) else None for k in n.keys]
            # Une approbation en attente (`status` pending_approval ou approval_required,
            # tools/approval.py:567-600) n'est pas un refus : l'appel attend une personne.
            if "approved" in cles and "message" in cles and "status" not in cles:
                approuve = n.values[cles.index("approved")]
                if isinstance(approuve, ast.Constant) and approuve.value is False:
                    tete = _gauche(n.values[cles.index("message")])
                    if tete is not None:
                        trouves.append((n.lineno, tete))
    return trouves


exige_hermes = pytest.mark.skipif(
    not (RACINE_HERMES / "tools" / "approval.py").is_file(),
    reason="Hermes installé absent sur cette machine",
)


@exige_hermes
@pytest.mark.parametrize(
    "fichier",
    [
        "tools/approval.py",
        "tools/file_tools_write_guards.py",
        "tools/computer_use/tool.py",
    ],
)
def test_chaque_gabarit_de_refus_du_code_installe_s_ouvre_par_le_prefixe(fichier):
    source = (RACINE_HERMES / fichier).read_text(encoding="utf-8")
    gabarits = gabarits_de_refus(source)
    assert gabarits, f"aucun gabarit trouvé dans {fichier}"
    hors = [
        (ligne, tete[:40]) for ligne, tete in gabarits if not tete.startswith("BLOCKED")
    ]
    assert hors == []


@exige_hermes
def test_la_marque_du_message_d_une_porte_inconnue_est_le_message_lui_meme():
    """`block_message` (tools/approval.py:618-620) : le refus sans personne en cron, -q et sur
    une plateforme sans personne commence par « BLOCKED: »."""
    source = (RACINE_HERMES / "tools" / "approval.py").read_text(encoding="utf-8")
    (fonction,) = [
        n for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.FunctionDef) and n.name == "block_message"
    ]  # fmt: skip
    (retour,) = [n for n in ast.walk(fonction) if isinstance(n, ast.Return)]
    assert _gauche(retour.value).startswith("BLOCKED: ")

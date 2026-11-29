"""V2-3, V23-15 et V23-16 : les défauts déclarés, et le module agnostique, borné, sourcé.

Spécification : `[source privée]` du dépôt de la campagne. Les essais à deux
valeurs de chaque clé sont dans les autres fichiers `test_v2_3_*.py`, nommés au tableau
d'intégration de la spécification.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
PULSE = RACINE / "src" / "empire_harnais" / "pulse"
NEUFS = ("couts.py", "crochets.py", "suivi.py")
INTERDITS_TEXTE = (
    "Le Monarque",
    "Amadeus",
    "amadeus",
    "Monarque",
    "pegase",
    "pegase",
    "/Users/",
)
INTERDITS_IMPORT = {"subprocess", "socket", "urllib", "http", "requests", "httpx"}

DEFAUTS = {
    "pulse.cout.sources": [
        "session_model_usage", "executions", "usage_audit", "auxiliaires", "admissions",
    ],
    "pulse.cout.plafonds": {},
    "pulse.cout.preuve_sessions_max": 5,
    "pulse.cout.board": None,
    "pulse.retours.minimum": 10,
    "pulse.retours.hausse_semaines": 3,
}  # fmt: skip


def couts():
    return importlib.import_module("empire_harnais.pulse.couts")


# ------------------------------------------------------------------ V23-15


def test_v23_15_defauts_declares() -> None:
    assert couts().DEFAUTS == DEFAUTS


@pytest.mark.parametrize("cle", sorted(DEFAUTS))
def test_v23_15_reglage_rend_le_defaut(cle: str) -> None:
    assert couts().reglage({}, cle) == DEFAUTS[cle]


def test_v23_15_reglage_rend_la_valeur() -> None:
    reglages = {"pulse": {"cout": {"preuve_sessions_max": 2}}}
    assert couts().reglage(reglages, "pulse.cout.preuve_sessions_max") == 2


# ------------------------------------------------------------------ V23-16


@pytest.mark.parametrize("nom", NEUFS)
def test_v23_16_agnostique(nom: str) -> None:
    texte = (PULSE / nom).read_text(encoding="utf-8")
    trouves = [mot for mot in INTERDITS_TEXTE if mot in texte]
    assert trouves == []


@pytest.mark.parametrize("nom", NEUFS)
def test_v23_16_aucun_processus_ni_reseau(nom: str) -> None:
    arbre = ast.parse((PULSE / nom).read_text(encoding="utf-8"))
    importes: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            importes |= {a.name.split(".")[0] for a in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            importes.add(noeud.module.split(".")[0])
    assert importes & INTERDITS_IMPORT == set()


def test_v23_16_charger_tient() -> None:
    """Redit à l'intégration de la vague 2 : le schéma déclare `pulse.cout` et `pulse.retours`,
    `pulse/defauts.yaml` les porte avec les défauts du code (`couts.DEFAUTS`), et le chargement
    tient."""
    reglages = config.charger(RACINE / "empire.yaml")
    for cle, defaut in DEFAUTS.items():
        assert config.valeur(reglages, cle) == defaut, cle


@pytest.mark.parametrize(
    ("nom", "sources"),
    [
        (
            "crochets.py",
            ("agent/auxiliary_hooks.py", "gateway/run_inbound_consumer.py"),
        ),
        (
            "couts.py",
            ("hermes_state_schema.py", "cron/executions.py", "cron/scheduler.py"),
        ),
    ],
)
def test_v23_16_docstring_sourcee(nom: str, sources: tuple[str, ...]) -> None:
    doc = ast.get_docstring(ast.parse((PULSE / nom).read_text(encoding="utf-8"))) or ""
    assert [s for s in sources if s not in doc] == []

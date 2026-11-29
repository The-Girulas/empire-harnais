"""H4-9 (PO-10) : la relève apprend à comparer `hermes.constats.boucle_blocage` au code installé.

Spécification : [source privée], H4-9. Tests
d'acceptation de l'auteur neuf de la correction H4, écrits avant le code ; le soldat ne les
récrit pas.

Le choix de l'auteur, sur preuve : la constante existe au premier niveau du code installé de
Hermes, `hermes_cli/kanban_db.py:114 : BLOCK_RECURRENCE_LIMIT = 2` (relu le 19/11 par sed), le
même fichier que `KANBAN_ATTACHMENT_MAX_BYTES` (ligne 135), déjà comparé ; `_route_block`
(kanban_db.py:3241-3243) rend `block_loop_detected` à cette limite. La relève la compare donc
comme les autres constats (`releve/cles_hermes.py`, `LIEUX_CONSTATS`), et l'exemple garde la clé :
`routines/arrets.py` la lit comme seuil de Hermes (`routines/cles.py:21`, `:48`).

Le code de Hermes est factice ici : un dossier `hermes_cli/` aux constantes de la v0.22.5 relevées.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.releve import cles_hermes
from empire_harnais.releve.reglages import construire

HARNAIS = Path(__file__).resolve().parents[2]
EXEMPLE = HARNAIS / "empire.yaml"
CLE = "hermes.constats.boucle_blocage"


def _code_hermes(tmp: Path, limite: int) -> Path:
    code = tmp / "hermes-agent"
    (code / "hermes_cli").mkdir(parents=True)
    (code / "hermes_cli" / "goals.py").write_text(
        "_JUDGE_RESPONSE_SNIPPET_CHARS = 4000\n"
        "DEFAULT_GATE_TIMEOUT_SECONDS = 300\n"
        "DEFAULT_GATE_MAX_RETRIES = 3\n",
        encoding="utf-8",
    )
    (code / "hermes_cli" / "kanban_db.py").write_text(
        "# Counts unblock recurrences, NOT dispatcher failures.\n"
        f"BLOCK_RECURRENCE_LIMIT = {limite}\n"
        "KANBAN_ATTACHMENT_MAX_BYTES = 25 * 1024 * 1024  # one cap\n",
        encoding="utf-8",
    )
    return code


def _reglages() -> dict:
    """L'exemple du harnais, chargé ; la version vérifiée retirée (elle lancerait hermes)."""
    reglages = copy.deepcopy(config.charger(EXEMPLE))
    reglages["hermes"]["version_verifiee"] = None
    return reglages


def _constats(reglages: dict, code: Path) -> list[str]:
    manques, _ = cles_hermes.controler(
        reglages,
        "default",
        code,
        lambda: pytest.fail("hermes --version ne doit pas être lancé"),
        construire(reglages).regles_secrets,
    )
    return [m for m in manques if m.startswith("hermes.constats")]


def test_h4_9_l_exemple_garde_le_constat_de_boucle():
    """H4-9 : la clé reste dans l'exemple, à 2. Vert au 19/11 (dit tel)."""
    brut = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    assert brut["hermes"]["constats"]["boucle_blocage"] == 2


def test_h4_9_l_exemple_passe_la_relevee_des_constats(tmp_path):
    """H4-9 : sur un code de Hermes aux valeurs relevées, l'exemple ne rend aucun manque de
    constat. Rouge au 19/11 : « aucun lieu connu dans le code de Hermes v0.22.5 »."""
    assert _constats(_reglages(), _code_hermes(tmp_path, 2)) == []


def test_h4_9_deux_limites_deux_sorties(tmp_path):
    """H4-9 (R39, deux valeurs du même cas) : la limite du code à 2 passe ; à 3, un seul manque,
    qui nomme la clé, les deux valeurs et le lieu `hermes_cli/kanban_db.py:<ligne>`. Rouge au
    19/11."""
    reglages = _reglages()
    assert _constats(reglages, _code_hermes(tmp_path / "deux", 2)) == []
    (manque,) = _constats(reglages, _code_hermes(tmp_path / "trois", 3))
    assert manque.startswith(CLE), manque
    assert "2" in manque and "3" in manque, manque
    assert "hermes_cli/kanban_db.py:2" in manque, manque

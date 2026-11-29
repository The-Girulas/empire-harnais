"""Le manque sur le modèle, les tokens et le coût : écrit dans sessions.py, et vrai dans Hermes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from empire_harnais.flux import sessions

RACINE_HERMES = Path.home() / ".hermes" / "hermes-agent"
COSTTRACK = (
    Path.home() / ".hermes" / "plugins" / "costtrack" / "dashboard" / "plugin_api.py"
)


def test_le_manque_du_cout_est_ecrit_avec_ses_citations():
    doc = sessions.__doc__ or ""
    for citation in (
        "cron/",
        "finalize_session",
        "post_api_request",
        "agent/turn_response_intake.py:67-97",
        "costtrack",
        "cost-log.jsonl",
        "vague 2",
    ):
        assert citation in doc, f"le manque ne cite pas {citation!r}"


def _lignes(chemin: Path, debut: int, fin: int) -> str:
    return "\n".join(chemin.read_text(encoding="utf-8").splitlines()[debut - 1 : fin])


@pytest.mark.skipif(
    not (RACINE_HERMES / "cron").is_dir(),
    reason="Hermes installé absent sur cette machine",
)
def test_aucune_session_de_cron_n_est_finalisee():
    """Aucun fichier de cron/ n'appelle finalize_session ni n'émet on_session_finalize."""
    for fichier in (RACINE_HERMES / "cron").rglob("*.py"):
        texte = fichier.read_text(encoding="utf-8")
        assert not re.search(r"finalize_session|on_session_finalize", texte), fichier


@pytest.mark.skipif(
    not (RACINE_HERMES / "agent" / "turn_response_intake.py").is_file(),
    reason="Hermes installé absent sur cette machine",
)
def test_post_api_request_porte_modele_et_usage_mais_aussi_du_contenu():
    bloc = _lignes(RACINE_HERMES / "agent" / "turn_response_intake.py", 67, 97)
    assert '"post_api_request"' in bloc
    assert "model=agent.model" in bloc and "usage=" in bloc
    assert "assistant_message=assistant_message" in bloc and "response=" in bloc


@pytest.mark.skipif(
    not COSTTRACK.is_file(), reason="plugin costtrack absent sur cette machine"
)
def test_costtrack_n_est_qu_un_onglet_qui_lit_un_journal_agrege():
    texte = COSTTRACK.read_text(encoding="utf-8")
    assert "cost-log.jsonl" in texte and "def handle(request)" in texte
    assert "register_hook" not in texte and "session_id" not in texte

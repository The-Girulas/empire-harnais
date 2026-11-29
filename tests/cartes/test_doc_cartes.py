"""M3-7 · La doc : `docs/cartes.md`.

Elle dit les cinq actions et la sixième d'AB4, leurs entrées et leurs sorties, l'ordre de
recherche d'un verdict et sa raison, la forme de la signature, la règle de la copie, et deux
limites. La preuve attendue : le titre, les actions, et les mots `metadata`, `task_comments`,
`created_at`, `chemins.hermes`.
Source : `[source privée]`, M3-7 ; `arbitrages.md`, AB4 (« `docs/cartes.md`
la dit »).
"""

from __future__ import annotations

from .aides import ACTIONS, DOC

MOTS = ("metadata", "task_comments", "created_at", "chemins.hermes")


def test_doc_cartes():
    """M3-7 et AB4 : le titre (une première ligne de niveau 1 qui nomme les cartes), les six
    actions, et les quatre mots de la preuve."""
    assert DOC.is_file(), f"{DOC} absent"
    texte = DOC.read_text(encoding="utf-8")
    premiere = texte.splitlines()[0] if texte else ""
    assert premiere.startswith("# ") and "cartes" in premiere, premiere
    manquants = [a for a in ACTIONS if a not in texte] + [
        m for m in MOTS if m not in texte
    ]
    assert manquants == []

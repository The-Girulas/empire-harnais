"""Les gabarits des documents de crise (K-10) : des fichiers Markdown du dossier `gabarits/`."""

from __future__ import annotations

from pathlib import Path

NOMS: tuple[str, ...] = (
    "tableau_situation",
    "journal_decisions",
    "suivi_actions",
    "note_reflexion",
    "retex",
    "liste_urgence",
    "marche_manuelle",
    "scenario_exercice",
)

# V2-5 : le premier compte rendu (M/ETHANE) et le point de situation (JESIP).
NOMS_K2: tuple[str, ...] = ("premier_compte_rendu", "point_situation")

DOSSIER = Path(__file__).resolve().parent / "gabarits"


def gabarit(nom: str) -> str:
    """Le texte de `gabarits/<nom>.md` ; un nom inconnu lève KeyError."""
    if nom not in NOMS and nom not in NOMS_K2:
        raise KeyError(nom)
    return (DOSSIER / f"{nom}.md").read_text(encoding="utf-8")

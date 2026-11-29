"""controle-etape : les deux refus de la carte du brouillard restés sans test (R59, Q2 de J1).

La carte des refus de la recette nommait deux messages de `patron/controle_etape.py` qu'aucun
essai ne provoquait : le chemin introuvable à une porte réglée pour controle-carte, et la carte
qui ne se lit pas. Chaque essai part d'une sortie valide, en fausse un seul élément et passe
par `verifier_sortie`, la voie publique du contrôle (docs/INTERFACES.md, § 7).
"""

from __future__ import annotations

from pathlib import Path

from empire_harnais.patron import verifier_sortie

from .exemples import copie


def test_refus_carte_du_brouillard_introuvable_a_la_porte(sorties, dossier: Path):
    """Étape 5, porte P2 : son contrat ne type pas le champ, controle-carte seul le juge
    (`patron.controle_carte_portes`). À l'étape 4, le même texte vient du type du champ."""
    sortie = copie(sorties[5])
    sortie["carte_brouillard"] = "absente.md"
    assert verifier_sortie(5, sortie, reglages={}, base=dossier) == [
        f"chemin introuvable : carte_brouillard = {dossier / 'absente.md'}"
    ]


def test_refus_carte_du_brouillard_illisible(sorties, dossier: Path):
    """Un fichier présent, sans frontmatter : l'erreur de lecture devient un manque nommé."""
    (dossier / "map-illisible.md").write_text("# une carte\n", encoding="utf-8")
    sortie = copie(sorties[4])
    sortie["carte_brouillard"] = "map-illisible.md"
    assert verifier_sortie(4, sortie, reglages={}, base=dossier) == [
        "carte du brouillard : aucun frontmatter YAML en tête de map-illisible.md"
    ]

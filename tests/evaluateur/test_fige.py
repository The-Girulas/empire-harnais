"""J2, A4-12 : ce qui ne bouge pas, et la doc.

Critères : `[source privée]` du dépôt de la campagne, A4-12. `ecrire.CHAMPS` ne
change pas : aucun champ neuf au flux. `docs/banc.md` dit les commandes d'A4-1 à A4-6 ;
`docs/evaluateur.md` dit la commande des sessions de cron et la table des prix, que remplace
`--prix` (arbitrage A4). Chaque commande nommée existe sous `empire`.

Les noms des commandes sont l'interface choisie par l'auteur des tests (rapport
`auteurs/A4-tests.json`, clé `interface`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.cli import main
from empire_harnais.flux.ecrire import CHAMPS

RACINE = Path(__file__).resolve().parents[2]
COMMANDES = {
    "docs/banc.md": (
        ("banc", "forme"),
        ("banc", "fuites"),
        ("banc", "plan"),
        ("banc", "rejouer"),
    ),
    "docs/evaluateur.md": (("flux", "couts-cron"),),
}


def test_a4_12_ecrire_champs_ne_change_pas():
    """A4-12 : `ecrire.CHAMPS` ne change pas (flux/ecrire.py:25-42)."""
    assert CHAMPS == (
        "ts", "profil", "board", "carte", "etape", "porte", "type", "statut", "duree_ms",
        "outil", "modele", "fournisseur", "tokens_entree", "tokens_sortie", "cout_usd", "source",
    )  # fmt: skip


@pytest.mark.parametrize(
    "doc, commande",
    [(doc, commande) for doc, commandes in COMMANDES.items() for commande in commandes],
    ids=lambda x: x if isinstance(x, str) else " ".join(x),
)
def test_a4_12_chaque_commande_d_a4_est_nommee_dans_sa_doc_et_existe(doc, commande):
    """A4-12 : un test qui trouve chaque commande d'A4 nommée dans sa doc ; la commande existe."""
    texte = (RACINE / doc).read_text(encoding="utf-8")
    assert "empire " + " ".join(commande) in texte
    with pytest.raises(SystemExit) as sortie:
        main([*commande, "--help"])
    assert sortie.value.code == 0


def test_a4_12_la_doc_de_l_evaluateur_dit_la_table_et_son_option():
    """A4-12, lu avec l'arbitrage A4 : la table des prix ne passe par aucune clé ; la doc dit
    l'option `--prix` qui la remplace."""
    texte = (RACINE / "docs" / "evaluateur.md").read_text(encoding="utf-8")
    assert "--prix" in texte

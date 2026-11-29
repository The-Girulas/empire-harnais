"""L1 de la dette (A1) : le commentaire du plafond des courriels dit ce que le code compte.

Point : `[source privée]`. À H, la clé
`generaux.chasseur.plafonds_jour.courriels` porte le commentaire « un envoi par candidature »,
dans l'exemple `empire.yaml` et dans sa copie de test
`tests/irreversible/donnees/empire_irreversible.yaml`. Il lie deux plafonds sans dire ce que le
code compte : `Table.plafonds` (`src/empire_harnais/irreversible/table.py`) ne compte
`courriels` que pour les classes dont la liste `plafonds` le nomme (`envoi_courriel`) ; les
dépôts ne comptent que pour `candidatures`. Attendu, dans les deux fichiers : le lien
« un envoi par candidature » retiré du commentaire de la clé ; ce commentaire nomme chaque
classe de `irreversible.classes_instance` du même fichier qui compte ce plafond, et nomme
`candidatures` ; la copie porte le même commentaire que l'exemple. Le commentaire de la clé :
le texte après `#` sur sa ligne, précédé des lignes de commentaire seules juste au-dessus.
Tests d'acceptation écrits avant la correction : le soldat ne les récrit pas (spécification :
`[source privée]` du dépôt de la campagne).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from .conftest import RACINE

FICHIERS = {
    "exemple": RACINE / "empire.yaml",
    "copie": RACINE / "tests" / "irreversible" / "donnees" / "empire_irreversible.yaml",
}
LIEN = "un envoi par candidature"


def _commentaire_de_la_cle(fichier: Path) -> str:
    """Le commentaire de la seule ligne `courriels:` du fichier, en un texte."""
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    indices = [i for i, x in enumerate(lignes) if re.match(r"^\s+courriels\s*:", x)]
    assert len(indices) == 1, (str(fichier), indices)
    i = indices[0]
    morceaux = [lignes[i].split("#", 1)[1].strip()] if "#" in lignes[i] else []
    j = i - 1
    while j >= 0 and lignes[j].lstrip().startswith("#"):
        morceaux.insert(0, lignes[j].lstrip()[1:].strip())
        j -= 1
    return " ".join(m for m in morceaux if m)


def _classes_qui_comptent(fichier: Path, plafond: str) -> list[str]:
    donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    classes = donnees["irreversible"]["classes_instance"]
    return [c["nom"] for c in classes if plafond in (c.get("plafonds") or [])]


@pytest.mark.parametrize("nom", list(FICHIERS))
def test_le_commentaire_ne_lie_plus_les_deux_plafonds(nom):
    assert LIEN not in _commentaire_de_la_cle(FICHIERS[nom]).lower()


@pytest.mark.parametrize("nom", list(FICHIERS))
def test_le_commentaire_nomme_chaque_classe_qui_compte_les_courriels(nom):
    fichier = FICHIERS[nom]
    classes = _classes_qui_comptent(fichier, "courriels")
    assert classes, "aucune classe ne compte le plafond courriels"
    commentaire = _commentaire_de_la_cle(fichier)
    assert [c for c in classes if c not in commentaire] == []


@pytest.mark.parametrize("nom", list(FICHIERS))
def test_le_commentaire_nomme_le_plafond_des_candidatures(nom):
    assert "candidatures" in _commentaire_de_la_cle(FICHIERS[nom])


def test_la_copie_de_test_porte_le_commentaire_de_l_exemple():
    assert _commentaire_de_la_cle(FICHIERS["copie"]) == _commentaire_de_la_cle(
        FICHIERS["exemple"]
    )

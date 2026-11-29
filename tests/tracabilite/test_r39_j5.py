"""R39, part de J5 · l'essai à deux valeurs de la clé `tracabilite.explications` (lot L2)."""

from __future__ import annotations

import yaml

from .conftest import REGISTRE, Instance, module


def test_r39_tracabilite__explications(instance: Instance) -> None:
    # reglages.py:22 : le fichier des explications d'écart, lu par module().ecarts.
    instance.ecrire("recette/registre.md", REGISTRE)
    instance.regler("tracabilite.recette", "recette/registre.md")
    instance.board("campagne").carte("c1", "Le Tableau, pour R01")
    instance.regler("tracabilite.tests", ["tests/**/*.py"])
    instance.ecrire("tests/test_a.py", "# couvre R01\n")
    un = instance.ecrire(
        "recette/un.yaml", yaml.safe_dump({"exigences": {"R90": "première raison"}})
    )
    deux = instance.ecrire(
        "recette/deux.yaml", yaml.safe_dump({"exigences": {"R90": "seconde raison"}})
    )
    instance.regler("tracabilite.explications", str(un))
    premier = module().ecarts(instance.reglages)
    instance.regler("tracabilite.explications", str(deux))
    second = module().ecarts(instance.reglages)
    raisons = [
        e["raison"]
        for rapport in (premier, second)
        for e in rapport["expliques"]
        if e["cle"] == "R90"
    ]
    assert raisons == ["première raison", "seconde raison"]

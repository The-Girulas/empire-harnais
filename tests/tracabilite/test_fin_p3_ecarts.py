"""P3-1 à P3-6 · Les cartes sans exigence et les exigences sans test (R85, EX-247).

Critères : [source privée].
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from .conftest import IDS_REGISTRE, REGISTRE, Instance, module

MARQUE = "MARQUE-PRIVEE-7Q2"


def monter(instance: Instance) -> None:
    """Le registre, deux boards, quatre fichiers de test dont un sous le dossier personnel."""
    instance.ecrire("recette/registre.md", REGISTRE)
    instance.regler("tracabilite.recette", "recette/registre.md")
    b = instance.board("campagne")
    b.carte("c1", "Le Tableau, pour R01")
    b.carte("c2", "Sans titre utile", corps="Voir r02.")
    b.carte("c3", f"Rien de cité {MARQUE}", corps=f"corps {MARQUE}")
    b.carte("c4", "Archivée, rien de cité", statut="archived")
    b.carte("c5", "R850 et XR85 et R85b ne citent rien")
    autre = instance.board("autre")
    autre.carte("a1", "Hors campagne, rien de cité")
    instance.ecrire("tests/test_a.py", "def test_fin_p3_r85_x():\n    pass\n")
    instance.ecrire("tests/sous/test_b.py", "# couvre R01 et r03\n")
    instance.ecrire("tests/sous/lisezmoi.txt", "R90 hors des globs\n")
    (instance.personnel / "test_c.py").write_text("# R02\n", encoding="utf-8")
    instance.regler(
        "tracabilite.tests",
        ["tests/**/*.py", str(instance.personnel / "*.py")],
    )


# ---------------------------------------------------------------- P3-1, le registre


def test_fin_p3_1_registre_deux_formes_doublon_et_tableaux_etrangers(
    instance: Instance,
) -> None:
    chemin = instance.ecrire("recette/registre.md", REGISTRE)
    assert module().lire_registre(chemin) == IDS_REGISTRE


def test_fin_p3_1_registre_absent(instance: Instance) -> None:
    with pytest.raises(FileNotFoundError):
        module().lire_registre(instance.empire / "absent.md")


# ---------------------------------------------------------------- P3-2, la citation


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ("test_fin_p3_r85_x", True),
        ("voir R85.", True),
        ("R85", True),
        ("(r85)", True),
        ("p3-R85-b", True),
        ("R850", False),
        ("XR85", False),
        ("R85b", False),
        ("éR85", False),
        ("R8", False),
        ("", False),
    ],
)
def test_fin_p3_2_citation(texte: str, attendu: bool) -> None:
    assert module().cite(texte, "R85") is attendu


# ---------------------------------------------------------------- P3-3 et P3-4


def test_fin_p3_3_cartes_sans_exigence(instance: Instance) -> None:
    monter(instance)
    rapport = module().ecarts(instance.reglages)
    assert rapport["cartes_sans_exigence"] == [
        {"board": "campagne", "carte": "c3"},
        {"board": "campagne", "carte": "c5"},
    ]
    assert rapport["comptes"]["cartes"] == 4


def test_fin_p3_3_aucun_texte_de_carte_dans_le_rapport(instance: Instance) -> None:
    monter(instance)
    rapport = module().ecarts(instance.reglages)
    assert MARQUE not in json.dumps(rapport, ensure_ascii=False)


def test_fin_p3_3_board_dont_la_base_manque(instance: Instance) -> None:
    monter(instance)
    instance.regler("tracabilite.boards", ["campagne", "fantome"])
    with pytest.raises(ValueError, match="fantome"):
        module().ecarts(instance.reglages)


def test_fin_p3_3_sans_board_reglé(instance: Instance) -> None:
    monter(instance)
    instance.regler("boards.campagne", None)
    instance.regler("tracabilite.boards", None)
    with pytest.raises(ValueError, match=r"tracabilite\.boards"):
        module().ecarts(instance.reglages)


def test_fin_p3_4_exigences_sans_test(instance: Instance) -> None:
    monter(instance)
    rapport = module().ecarts(instance.reglages)
    # R02 n'est cité que sous le dossier personnel, jamais ouvert ; R90 hors des globs.
    assert rapport["exigences_sans_test"] == ["R02", "R90"]
    assert rapport["comptes"]["exigences"] == len(IDS_REGISTRE)
    assert rapport["comptes"]["tests"] == 2


def test_fin_p3_4_fichier_sous_hermes_jamais_lu(instance: Instance) -> None:
    monter(instance)
    (instance.hermes / "test_h.py").write_text("# R90\n", encoding="utf-8")
    instance.regler(
        "tracabilite.tests", ["tests/**/*.py", str(instance.hermes / "*.py")]
    )
    rapport = module().ecarts(instance.reglages)
    assert "R90" in rapport["exigences_sans_test"]
    assert rapport["comptes"]["tests"] == 2


def test_fin_p3_4_registre_non_regle_ou_absent(instance: Instance) -> None:
    monter(instance)
    instance.regler("tracabilite.recette", "recette/absent.md")
    with pytest.raises(ValueError, match=r"tracabilite\.recette"):
        module().ecarts(instance.reglages)


# ---------------------------------------------------------------- P3-5, les explications


def explications(instance: Instance, donnees: dict) -> Path:
    chemin = instance.ecrire(
        "recette/explications.yaml", yaml.safe_dump(donnees, allow_unicode=True)
    )
    instance.regler("tracabilite.explications", str(chemin))
    return chemin


def test_fin_p3_5_ecarts_expliques_et_explications_sans_objet(
    instance: Instance,
) -> None:
    monter(instance)
    explications(
        instance,
        {
            "cartes": {"campagne/c3": "carte de service"},
            "exigences": {"R90": "prouvée à l'observation", "R01": "déjà testée"},
        },
    )
    rapport = module().ecarts(instance.reglages)
    assert rapport["cartes_sans_exigence"] == [{"board": "campagne", "carte": "c5"}]
    assert rapport["exigences_sans_test"] == ["R02"]
    expliques = sorted(rapport["expliques"], key=lambda e: (e["sorte"], e["cle"]))
    assert expliques == [
        {"sorte": "carte", "cle": "campagne/c3", "raison": "carte de service"},
        {"sorte": "exigence", "cle": "R90", "raison": "prouvée à l'observation"},
    ]
    assert rapport["explications_sans_objet"] == [{"sorte": "exigence", "cle": "R01"}]


@pytest.mark.parametrize("raison", ["", "   ", 3, None])
def test_fin_p3_5_raison_vide_refusee(instance: Instance, raison: object) -> None:
    monter(instance)
    explications(instance, {"exigences": {"R90": raison}})
    with pytest.raises(ValueError, match="R90"):
        module().ecarts(instance.reglages)


def test_fin_p3_5_sans_explications_les_listes_existent(instance: Instance) -> None:
    monter(instance)
    rapport = module().ecarts(instance.reglages)
    assert rapport["expliques"] == []
    assert rapport["explications_sans_objet"] == []


# ---------------------------------------------------------------- P3-6, le script


def test_fin_p3_6_script_json_et_code_1(instance: Instance, lancer) -> None:
    monter(instance)
    code, sortie, _ = lancer("ecarts", "--json")
    assert code == 1
    assert json.loads(sortie) == module().ecarts(instance.reglages)


def test_fin_p3_6_script_texte(instance: Instance, lancer) -> None:
    monter(instance)
    explications(instance, {"cartes": {"campagne/c3": "carte de service"}})
    code, sortie, _ = lancer("ecarts")
    lignes = sortie.strip().splitlines()
    assert code == 1
    assert "carte sans exigence : campagne/c5" in lignes
    assert "exigence sans test : R02" in lignes
    assert "exigence sans test : R90" in lignes
    assert "expliqué : campagne/c3 (carte de service)" in lignes
    assert lignes[-1].startswith("cartes sans exigence : 1 ; exigences sans test : 2")
    assert MARQUE not in sortie


def test_fin_p3_6_script_code_0_tout_explique(instance: Instance, lancer) -> None:
    monter(instance)
    explications(
        instance,
        {
            "cartes": {"campagne/c3": "service", "campagne/c5": "service"},
            "exigences": {"R02": "observation", "R90": "observation"},
        },
    )
    code, sortie, _ = lancer("ecarts", "--json")
    assert code == 0
    assert json.loads(sortie)["cartes_sans_exigence"] == []


def test_fin_p3_6_script_code_2_erreur_nommee(instance: Instance, lancer) -> None:
    monter(instance)
    instance.regler("tracabilite.recette", None)
    code, _, erreur = lancer("ecarts")
    assert code == 2
    assert "tracabilite.recette" in erreur

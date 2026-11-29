"""P3-16 à P3-18 · Les réglages, la sûreté, l'agnostique (R39 pour les clés du paquet).

Critères : [source privée].
"""

from __future__ import annotations

import ast
import datetime as dt
import json
import os
import socket
import subprocess
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from .conftest import IDS_REGISTRE, QUESTIONS_DEFAUT, Instance, module, releve
from .test_fin_p3_ecarts import monter as monter_ecarts
from .test_fin_p3_rejeu import monter as monter_rejeu
from .test_fin_p3_revue import monter as monter_revue

MAINTENANT = dt.datetime(2026, 11, 18, 15, 4, 5, tzinfo=dt.timezone.utc)

CLES = (
    "tracabilite.recette",
    "tracabilite.boards",
    "tracabilite.statuts_ignores",
    "tracabilite.tests",
    "tracabilite.explications",
    "tracabilite.rejeu.tenu",
    "tracabilite.revue.archive",
    "tracabilite.revue.taille_max",
    "tracabilite.revue.questions",
)


def sources_du_paquet() -> dict[Path, str]:
    dossier = Path(module().__file__).resolve().parent
    return {p: p.read_text(encoding="utf-8") for p in sorted(dossier.rglob("*.py"))}


def assembler(instance: Instance, pieces: dict) -> Path:
    return Path(
        module().assembler_revue(instance.reglages, pieces, "J4", maintenant=MAINTENANT)
    )


# ---------------------------------------------------------------- P3-16, deux valeurs par clé


def test_fin_p3_r39_tracabilite_recette(instance: Instance) -> None:
    monter_ecarts(instance)
    assert module().ecarts(instance.reglages)["comptes"]["exigences"] == len(
        IDS_REGISTRE
    )
    instance.regler("tracabilite.recette", None)
    with pytest.raises(ValueError, match=r"tracabilite\.recette"):
        module().ecarts(instance.reglages)


def test_fin_p3_r39_tracabilite_boards(instance: Instance) -> None:
    monter_ecarts(instance)
    instance.regler("tracabilite.boards", None)
    rapport = module().ecarts(instance.reglages)
    assert {c["board"] for c in rapport["cartes_sans_exigence"]} == {"campagne"}
    instance.regler("tracabilite.boards", ["autre"])
    rapport = module().ecarts(instance.reglages)
    assert rapport["cartes_sans_exigence"] == [{"board": "autre", "carte": "a1"}]
    assert rapport["comptes"]["cartes"] == 1


def test_fin_p3_r39_tracabilite_statuts_ignores(instance: Instance) -> None:
    monter_ecarts(instance)
    rapport = module().ecarts(instance.reglages)
    assert {"board": "campagne", "carte": "c4"} not in rapport["cartes_sans_exigence"]
    instance.regler("tracabilite.statuts_ignores", [])
    rapport = module().ecarts(instance.reglages)
    assert {"board": "campagne", "carte": "c4"} in rapport["cartes_sans_exigence"]
    assert rapport["comptes"]["cartes"] == 5


def test_fin_p3_r39_tracabilite_tests(instance: Instance) -> None:
    monter_ecarts(instance)
    instance.regler("tracabilite.tests", [])
    rapport = module().ecarts(instance.reglages)
    assert rapport["exigences_sans_test"] == IDS_REGISTRE
    assert rapport["comptes"]["tests"] == 0
    instance.regler("tracabilite.tests", ["tests/sous/*.py"])
    rapport = module().ecarts(instance.reglages)
    assert rapport["exigences_sans_test"] == ["R02", "R85", "R90"]


def test_fin_p3_r39_tracabilite_explications(instance: Instance) -> None:
    monter_ecarts(instance)
    instance.regler("tracabilite.explications", None)
    assert module().ecarts(instance.reglages)["expliques"] == []
    chemin = instance.ecrire(
        "recette/explications.yaml",
        yaml.safe_dump({"exigences": {"R02": "observation"}}, allow_unicode=True),
    )
    instance.regler("tracabilite.explications", "recette/explications.yaml")
    assert chemin.is_file()
    rapport = module().ecarts(instance.reglages)
    assert rapport["exigences_sans_test"] == ["R90"]
    assert rapport["expliques"] == [
        {"sorte": "exigence", "cle": "R02", "raison": "observation"}
    ]


def test_fin_p3_r39_tracabilite_rejeu_tenu(instance: Instance) -> None:
    monter_rejeu(instance)
    instance.regler("tracabilite.rejeu.tenu", None)
    with pytest.raises(ValueError, match=r"tracabilite\.rejeu\.tenu"):
        module().rejouer(instance.reglages)
    instance.regler("tracabilite.rejeu.tenu", "etat/campagne.json")
    chemin = Path(module().tenir(instance.reglages))
    assert chemin == instance.empire / "etat" / "campagne.json"
    assert module().rejouer(instance.reglages)["ecarts"] == []


def test_fin_p3_r39_tracabilite_revue_archive(instance: Instance) -> None:
    pieces = monter_revue(instance)
    instance.regler("tracabilite.revue.archive", None)
    assert assembler(instance, pieces).parent == instance.empire / "revues-intention"
    ailleurs = instance.racine / "archives"
    instance.regler("tracabilite.revue.archive", str(ailleurs))
    assert assembler(instance, pieces).parent == ailleurs


def test_fin_p3_r39_tracabilite_revue_taille_max(instance: Instance) -> None:
    pieces = monter_revue(instance)
    instance.regler("tracabilite.revue.taille_max", 200000)
    assert (assembler(instance, pieces) / "paquet.md").is_file()
    instance.regler("tracabilite.revue.archive", str(instance.racine / "petite"))
    instance.regler("tracabilite.revue.taille_max", 10)
    with pytest.raises(ValueError, match=r"tracabilite\.revue\.taille_max"):
        assembler(instance, pieces)
    assert not (instance.racine / "petite").exists()


def test_fin_p3_r39_tracabilite_revue_questions(instance: Instance) -> None:
    pieces = monter_revue(instance)
    dossier = assembler(instance, pieces)
    assert (
        json.loads((dossier / "liste.json").read_text())["questions"]
        == QUESTIONS_DEFAUT
    )
    instance.regler("tracabilite.revue.archive", str(instance.racine / "une"))
    instance.regler("tracabilite.revue.questions", ["Une seule question ?"])
    dossier = assembler(instance, pieces)
    liste = json.loads((dossier / "liste.json").read_text(encoding="utf-8"))
    assert liste["questions"] == ["Une seule question ?"]
    texte = (dossier / "paquet.md").read_text(encoding="utf-8")
    assert "- Une seule question ?" in texte[:4000].splitlines()
    assert "Que manque-t-il ?" not in texte


@pytest.mark.parametrize(
    "cle, valeur, appel",
    [
        ("tracabilite.recette", 5, "ecarts"),
        ("tracabilite.boards", "campagne", "ecarts"),
        ("tracabilite.boards", [], "ecarts"),
        ("tracabilite.statuts_ignores", "archived", "ecarts"),
        ("tracabilite.tests", 3, "ecarts"),
        ("tracabilite.explications", 5, "ecarts"),
        ("tracabilite.rejeu.tenu", 5, "rejouer"),
        ("tracabilite.revue.archive", 5, "revue"),
        ("tracabilite.revue.taille_max", 0, "revue"),
        ("tracabilite.revue.taille_max", "grand", "revue"),
        ("tracabilite.revue.questions", [], "revue"),
        ("tracabilite.revue.questions", ["", "Que manque-t-il ?"], "revue"),
    ],
)
def test_fin_p3_16_valeur_hors_forme(
    instance: Instance, cle: str, valeur: object, appel: str
) -> None:
    pieces = monter_revue(instance)
    monter_ecarts(instance)
    instance.regler("tracabilite.rejeu.tenu", "etat/campagne.json")
    instance.regler(cle, valeur)
    with pytest.raises(config.ReglagesInvalides, match=cle.replace(".", r"\.")):
        if appel == "ecarts":
            module().ecarts(instance.reglages)
        elif appel == "rejouer":
            module().rejouer(instance.reglages)
        else:
            assembler(instance, pieces)


def test_fin_p3_16_chaque_cle_lue_en_litteral() -> None:
    texte = "\n".join(sources_du_paquet().values())
    for cle in CLES:
        assert f'"{cle}"' in texte or f"'{cle}'" in texte, cle


# ---------------------------------------------------------------- P3-17, la sûreté


def test_fin_p3_17_ni_processus_ni_reseau_ni_ecriture_sous_hermes(
    instance: Instance, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monter_ecarts(instance)
    instance.ligne("2026-11-10", ts="2026-11-10T10:00:00+01:00", type="carte",
                   source="task_events", board="campagne", carte="c1",
                   statut="prise")  # fmt: skip
    pieces = monter_revue(instance)
    instance.regler("tracabilite.rejeu.tenu", "etat/campagne.json")
    reponse = tmp_path / "reponse.md"
    reponse.write_text("oui\n", encoding="utf-8")
    avant = releve(instance.hermes)

    def interdit(*args: object, **kwargs: object) -> None:
        raise AssertionError("appel interdit au paquet P3")

    for cible, nom in (
        (subprocess, "Popen"),
        (subprocess, "run"),
        (os, "system"),
        (os, "posix_spawn"),
        (os, "fork"),
        (socket, "socket"),
        (socket, "create_connection"),
    ):
        monkeypatch.setattr(cible, nom, interdit)
    t = module()
    t.ecarts(instance.reglages)
    t.calculer_etat(instance.reglages)
    t.tenir(instance.reglages)
    t.rejouer(instance.reglages)
    dossier = t.assembler_revue(instance.reglages, pieces, "J4", maintenant=MAINTENANT)
    t.verifier_revue(dossier)
    t.joindre_reponse(dossier, reponse)
    assert releve(instance.hermes) == avant


def test_fin_p3_17_aucun_import_de_processus_ni_de_reseau() -> None:
    interdits = {"subprocess", "socket", "urllib", "http", "requests", "httpx"}
    for chemin, texte in sources_du_paquet().items():
        for noeud in ast.walk(ast.parse(texte)):
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif isinstance(noeud, ast.ImportFrom):
                noms = [noeud.module or ""]
            else:
                continue
            for nom in noms:
                assert nom.split(".")[0] not in interdits, (chemin.name, nom)


# ---------------------------------------------------------------- P3-18, l'agnostique


def test_fin_p3_18_agnostique_et_propre() -> None:
    sources = sources_du_paquet()
    assert sources, "le paquet n'a aucun fichier .py"
    interdits = ("Le Monarque", "[source privée]", "[source privée]", "/Users/", "chantier",
                 chr(0x2014), chr(0x2013))  # fmt: skip
    for chemin, texte in sources.items():
        for mot in interdits:
            assert mot not in texte, (chemin.name, repr(mot))


def test_fin_p3_18_pas_de_defauts_yaml() -> None:
    dossier = Path(module().__file__).resolve().parent
    assert not (dossier / "defauts.yaml").exists()

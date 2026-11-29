"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par `dependances`.

Les réglages passent par le vrai chargeur (`empire.yaml` sous `tmp_path`, défauts du module) ;
seule la valeur de la clé change entre deux passages de la commande.
"""

from __future__ import annotations

import json

from .conftest import charger_reglages, ecrire, lancer_cli


def _verifier(foyer, tmp_path, capsys, texte: str, nom: str, *options: str):
    reglages = charger_reglages(tmp_path / nom, texte)
    capsys.readouterr()
    code = lancer_cli(
        reglages, "verifier", "--hermes", str(foyer.racine), "--json", *options
    )
    return code, json.loads(capsys.readouterr().out)


def _scene_veille(foyer):
    """Un plugin `veille` retenu et déclaré, un plugin `autre` qui importe un module absent."""
    foyer.installer("playwright")
    foyer.verrouiller(["playwright"])
    foyer.configurer(foyer.racine, actives=["veille", "autre"])
    foyer.plugin(
        foyer.racine, "veille", {"plugin.yaml": "python_dependencies: ['playwright']\n"}
    )
    foyer.plugin(foyer.racine, "autre", {"__init__.py": "import absent\n"})


def test_r39_dependances__strict(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:111 (`dependances.strict`).
    _scene_veille(foyer)
    laxiste = _verifier(
        foyer,
        tmp_path,
        capsys,
        "dependances:\n  strict: false\n  plugins: [veille]\n",
        "a",
    )
    strict = _verifier(
        foyer,
        tmp_path,
        capsys,
        "dependances:\n  strict: true\n  plugins: [veille]\n",
        "b",
    )
    assert laxiste[0] == 0
    assert strict[0] == 1
    assert (
        [m["sujet"] for m in laxiste[1]]
        == [m["sujet"] for m in strict[1]]
        == ["racine:veille"]
    )


def test_r39_dependances__plugins(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:87 (`dependances.plugins`).
    _scene_veille(foyer)
    veille = _verifier(
        foyer, tmp_path, capsys, "dependances:\n  plugins: [veille]\n", "a"
    )
    autre = _verifier(
        foyer, tmp_path, capsys, "dependances:\n  plugins: [autre]\n", "b"
    )
    assert (veille[0], [m["sujet"] for m in veille[1]]) == (0, ["racine:veille"])
    assert autre[0] == 1
    assert [m["sujet"] for m in autre[1]] == ["racine:autre"]
    assert "importe absent (au chargement)" in autre[1][0]["texte"]


def test_r39_dependances__sources(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:82 (`dependances.sources`).
    depot = tmp_path / "depot"
    ecrire(depot / "veille" / "__init__.py", "import selectolax\n")
    foyer.configurer(foyer.racine, actives=["veille"])
    foyer.plugin(foyer.racine, "veille", {"__init__.py": "import veille\n"})
    ailleurs = _verifier(
        foyer, tmp_path, capsys,
        f"dependances:\n  sources: {{veille: {tmp_path / 'ailleurs'}}}\n", "a",
    )  # fmt: skip
    juste = _verifier(
        foyer, tmp_path, capsys, f"dependances:\n  sources: {{veille: {depot}}}\n", "b"
    )
    assert [m["texte"] for m in ailleurs[1]] == [
        "importe veille (au chargement) : introuvable dans l'environnement"
    ]
    assert [m["texte"] for m in juste[1]] == [
        "importe selectolax (au chargement) : introuvable dans l'environnement"
    ]


def test_r39_dependances__fournisseurs(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:84 (`dependances.fournisseurs`).
    foyer.configurer(foyer.racine, fournisseur="memoire")
    attendu = _verifier(
        foyer,
        tmp_path,
        capsys,
        "dependances:\n  fournisseurs: {racine: memoire}\n",
        "a",
    )
    autre = _verifier(
        foyer, tmp_path, capsys, "dependances:\n  fournisseurs: {racine: autre}\n", "b"
    )
    assert attendu == (0, [])
    assert autre[0] == 1
    assert [m["texte"] for m in autre[1]] == [
        "memory.provider vaut 'memoire', attendu 'autre'"
    ]


def test_r39_dependances__catalogue(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:123 (`dependances.catalogue.copies`).
    sous_hermes = foyer.racine / "copies"
    dehors = tmp_path / "copies-dehors"
    refus = charger_reglages(
        tmp_path / "a", f"dependances:\n  catalogue:\n    copies: {sous_hermes}\n"
    )
    permis = charger_reglages(
        tmp_path / "b", f"dependances:\n  catalogue:\n    copies: {dehors}\n"
    )
    capsys.readouterr()
    code_refus = lancer_cli(refus, "catalogue", "--hermes", str(foyer.racine))
    sortie_refus = capsys.readouterr()
    code_permis = lancer_cli(permis, "catalogue", "--hermes", str(foyer.racine))
    sortie_permis = capsys.readouterr()
    assert code_refus == 2
    assert "des copies" in sortie_refus.err
    assert code_permis == 0
    assert sortie_permis.err == ""


def test_r39_dependances__essai(foyer, tmp_path, capsys):
    # Lecteur : src/empire_harnais/dependances/cli.py:159 (`dependances.essai.cache`).
    sous_hermes = foyer.racine / "cache"
    dehors = tmp_path / "cache-dehors"
    absent = tmp_path / "python-absent"
    rendus = []
    for nom, cache in (("a", sous_hermes), ("b", dehors)):
        reglages = charger_reglages(
            tmp_path / nom,
            f"dependances:\n  essai:\n    cache: {cache}\n    python: {absent}\n",
        )
        capsys.readouterr()
        code = lancer_cli(
            reglages, "essayer", "--hermes", str(foyer.racine), "--sortie", str(tmp_path / f"sortie-{nom}")
        )  # fmt: skip
        rendus.append((code, capsys.readouterr().err))
    assert rendus[0][0] == 2 and rendus[0][1].startswith(
        f"refusé : {sous_hermes} est sous"
    )
    assert rendus[1][0] == 2 and rendus[1][1].startswith(
        "interpréteur de la passerelle introuvable"
    )

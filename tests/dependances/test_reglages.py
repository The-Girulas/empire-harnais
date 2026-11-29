"""Les réglages du module : au schéma (section dependances), neutres par défaut, et lus par
`config.valeur` (changer empire.yaml change le comportement, docs/INTERFACES.md § 2)."""

from __future__ import annotations

import json

import pytest
import yaml

from empire_harnais import config

from .conftest import DEFAUTS, charger_reglages, ecrire, lancer_cli
from .test_verifier import situation_de_l_incident


def test_les_defauts_du_module_sont_au_schema_et_neutres():
    donnees = yaml.safe_load(DEFAUTS.read_text(encoding="utf-8"))
    assert list(donnees) == ["dependances"]
    assert config.valider(donnees, config.lire_schema()) == []
    defauts = donnees["dependances"]
    assert defauts["sources"] == {} and defauts["fournisseurs"] == {}
    assert defauts["plugins"] == [] and defauts["strict"] is False


def test_aucun_nom_propre_dans_le_code_du_module():
    """Les valeurs de l'Empire vont dans empire.yaml, jamais dans le code ni les défauts."""
    dossier = DEFAUTS.parent
    interdits = ("amadeus", "dupont", "mnemosyne", "officine", "cerveau", "freelance",
                 "chasseur", "juriste", "/users/")  # fmt: skip
    for fichier in sorted([*dossier.glob("*.py"), DEFAUTS]):
        texte = fichier.read_text(encoding="utf-8").lower()
        assert [m for m in interdits if m in texte] == [], fichier.name


@pytest.mark.parametrize(
    ("texte", "chemin"),
    [
        ("dependances:\n  strict: oui\n", "dependances.strict"),
        ("dependances:\n  plugins: [' ']\n", "dependances.plugins[0]"),
        ("dependances:\n  sources: {veille: ''}\n", "dependances.sources.veille"),
        ("dependances:\n  fournisseurs: {racine: 3}\n", "dependances.fournisseurs.racine"),
        ("dependances:\n  catalogue:\n    delai_git_s: 0\n", "dependances.catalogue.delai_git_s"),
        ("dependances:\n  essai:\n    delai_uv_s: -5\n", "dependances.essai.delai_uv_s"),
        ("dependances:\n  essai:\n    interprete: /x\n", "dependances.essai.interprete"),
        ("dependances:\n  inconnue: 1\n", "dependances.inconnue"),
    ],
)  # fmt: skip
def test_une_valeur_hors_domaine_est_refusee_et_nommee(tmp_path, texte, chemin):
    modules = tmp_path / "m"
    (modules / "dependances").mkdir(parents=True)
    (modules / "dependances" / "defauts.yaml").write_bytes(DEFAUTS.read_bytes())
    resultat = config.charger_detail(
        ecrire(tmp_path / "u.yaml", texte), dossier_modules=modules
    )
    assert [e.chemin for e in resultat.erreurs] == [chemin]


def test_les_reglages_de_l_empire_passent(tmp_path):
    reglages = charger_reglages(
        tmp_path,
        "dependances:\n"
        "  sources: {veille: ~/code/veille, outil: /srv/outil}\n"
        "  fournisseurs: {racine: memoire, alpha: autre}\n"
        "  plugins: [veille, outils/c]\n"
        "  strict: true\n"
        "  catalogue: {copies: /tmp/copies, correctifs: null, delai_git_s: 30}\n"
        "  essai: {python: null, cache: /tmp/cache, delai_uv_s: 600}\n",
    )
    assert config.valeur(reglages, "dependances.sources.veille") == "~/code/veille"


# --- empire.yaml change le comportement -------------------------------------------------------


def manques_avec(foyer, tmp_path, capsys, texte: str, *options: str):
    reglages = charger_reglages(tmp_path / "r", texte)
    code = lancer_cli(
        reglages, "verifier", "--hermes", str(foyer.racine), "--json", *options
    )
    return code, json.loads(capsys.readouterr().out)


def test_fournisseur_attendu_lu_dans_empire_yaml(foyer, tmp_path, capsys):
    foyer.configurer(foyer.racine, fournisseur="")
    code, liste = manques_avec(
        foyer, tmp_path, capsys, "dependances:\n  fournisseurs: {racine: memoire}\n"
    )
    assert code == 1
    assert [m["texte"] for m in liste] == [
        "memory.provider vaut None, attendu 'memoire'"
    ]


def test_sources_lues_dans_empire_yaml_et_completees_en_argument(
    foyer, tmp_path, capsys
):
    depot = tmp_path / "depot"
    ecrire(depot / "veille" / "__init__.py", "import selectolax\n")
    foyer.configurer(foyer.racine, actives=["veille"])
    foyer.plugin(foyer.racine, "veille", {"__init__.py": "import veille\n"})
    texte = f"dependances:\n  sources: {{veille: {tmp_path / 'ailleurs'}}}\n"
    _code, faux = manques_avec(foyer, tmp_path, capsys, texte)
    assert [m["texte"] for m in faux] == [
        "importe veille (au chargement) : introuvable dans l'environnement"
    ]
    _code, juste = manques_avec(
        foyer, tmp_path, capsys, texte, "--sources", f"veille={depot}"
    )
    assert [m["texte"] for m in juste] == [
        "importe selectolax (au chargement) : introuvable dans l'environnement"
    ]


def test_strict_et_plugins_lus_dans_empire_yaml(foyer, tmp_path, capsys):
    foyer.installer("playwright")
    foyer.verrouiller(["playwright"])
    foyer.configurer(foyer.racine, actives=["veille", "autre"])
    foyer.plugin(
        foyer.racine, "veille", {"plugin.yaml": "python_dependencies: ['playwright']\n"}
    )
    foyer.plugin(foyer.racine, "autre", {"__init__.py": "import absent\n"})
    code, liste = manques_avec(
        foyer, tmp_path, capsys, "dependances:\n  strict: true\n  plugins: [veille]\n"
    )
    assert code == 1
    assert [m["sujet"] for m in liste] == ["racine:veille"]


def test_racine_de_hermes_lue_au_socle(foyer, tmp_path, capsys):
    situation_de_l_incident(foyer)
    reglages = charger_reglages(tmp_path / "r", f"chemins:\n  hermes: {foyer.racine}\n")
    assert lancer_cli(reglages, "verifier", "--json") == 1
    assert json.loads(capsys.readouterr().out)


def test_le_vrai_chargeur_lit_le_fichier_nomme(foyer, tmp_path, capsys):
    """Sans réglages injectés : `--config` passe par config.charger, défauts de tous les modules."""
    foyer.configurer(foyer.racine, fournisseur="")
    fichier = ecrire(
        tmp_path / "empire.yaml",
        f"chemins:\n  hermes: {foyer.racine}\ndependances:\n  fournisseurs: {{racine: memoire}}\n",
    )
    assert lancer_cli(None, "verifier", "--config", str(fichier)) == 1
    assert "attendu 'memoire'" in capsys.readouterr().out


def test_fichier_de_reglages_absent_erreur_d_usage(tmp_path, capsys):
    assert lancer_cli(None, "verifier", "--config", str(tmp_path / "absent.yaml")) == 2
    assert "réglages illisibles" in capsys.readouterr().err

"""Le vérificateur de dépendances sur des installations factices écrites sur disque.

Porté de [source privée] : mêmes cas, mêmes attendus. Les noms propres de
l'Empire sont remplacés par des noms neutres (« memoire » pour le fournisseur de mémoire,
« voix », « veille »…), la forme des arbres est la même. L'outil est lancé par
`empire dependances verifier` (register du module, réglages par défaut injectés)."""

from __future__ import annotations

import json
import os

import pytest

from .conftest import ecrire, lancer_cli

MEMOIRE_INIT = """
class MemoireProvider:
    def is_available(self):
        try:
            import memoire_tierce
            return True
        except ImportError:
            return False
"""

PYPROJECT_MEMOIRE = """
[project]
name = "plugin-memoire"
version = "0.5.0"
dependencies = [
  "memoire-tierce==3.15.1; sys_platform == 'darwin'",
  "sqlite-vec==0.1.9; sys_platform == 'darwin'",
]
"""


@pytest.fixture
def lancer(reglages):
    def _lancer(foyer, *options):
        return lancer_cli(reglages, "verifier", "--hermes", str(foyer.racine), *options)

    return _lancer


@pytest.fixture
def manques(lancer, capsys):
    def _manques(foyer, *options):
        code = lancer(foyer, "--json", *options)
        return code, json.loads(capsys.readouterr().out)

    return _manques


def textes(liste):
    return [f"{m['gravite']}|{m['sujet']}|{m['texte']}" for m in liste]


def situation_de_l_incident(foyer):
    """Le fournisseur chargé par memory.provider, son paquet installé à la main, rien de déclaré
    (la forme de la fiche de problème du 28 octobre)."""
    foyer.installer("memoire-tierce", "3.15.1", ["memoire_tierce"])
    foyer.installer("sqlite-vec", "0.1.9", ["sqlite_vec"])
    foyer.configurer(foyer.racine, fournisseur="memoire")
    foyer.plugin(
        foyer.racine,
        "memoire",
        {
            "__init__.py": MEMOIRE_INIT,
            "plugin.yaml": "name: plugin-memoire\ndependencies: []\n",
        },
    )


def test_situation_de_l_incident_refusee(foyer, manques):
    situation_de_l_incident(foyer)
    code, liste = manques(foyer)
    assert code == 1
    trouves = textes(liste)
    assert any(
        "environnement|memoire-tierce 3.15.1 installé à la main" in t for t in trouves
    )
    assert any(
        "environnement|sqlite-vec 0.1.9 installé à la main" in t for t in trouves
    )
    assert any(
        t.startswith("bloquant|racine:memoire|importe memoire_tierce (à l'usage)")
        for t in trouves
    )


def test_correction_declaree_et_reconstruite_acceptee(foyer, manques):
    situation_de_l_incident(foyer)
    (foyer.racine / "plugins" / "memoire" / "pyproject.toml").write_text(
        PYPROJECT_MEMOIRE
    )
    foyer.verrouiller(["memoire-tierce", "sqlite-vec"])
    code, liste = manques(foyer, "--fournisseur", "racine=memoire")
    assert (code, liste) == (0, [])


def test_declaree_mais_pas_encore_reconstruite(foyer, manques):
    situation_de_l_incident(foyer)
    (foyer.racine / "plugins" / "memoire" / "pyproject.toml").write_text(
        PYPROJECT_MEMOIRE
    )
    _code, liste = manques(foyer)
    assert "bloquant|racine:memoire|sqlite-vec déclaré mais absent du verrou" in textes(
        liste
    )


def test_declaree_verrouillee_mais_non_installee(foyer, manques):
    """L'état que laisserait une reconstruction en échec : soundfile au verrou, déclaré par le
    plugin, mais absent de l'environnement."""
    foyer.configurer(foyer.racine, actives=["voix"])
    foyer.plugin(
        foyer.racine,
        "voix",
        {
            "pyproject.toml": "[project]\nname = 'voix'\nversion = '0.1.0'\n"
            "dependencies = [\"soundfile==0.14.0; sys_platform == 'darwin'\"]\n"
        },
    )
    foyer.verrouiller(["soundfile"])
    code, liste = manques(foyer)
    assert code == 1
    assert textes(liste) == ["bloquant|racine:voix|soundfile déclaré mais non installé"]


def test_dependance_maison_sans_marqueur_signalee(foyer, manques, lancer):
    foyer.installer("playwright")
    foyer.verrouiller(["playwright"])
    profil = foyer.profil("veilleur", actives=["veille"])
    foyer.plugin(
        profil,
        "veille",
        {"plugin.yaml": "python_dependencies: ['playwright>=1.60.0,<2']\n"},
    )
    code, liste = manques(foyer)
    assert code == 0
    assert textes(liste) == [
        "alerte|veilleur:veille|« playwright>=1.60.0,<2 » sans marqueur de plateforme"
    ]
    assert lancer(foyer, "--strict") == 1


def test_plugin_de_catalogue_sans_marqueur_toleré(foyer, manques):
    foyer.installer("aiohttp")
    foyer.verrouiller(["aiohttp"])
    foyer.configurer(foyer.racine, actives=["domotique"])
    foyer.plugin(
        foyer.racine,
        "domotique",
        {
            ".hermes-catalog.json": "{}",
            "pyproject.toml": "[project]\nname='h'\ndependencies=['aiohttp>=3.9,<4']\n",
        },
    )
    assert manques(foyer) == (0, [])


def test_plugin_active_puis_desactive_par_hermes(foyer, manques):
    foyer.configurer(foyer.racine, actives=["veille"], desactives=["veille"])
    foyer.plugin(foyer.racine, "veille", {"plugin.yaml": "name: veille\n"})
    code, liste = manques(foyer)
    assert code == 1
    assert (
        "bloquant|racine:veille|activé mais aussi dans plugins.disabled (désactivé par Hermes ?)"
        in textes(liste)
    )


def test_fournisseur_vide_apres_eviction(foyer, manques):
    foyer.configurer(foyer.racine, fournisseur="")
    code, liste = manques(foyer, "--fournisseur", "racine=memoire")
    assert code == 1
    assert textes(liste) == [
        "bloquant|racine|memory.provider vaut None, attendu 'memoire'"
    ]


def test_import_absent_au_chargement_bloque_a_l_usage_alerte(foyer, manques):
    foyer.configurer(foyer.racine, actives=["voix"])
    foyer.plugin(
        foyer.racine,
        "voix",
        {"__init__.py": "import numpy\ndef lire():\n    import soundfile\n"},
    )
    code, liste = manques(foyer)
    assert code == 1
    assert textes(liste) == [
        "bloquant|racine:voix|importe numpy (au chargement) : introuvable dans l'environnement",
        "alerte|racine:voix|importe soundfile (à l'usage) : introuvable dans l'environnement",
    ]


def test_imports_locaux_hermes_et_bibliotheque_ignores(foyer, manques):
    foyer.configurer(foyer.racine, actives=["garde"])
    foyer.plugin(
        foyer.racine,
        "garde",
        {
            "__init__.py": "import json\nimport agent\nfrom hook import f\nfrom . import voisin\n",
            "hook.py": "def f():\n    pass\n",
            "voisin.py": "",
        },
    )
    assert manques(foyer) == (0, [])


def test_plugin_cale_suit_ses_sources(foyer, tmp_path, manques):
    depot = tmp_path / "depot-de-code"
    ecrire(depot / "veille" / "__init__.py", "")
    ecrire(depot / "veille" / "tools" / "__init__.py", "from . import fetch\n")
    ecrire(
        depot / "veille" / "tools" / "fetch.py",
        "from selectolax.parser import HTMLParser\n",
    )
    foyer.configurer(foyer.racine, actives=["veille"])
    foyer.plugin(foyer.racine, "veille", {"__init__.py": "import veille.tools\n"})
    _code, sans = manques(foyer)
    assert textes(sans) == [
        "bloquant|racine:veille|importe veille (au chargement) : introuvable dans l'environnement"
    ]
    _code, avec = manques(foyer, "--sources", f"veille={depot}")
    assert textes(avec) == [
        "bloquant|racine:veille|importe selectolax (au chargement) : introuvable dans l'environnement"
    ]


def test_liens_hors_du_dossier_et_lien_casse(foyer, tmp_path, manques):
    ailleurs = tmp_path / "venv311" / "memoire_paquet"
    ecrire(ailleurs / "__init__.py", "")
    ecrire(ailleurs / "tools.py", "")
    foyer.configurer(foyer.racine, actives=["memoire"])
    dossier = foyer.racine / "plugins" / "memoire"
    dossier.mkdir(parents=True)
    os.symlink(ailleurs / "__init__.py", dossier / "__init__.py")
    os.symlink(ailleurs / "tools.py", dossier / "tools.py")
    os.symlink(tmp_path / "disparu.py", dossier / "disparu.py")
    code, liste = manques(foyer)
    assert code == 1
    assert textes(liste) == [
        "bloquant|racine:memoire|lien cassé : disparu.py",
        f"alerte|racine:memoire|2 liens vers {ailleurs} : le code du plugin vit hors de son dossier",
    ]


def test_limiter_a_un_plugin(foyer, manques):
    situation_de_l_incident(foyer)
    foyer.configurer(foyer.racine, actives=["voix"], fournisseur="memoire")
    foyer.plugin(
        foyer.racine, "voix", {"__init__.py": "def f():\n    import soundfile\n"}
    )
    _code, liste = manques(foyer, "--plugin", "voix")
    assert [m["sujet"] for m in liste] == ["racine:voix"]


def test_plugin_livre_avec_hermes_ignore(foyer, manques):
    ecrire(
        foyer.racine / "hermes-agent" / "plugins" / "web" / "__init__.py",
        "import inexistant\n",
    )
    foyer.configurer(foyer.racine, actives=["web", "fantome"])
    assert textes(manques(foyer)[1]) == [
        "alerte|racine:fantome|activé mais introuvable"
    ]


def test_sortie_texte_et_resume(foyer, lancer, capsys):
    situation_de_l_incident(foyer)
    assert lancer(foyer) == 1
    sortie = capsys.readouterr().out.splitlines()
    assert sortie[-1] == "3 manque(s) bloquant(s), 0 alerte(s)."
    assert all(ligne.startswith("[bloquant] ") for ligne in sortie[:-1])


@pytest.mark.parametrize("option", [["--sources", "sansegal"], ["--fournisseur", "=x"]])
def test_usage_faux(foyer, lancer, capsys, option):
    assert lancer(foyer, *option) == 2
    assert "usage" in capsys.readouterr().err


def test_installation_illisible(tmp_path, reglages, capsys):
    code = lancer_cli(reglages, "verifier", "--hermes", str(tmp_path / "rien"))
    assert code == 2
    assert "lecture impossible" in capsys.readouterr().err

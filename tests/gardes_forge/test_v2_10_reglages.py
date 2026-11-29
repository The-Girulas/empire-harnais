"""V2-10, les réglages et le code : V210-11 (les clés `gardes_forge.*`, leurs défauts et leurs
refus) et V210-13 (un code agnostique, sans base, sans lancement, sans tiret long).

Spécification : [source privée].
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import pytest

from .montage_v2_10 import SOUS_COMMANDES, module

RACINE = Path(__file__).resolve().parents[2]
MODULE = RACINE / "src" / "empire_harnais" / "gardes_forge"

DEFAUTS_ATTENDUS = {
    "flux": True,
    "delai_s": 5,
    "general": "forge",
    "profils": None,
    "outils": ["write_file", "patch"],
    "exceptions": ["kanban/workspaces", "kanban/boards/*/workspaces"],
    "sous_commandes": list(SOUS_COMMANDES),
    # Correction A de l'intégration de la vague 2 (arbitrage 6) : la clé neuve et son défaut.
    "catastrophiques": [
        "diskutil erase*",
        "diskutil secureerase*",
        "diskutil zerodisk*",
        "diskutil randomdisk*",
        "diskutil partitiondisk*",
        "diskutil apfs delete*",
        "diskutil apfs erase*",
        "csrutil disable*",
        "csrutil authenticated-root disable*",
        "spctl --master-disable*",
        "spctl --global-disable*",
        "fdesetup disable*",
        "nvram -c*",
        "tmutil delete *",
        "tmutil deletelocalsnapshots *",
        "tmutil disable*",
        "rm * /users",
        "rm * /users/",
        "rm * /users/[*]",
        "rm * /system",
        "rm * /system/",
        "rm * /system/[*]",
        "rm * /applications",
        "rm * /applications/",
        "rm * /applications/[*]",
        "rm * /library",
        "rm * /library/",
        "rm * /library/[*]",
        "rm * /private",
        "rm * /private/",
        "rm * /private/[*]",
    ],  # fmt: skip
}


# ------------------------------------------------------------------ V210-11, les réglages


def test_v210_11_les_defauts():
    assert module().DEFAUTS == DEFAUTS_ATTENDUS


@pytest.mark.parametrize("reglages", [{}, {"gardes_forge": None}, {"gardes_forge": {}}])
def test_v210_11_sans_table_les_defauts(reglages):
    m = module()
    assert m.lire(reglages) == DEFAUTS_ATTENDUS


def test_v210_11_lire_ne_touche_pas_les_defauts():
    m = module()
    avant = copy.deepcopy(m.DEFAUTS)
    lu = m.lire({})
    lu["outils"].append("x")
    lu["exceptions"].clear()
    assert m.DEFAUTS == avant


def test_v210_11_la_fusion_cle_a_cle():
    m = module()
    lu = m.lire({"gardes_forge": {"flux": False, "outils": ["patch"]}})
    attendu = dict(DEFAUTS_ATTENDUS, flux=False, outils=["patch"])
    assert lu == attendu


@pytest.mark.parametrize(
    "valeur",
    [
        {"profils": ["a", "b"]},
        {"profils": []},
        {"outils": []},
        {"exceptions": []},
        {"exceptions": ["a/b", "x/*/y"]},
        {"delai_s": 0.3},
        {"delai_s": 25},
        {"general": "atelier"},
        {"sous_commandes": ["config", "mon-outil", "a_b2"]},
    ],
)
def test_v210_11_des_valeurs_permises(valeur):
    m = module()
    lu = m.lire({"gardes_forge": valeur})
    for cle, v in valeur.items():
        assert lu[cle] == v


@pytest.mark.parametrize(
    "gardes, cle",
    [
        ({"inconnue": 1}, "gardes_forge.inconnue"),
        ({"flux": "oui"}, "gardes_forge.flux"),
        ({"flux": 1}, "gardes_forge.flux"),
        ({"delai_s": 0}, "gardes_forge.delai_s"),
        ({"delai_s": -1}, "gardes_forge.delai_s"),
        ({"delai_s": 26}, "gardes_forge.delai_s"),
        ({"delai_s": True}, "gardes_forge.delai_s"),
        ({"delai_s": "5"}, "gardes_forge.delai_s"),
        ({"general": ""}, "gardes_forge.general"),
        ({"general": "  "}, "gardes_forge.general"),
        ({"general": None}, "gardes_forge.general"),
        ({"general": ["forge"]}, "gardes_forge.general"),
        ({"profils": "forge"}, "gardes_forge.profils"),
        ({"profils": [""]}, "gardes_forge.profils"),
        ({"profils": [3]}, "gardes_forge.profils"),
        ({"outils": "write_file"}, "gardes_forge.outils"),
        ({"outils": [""]}, "gardes_forge.outils"),
        ({"outils": None}, "gardes_forge.outils"),
        ({"exceptions": ["/abs"]}, "gardes_forge.exceptions"),
        ({"exceptions": ["~/x"]}, "gardes_forge.exceptions"),
        ({"exceptions": ["a/../b"]}, "gardes_forge.exceptions"),
        ({"exceptions": [".."]}, "gardes_forge.exceptions"),
        ({"exceptions": [""]}, "gardes_forge.exceptions"),
        ({"exceptions": "kanban"}, "gardes_forge.exceptions"),
        ({"sous_commandes": []}, "gardes_forge.sous_commandes"),
        ({"sous_commandes": ["con fig"]}, "gardes_forge.sous_commandes"),
        ({"sous_commandes": ["-config"]}, "gardes_forge.sous_commandes"),
        ({"sous_commandes": ["config*"]}, "gardes_forge.sous_commandes"),
        ({"sous_commandes": [""]}, "gardes_forge.sous_commandes"),
        ({"sous_commandes": None}, "gardes_forge.sous_commandes"),
    ],
)
def test_v210_11_les_refus_nomment_la_cle(gardes, cle):
    m = module()
    with pytest.raises(m.ReglageRefuse) as refus:
        m.lire({"gardes_forge": gardes})
    assert cle in str(refus.value)


@pytest.mark.parametrize("valeur", [["x"], "x", 3])
def test_v210_11_gardes_forge_qui_n_est_pas_une_table(valeur):
    m = module()
    with pytest.raises(m.ReglageRefuse) as refus:
        m.lire({"gardes_forge": valeur})
    assert "gardes_forge" in str(refus.value)


def test_v210_11_reglages_qui_ne_sont_pas_une_table():
    m = module()
    with pytest.raises(m.ReglageRefuse):
        m.lire(["x"])


def test_v210_11_le_fragment_de_schema():
    from empire_harnais import config_schema

    m = module()
    config_schema.verifier_schema(m.FRAGMENT)
    assert m.FRAGMENT.get("additionalProperties") is False
    assert config_schema.valider(m.DEFAUTS, m.FRAGMENT) == []
    assert config_schema.valider({"inconnue": 1}, m.FRAGMENT) != []
    assert config_schema.valider({"delai_s": 0}, m.FRAGMENT) != []
    assert config_schema.valider({"flux": "oui"}, m.FRAGMENT) != []
    assert config_schema.valider({"sous_commandes": []}, m.FRAGMENT) != []
    assert config_schema.valider({"profils": None, "outils": []}, m.FRAGMENT) == []


def test_v210_11_aucun_defauts_yaml_avant_l_integration():
    """Un `gardes_forge/defauts.yaml` ferait refuser tout chargement tant que le schéma partagé
    n'a pas la clé `gardes_forge` (config.defauts_modules)."""
    from empire_harnais import config

    module()
    if "gardes_forge" in config.lire_schema()["properties"]:
        pytest.skip(
            "le schéma partagé porte la clé gardes_forge : l'intégration est faite"
        )
    assert MODULE.is_dir(), f"le paquet est absent : {MODULE}"
    assert not (MODULE / "defauts.yaml").exists()


# ------------------------------------------------------------------ V210-13, le code


def _sources() -> dict[str, str]:
    module()
    assert MODULE.is_dir(), f"le paquet est absent : {MODULE}"
    fichiers = sorted(MODULE.rglob("*.py"))
    assert fichiers, "aucun fichier Python dans le paquet"
    return {str(f): f.read_text(encoding="utf-8") for f in fichiers}


TIRETS_LONGS = (chr(0x2014), chr(0x2013))


def test_v210_13_aucun_tiret_long():
    for chemin, texte in _sources().items():
        for tiret in TIRETS_LONGS:
            assert tiret not in texte, f"{chemin} : U+{ord(tiret):04X}"


IMPORTS_INTERDITS = re.compile(
    r"^\s*(?:import|from)\s+(sqlite3|subprocess|socket|hermes_cli)\b", re.MULTILINE
)


def test_v210_13_ni_base_ni_lancement_ni_hermes():
    for chemin, texte in _sources().items():
        trouve = IMPORTS_INTERDITS.findall(texte)
        assert not trouve, f"{chemin} importe {trouve}"


MOTS_D_INSTANCE = [
    re.compile(r"Le Monarque"),
    re.compile(r"Amadeus", re.IGNORECASE),
    re.compile(r"chasseur", re.IGNORECASE),
    re.compile(r"juriste", re.IGNORECASE),
    re.compile(r"tr[eé]sorier", re.IGNORECASE),
    re.compile(r"[eé]claireur", re.IGNORECASE),
    re.compile(r"/Users/"),
    re.compile(r"\.hermes\b"),
    re.compile(r"""["']default["']"""),
]


def test_v210_13_aucun_nom_d_instance():
    for chemin, texte in _sources().items():
        for motif in MOTS_D_INSTANCE:
            assert not motif.search(texte), f"{chemin} nomme {motif.pattern}"

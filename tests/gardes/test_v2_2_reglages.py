"""V2-2, les réglages et le code : V22-12 (les clés `gardes.*`, leurs défauts et leurs refus) et
V22-14 (un code agnostique, sans base, sans lancement, sans tiret long).

Spécification : [source privée].
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
MODULE = RACINE / "src" / "empire_harnais" / "gardes"

DEFAUTS_ATTENDUS = {
    "flux": True,
    "delai_s": 5,
    "fin_sans_action": {
        "hors_actions": [
            "kanban_complete",
            "kanban_request_review",
            "kanban_block",
            "kanban_heartbeat",
            "kanban_comment",
        ]
    },
    "carte_finie": {
        "etats": ["done", "archived"],
        "outils": [
            "kanban_complete",
            "kanban_block",
            "kanban_request_review",
            "kanban_request_changes",
            "kanban_schedule",
            "kanban_unblock",
            "kanban_heartbeat",
            "kanban_attach",
            "kanban_attach_url",
            "kanban_link",
        ],
        "verbes": [
            "complete",
            "block",
            "unblock",
            "schedule",
            "request-review",
            "request-changes",
            "reopen-review",
            "edit",
            "assign",
            "reassign",
            "promote",
            "claim",
            "heartbeat",
            "link",
        ],
    },
    "blocage": {"natures": ["dependency", "needs_input", "capability", "transient"]},
    "avant_p5": {"derniere_etape": 8},
    "skill_manage": {"permis": None},
    "enumerations": [],
    "carte_neuve": {"intention": ["But", "État final", "Ce qu'on ne fait pas"]},
}


def _reglages():
    return importlib.import_module("empire_harnais.gardes.reglages")


# ------------------------------------------------------------------ V22-12, les réglages


def test_v22_12_les_defauts():
    assert _reglages().DEFAUTS == DEFAUTS_ATTENDUS


def test_v22_12_lire_sans_table_rend_les_defauts():
    r = _reglages()
    assert r.lire({}) == DEFAUTS_ATTENDUS
    assert r.lire({"gardes": {}}) == DEFAUTS_ATTENDUS


def test_v22_12_la_fusion_cle_a_cle():
    r = _reglages()
    lu = r.lire({"gardes": {"delai_s": 2, "carte_finie": {"etats": ["done"]}}})
    assert lu["delai_s"] == 2
    assert lu["carte_finie"]["etats"] == ["done"]
    assert lu["carte_finie"]["outils"] == DEFAUTS_ATTENDUS["carte_finie"]["outils"]
    assert lu["blocage"] == DEFAUTS_ATTENDUS["blocage"]
    assert r.DEFAUTS == DEFAUTS_ATTENDUS, "lire ne modifie pas les défauts"


def test_v22_12_les_valeurs_permises():
    r = _reglages()
    regle = {
        "outil": "store",
        "quand": {"op": "set_status"},
        "champ": "status",
        "valeurs": ["a"],
    }
    lu = r.lire(
        {
            "gardes": {
                "flux": False,
                "delai_s": 0.3,
                "fin_sans_action": {"hors_actions": []},
                "blocage": {"natures": ["dependency"]},
                "avant_p5": {"derniere_etape": 0},
                "skill_manage": {"permis": []},
                "enumerations": [
                    regle,
                    {"outil": "noter", "champ": "etat", "valeurs": ["x"]},
                ],
                "carte_neuve": {"intention": []},
            }
        }
    )
    assert lu["delai_s"] == 0.3 and lu["avant_p5"]["derniere_etape"] == 0
    assert lu["enumerations"][0] == regle
    assert (
        r.lire({"gardes": {"avant_p5": {"derniere_etape": 12}, "delai_s": 25}})[
            "delai_s"
        ]
        == 25
    )


REFUS = [
    ({"flux": "oui"}, "gardes.flux"),
    ({"delai_s": 0}, "gardes.delai_s"),
    ({"delai_s": 30}, "gardes.delai_s"),
    ({"delai_s": "5"}, "gardes.delai_s"),
    ({"delai_s": True}, "gardes.delai_s"),
    (
        {"fin_sans_action": {"hors_actions": "kanban_*"}},
        "gardes.fin_sans_action.hors_actions",
    ),
    ({"fin_sans_action": {"hors_actions": [1]}}, "gardes.fin_sans_action.hors_actions"),
    ({"carte_finie": {"etats": []}}, "gardes.carte_finie.etats"),
    ({"carte_finie": {"outils": "kanban_block"}}, "gardes.carte_finie.outils"),
    ({"carte_finie": {"verbes": [None]}}, "gardes.carte_finie.verbes"),
    ({"blocage": {"natures": []}}, "gardes.blocage.natures"),
    ({"blocage": {"natures": ["autre"]}}, "gardes.blocage.natures"),
    ({"avant_p5": {"derniere_etape": 13}}, "gardes.avant_p5.derniere_etape"),
    ({"avant_p5": {"derniere_etape": -1}}, "gardes.avant_p5.derniere_etape"),
    ({"avant_p5": {"derniere_etape": True}}, "gardes.avant_p5.derniere_etape"),
    ({"avant_p5": {"derniere_etape": 8.0}}, "gardes.avant_p5.derniere_etape"),
    ({"skill_manage": {"permis": "orch"}}, "gardes.skill_manage.permis"),
    ({"skill_manage": {"permis": [""]}}, "gardes.skill_manage.permis"),
    ({"enumerations": {"outil": "store"}}, "gardes.enumerations"),
    (
        {"enumerations": [{"champ": "status", "valeurs": ["a"]}]},
        "gardes.enumerations[0].outil",
    ),
    (
        {"enumerations": [{"outil": "store", "valeurs": ["a"]}]},
        "gardes.enumerations[0].champ",
    ),
    (
        {"enumerations": [{"outil": "store", "champ": "status"}]},
        "gardes.enumerations[0].valeurs",
    ),
    (
        {"enumerations": [{"outil": "store", "champ": "status", "valeurs": []}]},
        "gardes.enumerations[0].valeurs",
    ),
    (
        {"enumerations": [{"outil": "store", "champ": "status", "valeurs": [3]}]},
        "gardes.enumerations[0].valeurs",
    ),
    (
        {
            "enumerations": [
                {"outil": "store", "champ": "status", "valeurs": ["a"], "quand": "op"}
            ]
        },
        "gardes.enumerations[0].quand",
    ),
    (
        {
            "enumerations": [
                {"outil": "store", "champ": "status", "valeurs": ["a"], "autre": 1}
            ]
        },
        "gardes.enumerations[0].autre",
    ),
    ({"carte_neuve": {"intention": "But"}}, "gardes.carte_neuve.intention"),
    ({"carte_neuve": {"rubriques": ["Résultat"]}}, "gardes.carte_neuve.rubriques"),
    ({"carte_neuve": {"intention": [""]}}, "gardes.carte_neuve.intention"),
    ({"inconnue": 1}, "gardes.inconnue"),
    ({"blocage": {"inconnue": 1}}, "gardes.blocage.inconnue"),
]


@pytest.mark.parametrize("gardes,cle", REFUS, ids=[c for _, c in REFUS])
def test_v22_12_un_refus_nomme_la_cle(gardes, cle):
    r = _reglages()
    assert issubclass(r.ReglageRefuse, ValueError)
    with pytest.raises(r.ReglageRefuse) as refus:
        r.lire({"gardes": gardes})
    assert cle in str(refus.value)


def test_v22_12_gardes_qui_n_est_pas_une_table():
    r = _reglages()
    with pytest.raises(r.ReglageRefuse) as refus:
        r.lire({"gardes": ["x"]})
    assert "gardes" in str(refus.value)


def test_v22_12_le_fragment_de_schema():
    from empire_harnais import config_schema

    r = _reglages()
    config_schema.verifier_schema(r.FRAGMENT)
    assert r.FRAGMENT.get("additionalProperties") is False
    assert config_schema.valider(r.DEFAUTS, r.FRAGMENT) == []
    assert config_schema.valider({"inconnue": 1}, r.FRAGMENT) != []
    assert config_schema.valider({"delai_s": 0}, r.FRAGMENT) != []


def test_v22_12_aucun_defauts_yaml_avant_l_integration():
    """Un `gardes/defauts.yaml` ferait refuser tout chargement tant que le schéma partagé n'a pas
    la clé `gardes` (config.defauts_modules)."""
    from empire_harnais import config

    if "gardes" in config.lire_schema()["properties"]:
        pytest.skip("le schéma partagé porte la clé gardes : l'intégration est faite")
    assert MODULE.is_dir(), f"le paquet est absent : {MODULE}"
    assert not (MODULE / "defauts.yaml").exists()


# ------------------------------------------------------------------ V22-14, le code


def _sources() -> dict[str, str]:
    assert MODULE.is_dir(), f"le paquet est absent : {MODULE}"
    fichiers = sorted(MODULE.rglob("*.py"))
    assert fichiers, "aucun fichier Python dans le paquet"
    return {str(f): f.read_text(encoding="utf-8") for f in fichiers}


TIRETS_LONGS = (chr(0x2014), chr(0x2013))


def test_v22_14_aucun_tiret_long():
    for chemin, texte in _sources().items():
        for tiret in TIRETS_LONGS:
            assert tiret not in texte, f"{chemin} : U+{ord(tiret):04X}"


IMPORTS_INTERDITS = re.compile(
    r"^\s*(?:import|from)\s+(sqlite3|subprocess|socket|hermes_cli)\b", re.MULTILINE
)


def test_v22_14_ni_base_ni_lancement_ni_hermes():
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
    re.compile(r"pending_review"),
    re.compile(r"/Users/"),
    re.compile(r"""["']default["']"""),
]


def test_v22_14_aucun_nom_d_instance():
    for chemin, texte in _sources().items():
        for motif in MOTS_D_INSTANCE:
            assert not motif.search(texte), f"{chemin} porte {motif.pattern}"


def test_v22_14_le_paquet_s_importe_sans_hermes():
    """Le poste rend `hermes_cli` impossible à importer (conftest) : le paquet s'importe quand
    même, et n'ouvre ni base ni sous-processus (conftest)."""
    mod = importlib.import_module("empire_harnais.gardes")
    assert hasattr(mod, "Gardes")

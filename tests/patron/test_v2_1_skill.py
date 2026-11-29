"""V2-1 · le skill généré et la doctrine versée : critères V21-15 et V21-16.

Spécification : [source privée] (campagne).
Les deux références de doctrine viennent de [source privée] (campagne) ; qui les lit et
quand : [source privée], « Qui lit quoi, et quand ». Les titres de section
attendus sont recopiés ici des deux sources, tels qu'au 18/11/2026.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais.patron import skill

from .garde import termes_trouves

DEPOT_SKILL = Path(__file__).resolve().parents[2] / "skills" / "patron"

CADRE = "references/decision-cadre-et-options.md"
PIEGES = "references/decision-pieges-et-mythes.md"

TITRES_CADRE = (
    "## Le réflexe en dix questions (EX-335)",
    "## Étape 1 : les modificateurs du palier (EX-111)",
    "## Étape 1 : la liste rapide du palier léger (EX-412)",
    "## Étape 2 : cadrer (EX-114, EX-424)",
    "## Étape 2 : les objectifs en cinq passes (EX-115)",
    "## Étape 2 : les critères de processus (EX-437)",
    "## Étape 3 : la qualité de l'information (EX-336)",
    "## Étape 4 : l'idéal d'abord (EX-121)",
    "## Étape 4 : le pré-défilé (EX-415)",
    "## Étape 4 : auditer la couverture par un arbre MECE (EX-413)",
    "## Étapes 4 à 6 : la variante solo des estimations (EX-421)",
    "## Les cotes des outils de l'étape 1 à 5 (part d'EX-112)",
)
TITRES_PIEGES = (
    "## Étape 6 : les pièges de chaque outil",
    "## Étape 8 : être en désaccord et s'engager (EX-423)",
    "## Étape 12 : revoir, et nourrir les bibliothèques (EX-129)",
    "## Le débiaisage des consignes (EX-422)",
    "## Les cotes des outils des étapes 6 à 12 (part d'EX-112)",
    "## Les mythes que la doctrine n'encode pas (part d'EX-112)",
)

INSTANCE = (
    "Le Monarque",
    "Amadeus",
    "pegase",
    "pegase",
    "/Users/",
    "~/empire",
    "~/Carnet",
    "chantier",
)

CHAMPS_BRIEF = ("objectif", "format_sortie", "outils", "limites", "angle", "brouillon")


@pytest.fixture(scope="module")
def fichiers() -> dict[str, str]:
    return skill.rendre()


def _gabarit(fichiers: dict[str, str], nom: str) -> dict:
    return yaml.safe_load(fichiers[f"templates/{nom}.yaml"])


# ------------------------------------------------------------------ V21-15


def test_v21_15_gabarit_du_brief(fichiers):
    gabarit = yaml.safe_load(fichiers["templates/brief-soldat.yaml"])
    assert set(CHAMPS_BRIEF) <= set(gabarit), list(gabarit)


def test_v21_15_gabarit_du_brief_sur_le_disque():
    texte = (DEPOT_SKILL / "templates" / "brief-soldat.yaml").read_text(
        encoding="utf-8"
    )
    assert set(CHAMPS_BRIEF) <= set(yaml.safe_load(texte))


def test_v21_15_la_reference_de_l_etape_9_nomme_le_brief(fichiers):
    assert "templates/brief-soldat.yaml" in fichiers["references/etape-09-executer.md"]


def test_v21_15_gabarit_de_l_etape_1(fichiers):
    g = _gabarit(fichiers, "etape-01-classer")
    for champ in ("forme", "moteur", "portes", "roles_decision", "confinement"):
        assert champ in g, champ
    assert {"recommande", "consent", "decide"} <= set(g["roles_decision"])


def test_v21_15_gabarit_de_l_etape_4(fichiers):
    g = _gabarit(fichiers, "etape-04-reconnaitre")
    assert {"par", "reponses"} <= set(g["questions_manquantes"])


def test_v21_15_gabarit_de_l_etape_6(fichiers):
    g = _gabarit(fichiers, "etape-06-choisir")
    assert {"cherchee", "retenue", "palier_initial"} <= set(g["version_reversible"])
    assert {"regle", "constat"} <= set(g["arret"])


def test_v21_15_gabarit_de_l_etape_7(fichiers):
    g = _gabarit(fichiers, "etape-07-planifier")
    contrat = g["cartes"][0]["contrat_fin"]
    assert set(contrat) >= {
        "resultat",
        "verification",
        "contraintes",
        "perimetre",
        "arret",
    }


def test_v21_15_gabarit_de_l_etape_9(fichiers):
    g = _gabarit(fichiers, "etape-09-executer")
    attendus = {
        "etat",
        "resume",
        "fichiers_changes",
        "verification",
        "dependances",
        "notes_reprise",
        "risque_residuel",
    }
    assert attendus <= set(g["passation"])
    assert list(g["estimation"])[:2] == ["conclusions", "recommandations"]


def test_v21_15_gabarit_de_l_etape_10(fichiers):
    assert "raison_blocage" in _gabarit(fichiers, "etape-10-verifier")


def test_v21_15_gabarit_de_l_etape_12(fichiers):
    assert "notes_reprise" in _gabarit(fichiers, "etape-12-clore")["passation"]


def test_v21_15_le_depot_est_la_generation():
    assert skill.comparer(DEPOT_SKILL) == []


# ------------------------------------------------------------------ V21-16


@pytest.mark.parametrize(
    "nom, titres", [(CADRE, TITRES_CADRE), (PIEGES, TITRES_PIEGES)]
)
def test_v21_16_chaque_section_versee(nom, titres, fichiers):
    texte = fichiers[nom]
    lignes = set(texte.splitlines())
    manquants = [t for t in titres if t not in lignes]
    assert manquants == [], manquants


@pytest.mark.parametrize("nom", [CADRE, PIEGES])
def test_v21_16_sur_le_disque(nom, fichiers):
    sur_disque = (DEPOT_SKILL / nom).read_text(encoding="utf-8")
    assert sur_disque == fichiers[nom]


@pytest.mark.parametrize("nom", [CADRE, PIEGES])
def test_v21_16_aucun_nom_de_l_instance(nom, fichiers):
    texte = fichiers[nom]
    trouves = [mot for mot in INSTANCE if mot.lower() in texte.lower()]
    assert trouves == [], trouves


@pytest.mark.parametrize("nom", [CADRE, PIEGES])
def test_v21_16_aucun_terme_de_domaine(nom, fichiers):
    assert termes_trouves(fichiers[nom]) == []


@pytest.mark.parametrize("nom", [CADRE, PIEGES])
def test_v21_16_aucun_tiret_long(nom, fichiers):
    texte = fichiers[nom]
    for tiret in (chr(0x2014), chr(0x2013)):
        assert tiret not in texte, f"tiret U+{ord(tiret):04X} dans {nom}"


@pytest.mark.parametrize("nom", [CADRE, PIEGES])
def test_v21_16_renvois_relatifs_aux_documents(nom, fichiers):
    assert "docs/" in fichiers[nom]


def test_v21_16_lues_a_la_demande(fichiers):
    lignes = set(fichiers["SKILL.md"].splitlines())
    recopies = [t for t in TITRES_CADRE + TITRES_PIEGES if t in lignes]
    assert recopies == [], recopies


@pytest.mark.parametrize(
    "etape, reference",
    [
        ("etape-01-classer", "decision-cadre-et-options.md"),
        ("etape-02-cadrer", "decision-cadre-et-options.md"),
        ("etape-03-inventorier", "decision-cadre-et-options.md"),
        ("etape-04-reconnaitre", "decision-cadre-et-options.md"),
        ("etape-06-choisir", "decision-pieges-et-mythes.md"),
        ("etape-08-preparer", "decision-pieges-et-mythes.md"),
        ("etape-09-executer", "decision-pieges-et-mythes.md"),
        ("etape-12-clore", "decision-pieges-et-mythes.md"),
    ],
)
def test_v21_16_citee_par_l_etape_qui_la_lit(etape, reference, fichiers):
    assert reference in fichiers[f"references/{etape}.md"]

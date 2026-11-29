"""H6, point 2 : `modeles.soldats` poussé vers `delegation.model` à la relève.

Spécification : [source privée] de la campagne.
Tests d'acceptation de l'auteur neuf du paquet H6, écrits avant le code ; le soldat ne les
récrit pas.

Le choix 6 du principal (16/11, « (6) glm-5.3-flash pour les soldats », réponse « Oui, toutes
(Recommandé) ») n'est porté par aucune pièce (`[source privée]`,
section 1.7). La relève pousse `modeles.soldats`, non nul, vers `delegation.model` de chaque
profil que nomme `generaux` (les généraux de domaine), jamais vers `profils.controleur` ni
`profils.orchestrateur` (`decisions-pilote-integration.md`, section 12, point 5). La source de
la poussée est `modeles.soldats` ; `delegation.provider` n'est pas poussé (l'enfant hérite du
fournisseur du parent, `hermes_cli/config_defaults.py:1345-1346`). Le relevé neuf compare la clé.

Les noms de profils des réglages d'essai sont quelconques (`atelier`, `orch`, `ctrl`) : la règle
lit `generaux` et `profils`, jamais des noms écrits en dur. Les modèles sont factices.
`test_h6_2_deux_valeurs_de_modeles_soldats` est l'essai à deux valeurs de la clé (R39, forme (b)
de `test_h3_releve_r39.py`). Rouges au 20/11 pour la bonne cause : rien ne pousse la clé. Les
gardes (le Contrôleur, l'orchestratrice, un profil hors de `generaux`, la valeur nulle) sont
vertes au 20/11.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from empire_harnais.releve import cles_hermes, releve_neuf

from .test_h3_releve_r39 import lue_par_un_litteral

DEPOT = Path(__file__).resolve().parents[2]
EXEMPLE = DEPOT / "empire.yaml"
DOC = DEPOT / "docs" / "releve.md"
CLE = "delegation.model"
SOURCE = "modeles.soldats"
SOLDAT_A = "famille-soldat/modele-a"
SOLDAT_B = "famille-soldat/modele-b"
DOMAINE = ("poste", "chasseur", "juriste", "forge", "tresorier", "eclaireur")
PHRASE_DOC = (
    "`hermes.orchestrateur` pour le profil `profils.orchestrateur` seulement ; "
    "`modeles.soldats` (vers `delegation.model`) pour chaque profil que nomme `generaux`, "
    "hors `profils.controleur` et `profils.orchestrateur` (choix 6 du 16/11, H6)."
)


def _reglages(soldats: str | None = SOLDAT_A) -> dict:
    """Des réglages d'essai : deux généraux de domaine, le Contrôleur et l'orchestratrice
    nommés aussi sous `generaux`, sous des noms quelconques."""
    return {
        "profils": {"orchestrateur": "orch", "controleur": "ctrl"},
        "generaux": {"forge": {}, "atelier": {}, "ctrl": {}, "orch": {}},
        "modeles": {"soldats": soldats},
    }


def _exemple(soldats: str | None) -> dict:
    """L'empire.yaml d'exemple du harnais, `modeles.soldats` posé."""
    donnees = copy.deepcopy(yaml.safe_load(EXEMPLE.read_text(encoding="utf-8")))
    donnees.setdefault("modeles", {})["soldats"] = soldats
    return donnees


@pytest.mark.parametrize("profil", ["forge", "atelier"])
def test_h6_2_un_general_de_domaine_recoit_le_modele_des_soldats(profil):
    """H6-2 : un profil que nomme `generaux`, ni Contrôleur ni orchestratrice, reçoit
    `delegation.model` à la valeur de `modeles.soldats`, source `modeles.soldats`."""
    pousses = cles_hermes.poussees(_reglages(), profil)
    assert pousses.get(CLE) == (SOLDAT_A, SOURCE), pousses.get(CLE)


@pytest.mark.parametrize("profil", ["ctrl", "orch", "inconnu"])
def test_h6_2_ni_le_controleur_ni_l_orchestratrice_ni_un_inconnu(profil):
    """H6-2 : le profil de `profils.controleur`, celui de `profils.orchestrateur` (tous deux
    nommés sous `generaux` ici) et un profil hors de `generaux` ne reçoivent rien. Garde."""
    assert CLE not in cles_hermes.poussees(_reglages(), profil)


def test_h6_2_deux_valeurs_de_modeles_soldats():
    """H6-2, R39 : le même cas, deux valeurs de `modeles.soldats`, deux `delegation.model`
    poussés ; nulle, la clé n'est pas poussée."""
    un = cles_hermes.poussees(_reglages(SOLDAT_A), "forge")
    deux = cles_hermes.poussees(_reglages(SOLDAT_B), "forge")
    assert un.get(CLE) == (SOLDAT_A, SOURCE)
    assert deux.get(CLE) == (SOLDAT_B, SOURCE)
    assert CLE not in cles_hermes.poussees(_reglages(None), "forge")


def test_h6_2_les_six_generaux_de_domaine_de_l_exemple():
    """H6-2 : sur l'empire.yaml d'exemple, les six généraux de domaine reçoivent la clé ; ni
    le Contrôleur ni default (l'orchestratrice)."""
    empire = _exemple(SOLDAT_A)
    recus = {
        p: cles_hermes.poussees(empire, p).get(CLE)
        for p in (*DOMAINE, "controleur", "default")
    }
    attendus = {p: (SOLDAT_A, SOURCE) for p in DOMAINE}
    attendus.update({"controleur": None, "default": None})
    assert recus == attendus


def test_h6_2_l_exemple_sans_soldats_ne_pousse_rien():
    """H6-2 : `modeles.soldats` nul dans l'exemple du harnais : aucun profil ne reçoit la clé.
    Garde, verte au 20/11."""
    empire = _exemple(None)
    assert [p for p in DOMAINE if CLE in cles_hermes.poussees(empire, p)] == []


def test_h6_2_un_manifeste_qui_pose_une_autre_valeur_est_refuse():
    """H6-2 : une seule source par réglage. Le manifeste qui pose `delegation.model` à une
    autre valeur est refusé, la clé et la source nommées ; à la même valeur, rien."""
    pousses = cles_hermes.poussees(_reglages(), "forge")
    refus = cles_hermes.conflits(pousses, {CLE: "autre-famille/autre"})
    assert len(refus) == 1 and CLE in refus[0] and SOURCE in refus[0], refus
    assert cles_hermes.conflits(pousses, {CLE: SOLDAT_A}) == []


def test_h6_2_le_plan_dit_la_valeur_et_sa_source():
    """H6-2 : la ligne du plan nomme `delegation.model`, la valeur poussée et sa source."""
    lignes = cles_hermes.lignes_poussees(cles_hermes.poussees(_reglages(), "forge"), {})
    trouvees = [x for x in lignes if CLE in x and SOLDAT_A in x and SOURCE in x]
    assert len(trouvees) == 1, lignes


def test_h6_2_le_releve_neuf_compare_la_cle():
    """H6-2 : `delegation.model` est une clé que la relève peut pousser, et une clé relevée ;
    `delegation.provider` ne l'est pas."""
    assert CLE in releve_neuf.cles_poussees_possibles()
    assert releve_neuf.cle_relevee(CLE) is True
    assert "delegation.provider" not in releve_neuf.cles_poussees_possibles()


def test_h6_2_la_cle_d_empire_yaml_se_lit_en_litteral():
    """H6-2, R39 : `modeles.soldats` se lit par son nom pointé entier, en littéral hors des
    docstrings, dans le code du harnais (la règle de lecture de `test_h3_releve_r39.py`)."""
    assert lue_par_un_litteral(SOURCE) is True


def test_h6_2_la_doc_dit_la_poussee():
    """H6-2 : docs/releve.md, puce des clés d'empire.yaml (A7-10), porte la phrase de la
    spécification, mot pour mot (blancs normalisés)."""
    texte = " ".join(DOC.read_text(encoding="utf-8").split())
    assert PHRASE_DOC in texte

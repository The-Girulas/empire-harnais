"""V2-1 · les clés réglables, chacune à deux valeurs (R39) : critère V21-17.

Spécification : [source privée] (campagne).
Chaque essai joue le même cas avec deux valeurs de la clé, par l'API (`verifier_sortie` avec
des réglages en dictionnaire, fusionnés sur les défauts du module) : aucun ne dépend du schéma.
"""

from __future__ import annotations

from empire_harnais.patron.controle_etape import verifier_sortie
from empire_harnais.patron.reglages import defauts

from .test_v2_1_blocs import REGLAGES_V21, c, complete, nomme


def _avec(**patron) -> dict:
    return {**c(REGLAGES_V21), "patron": patron}


def _verifier(n: int, sortie: dict, dossier, reglages: dict) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages, base=dossier)


def test_v21_17_les_defauts_du_module():
    patron = defauts()["patron"]
    assert patron["fin"] == {
        "etapes": [9, 12],
        "niveaux": ["quete", "operation", "campagne"],
    }
    assert patron["questions_manquantes_portes"] == ["P2"]


def test_v21_17_fin_etapes_deux_valeurs(sorties, dossier):
    s = complete(12, sorties)
    del s["passation"]
    refuse = _verifier(12, s, dossier, _avec(fin={"etapes": [9, 12]}))
    accepte = _verifier(12, s, dossier, _avec(fin={"etapes": [9]}))
    assert "champ absent : passation" in refuse, refuse
    assert not nomme(accepte, "passation"), accepte


def test_v21_17_fin_niveaux_deux_valeurs(sorties, dossier):
    s = complete(9, sorties, niveau="quete")
    del s["passation"]
    del s["estimation"]
    refuse = _verifier(9, s, dossier, c(REGLAGES_V21))
    accepte = _verifier(
        9, s, dossier, _avec(fin={"niveaux": ["operation", "campagne"]})
    )
    assert "champ absent : passation" in refuse, refuse
    assert "champ absent : estimation" in refuse, refuse
    assert not nomme(accepte, "passation"), accepte
    assert not nomme(accepte, "estimation"), accepte


def test_v21_17_eclair_n_exige_rien_par_defaut(sorties, dossier):
    s = complete(9, sorties, niveau="eclair")
    del s["passation"]
    del s["estimation"]
    manques = _verifier(9, s, dossier, c(REGLAGES_V21))
    assert not nomme(manques, "passation"), manques
    assert not nomme(manques, "estimation"), manques


def test_v21_17_questions_manquantes_portes_deux_valeurs(sorties, dossier):
    s = complete(4, sorties)
    del s["questions_manquantes"]
    refuse = _verifier(4, s, dossier, _avec(questions_manquantes_portes=["P2"]))
    accepte = _verifier(4, s, dossier, _avec(questions_manquantes_portes=[]))
    assert nomme(refuse, "champ absent : questions_manquantes"), refuse
    assert not nomme(accepte, "questions_manquantes"), accepte


def test_v21_17_profils_controleur_deux_valeurs(sorties, dossier):
    s = complete(4, sorties)  # par : controleur
    accepte = _verifier(4, s, dossier, c(REGLAGES_V21))
    autre = {**c(REGLAGES_V21), "profils": {"controleur": "autre"}}
    refuse = _verifier(4, s, dossier, autre)
    assert accepte == [], accepte
    assert nomme(refuse, "questions_manquantes.par"), refuse


def test_v21_17_profils_orchestrateur_deux_valeurs(sorties, dossier):
    s = c(sorties[10])  # verificateur : controleur
    egal = {**c(REGLAGES_V21), "profils": {"orchestrateur": "controleur"}}
    different = {**c(REGLAGES_V21), "profils": {"orchestrateur": "orchestrateur"}}
    refuse = _verifier(10, s, dossier, egal)
    accepte = _verifier(10, s, dossier, different)
    assert nomme(refuse, "verificateur"), refuse
    assert accepte == [], accepte

"""V2-6 : le gabarit de compaction et la relecture après compaction (EX-240).

Critères V26-7 et V26-8 de [source privée]. Faits
F1 (la compaction native et son index d'ancres) et F2 (le crochet `post_compaction`). Le montage
est celui de L1 (`tests/carnet/conftest.py`).
"""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from .conftest import (
    CARTE,
    PREUVE_RELATIVE,
    PROCHAINE,
    TS,
    charger,
    lignes_du_flux,
    reglages_pour,
)

PREMIERE = "Après compaction : relis la carte {carte} (kanban_show) et le carnet {chemin} avant toute action."


def charger_v26(nom: str):
    """Un module de V2-6 ; un échec nommé s'il n'existe pas encore."""
    import importlib

    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        pytest.fail(f"module absent : {e.name} (V2-6 n'est pas encore construit)")


@pytest.fixture
def K():
    return charger_v26("empire_harnais.carnet.compaction")


def enrichi(carnet: dict, dossier) -> tuple[dict, str]:
    """Le carnet complet de L1, avec une URL, un sha256 et deux chaînes d'erreur."""
    c = copy.deepcopy(carnet)
    sha = hashlib.sha256((dossier / PREUVE_RELATIVE).read_bytes()).hexdigest()
    c["resultats"].append(
        {
            "ts": TS,
            "texte": "Le rapport est publié",
            "preuve": {"nature": "url", "url": "https://exemple.org/rapport"},
        }
    )
    c["faits"].append(
        {
            "id": "f3",
            "enonce": "La sortie est celle du commit vert",
            "marque": "verifie",
            "preuve": {"nature": "fichier", "chemin": PREUVE_RELATIVE, "sha256": sha},
        }
    )
    c["surprises"].append(
        {"ts": TS, "texte": "Le parseur lève ValueError: liste vide attendue."}
    )
    c["surprises"].append(
        {"ts": TS, "texte": "Encore ValueError: liste vide attendue."}
    )
    c["progression"].append(
        {"ts": TS, "texte": "Traceback (most recent call last) au lancement"}
    )
    c["decisions"].append(
        {
            "ts": TS,
            "decision": "Lire le fichier vide comme une liste vide",
            "raison": "Le contrat le dit",
        }
    )
    return c, sha


# ---------------------------------------------------------------- V26-7, l'index


def test_v26_7_l_index_et_l_ordre_de_ses_cles(K, carnet, dossier):
    c, sha = enrichi(carnet, dossier)
    index = K.index(c)
    assert list(index) == [
        "carte",
        "prochaines_etapes",
        "decisions",
        "artefacts",
        "identifiants",
        "erreurs",
    ]
    assert index["carte"] == CARTE
    assert index["prochaines_etapes"] == [PROCHAINE]
    assert index["decisions"] == [
        "Garder un seul objet JSON par carte",
        "Lire le fichier vide comme une liste vide",
    ]
    assert index["artefacts"] == [PREUVE_RELATIVE, "https://exemple.org/rapport"]
    assert index["identifiants"] == ["f1", "f2", "f3", sha]
    assert index["erreurs"] == [
        "ValueError: liste vide attendue",
        "Traceback (most recent call last) au lancement",
    ]


def test_v26_7_le_rappel_ses_deux_premieres_lignes_et_ses_sections(K, carnet, dossier):
    c, sha = enrichi(carnet, dossier)
    chemin = dossier / f"{CARTE}.json"
    texte = K.rappel(c, chemin=chemin)
    lignes = texte.splitlines()
    assert lignes[0] == PREMIERE.format(carte=CARTE, chemin=chemin)
    assert lignes[1] == f"Prochaine action : {PROCHAINE}"
    for titre in ("Décisions :", "Artefacts :", "Identifiants :", "Erreurs :"):
        assert titre in lignes
    assert lignes.index("Décisions :") < lignes.index("Artefacts :")
    assert lignes.index("Artefacts :") < lignes.index("Identifiants :")
    assert lignes.index("Identifiants :") < lignes.index("Erreurs :")
    assert "- Garder un seul objet JSON par carte" in lignes
    assert f"- {sha}" in lignes
    assert "- ValueError: liste vide attendue" in lignes
    assert len(texte) <= 2000


def test_v26_7_une_liste_vide_n_a_pas_de_section(K, carnet, dossier):
    texte = K.rappel(carnet, chemin=dossier / "x.json")
    assert "Erreurs :" not in texte.splitlines()


def test_v26_7_le_rappel_tient_dans_sa_borne_a_deux_valeurs(K, carnet, dossier):
    c = copy.deepcopy(carnet)
    c["decisions"] = [
        {
            "ts": TS,
            "decision": f"Décision numéro {i} sur le découpage",
            "raison": "essai",
        }
        for i in range(300)
    ]
    chemin = dossier / f"{CARTE}.json"
    court = K.rappel(c, chemin=chemin)
    lignes = court.splitlines()
    assert len(court) <= 2000
    assert lignes[0] == PREMIERE.format(carte=CARTE, chemin=chemin)
    assert lignes[1] == f"Prochaine action : {PROCHAINE}"
    assert lignes[-1] == f"(index tronqué : voir le carnet {chemin})"
    assert "- Décision numéro 0 sur le découpage" in lignes
    long = K.rappel(c, chemin=chemin, reglages={"carnet": {"rappel_max": 100000}})
    assert "- Décision numéro 299 sur le découpage" in long.splitlines()
    assert "index tronqué" not in long


@pytest.mark.parametrize("valeur", [100, "2000", True, 0])
def test_v26_7_une_borne_hors_forme_est_refusee(K, carnet, dossier, valeur):
    from empire_harnais.config import ReglagesInvalides

    with pytest.raises(ReglagesInvalides) as refus:
        K.rappel(
            carnet,
            chemin=dossier / "x.json",
            reglages={"carnet": {"rappel_max": valeur}},
        )
    assert "carnet.rappel_max" in str(refus.value)


def test_v26_7_sans_prochaine_action_ou_sans_carte_refuse(K, carnet, dossier):
    C = charger()
    sans = copy.deepcopy(carnet)
    del sans["statut"]["prochaine_action"]
    with pytest.raises(C.CarnetRefuse):
        K.rappel(sans, chemin=dossier / "x.json")
    sans_carte = copy.deepcopy(carnet)
    del sans_carte["carte"]
    with pytest.raises(C.CarnetRefuse):
        K.rappel(sans_carte, chemin=dossier / "x.json")


# ---------------------------------------------------------------- V26-8, la relecture


@pytest.fixture
def pose(carnet, dossier, tmp_path):
    """Le carnet posé à son chemin, et les réglages qui y mènent."""
    reglages = reglages_pour(tmp_path)
    chemin = charger().chemin_carnet(CARTE, reglages)
    chemin.write_text(json.dumps(carnet, ensure_ascii=False), encoding="utf-8")
    return carnet, chemin, reglages


def test_v26_8_apres_une_compaction_le_rappel_une_fois(K, pose):
    carnet, chemin, reglages = pose
    r = K.Relecture(reglages)
    assert r.suffixe("s_1") is None
    r.compactee("s_1", CARTE, kind="summarize", before_tokens=120000)
    assert r.suffixe("s_1") == K.rappel(carnet, chemin=chemin, reglages=reglages)
    assert r.suffixe("s_1") is None
    assert r.suffixe("s_2") is None


@pytest.mark.parametrize("kind", ["summarize", "micro_summarize", "provider_native"])
def test_v26_8_les_sortes_qui_marquent(K, pose, kind):
    _, _, reglages = pose
    r = K.Relecture(reglages)
    r.compactee("s_1", CARTE, kind=kind)
    assert r.suffixe(
        "s_1",
    ).startswith("Après compaction :")


def test_v26_8_l_elagage_des_outils_ne_marque_pas(K, pose):
    _, _, reglages = pose
    r = K.Relecture(reglages)
    r.compactee("s_1", CARTE, kind="prune_tool_results")
    assert r.suffixe("s_1") is None


def test_v26_8_deux_compactions_un_rappel(K, pose):
    _, _, reglages = pose
    r = K.Relecture(reglages)
    r.compactee("s_1", CARTE, kind="summarize")
    r.compactee("s_1", CARTE, kind="summarize")
    assert r.suffixe("s_1") is not None and r.suffixe("s_1") is None
    r.compactee("s_1", CARTE, kind="summarize")
    assert r.suffixe("s_1") is not None


def test_v26_8_un_carnet_absent_donne_un_rappel_minimal(K, tmp_path):
    reglages = reglages_pour(tmp_path)
    chemin = charger().chemin_carnet("t_sans", reglages)
    r = K.Relecture(reglages)
    r.compactee("s_1", "t_sans", kind="summarize")
    texte = r.suffixe("s_1")
    assert texte.startswith("Après compaction :")
    assert "t_sans" in texte and str(chemin) in texte


def test_v26_8_un_carnet_illisible_donne_un_rappel_minimal(K, pose):
    _, chemin, reglages = pose
    chemin.write_text("{pas du json", encoding="utf-8")
    r = K.Relecture(reglages)
    r.compactee("s_1", CARTE, kind="summarize")
    texte = r.suffixe("s_1")
    assert texte.startswith("Après compaction :") and CARTE in texte


@pytest.mark.parametrize(
    "session,carte", [("s 1", CARTE), ("s_1", "../x"), ("s_1", None)]
)
def test_v26_8_hors_forme_rien_et_jamais_d_exception(K, pose, session, carte):
    _, _, reglages = pose
    r = K.Relecture(reglages)
    r.compactee(session, carte, kind="summarize")
    assert r.suffixe(session) is None


def test_v26_8_la_ligne_du_flux(K, pose):
    _, _, reglages = pose
    r = K.Relecture(reglages)
    r.compactee("s_1", CARTE, kind="summarize", before_tokens=120000)
    r.compactee("s_1", CARTE, kind="prune_tool_results")
    lignes = lignes_du_flux(reglages)
    assert [{k: v for k, v in x.items() if k != "ts"} for x in lignes] == [
        {
            "type": "compaction",
            "source": "carnet",
            "carte": CARTE,
            "statut": "summarize",
            "tokens_entree": 120000,
        },
        {
            "type": "compaction",
            "source": "carnet",
            "carte": CARTE,
            "statut": "prune_tool_results",
        },
    ]


def test_v26_8_sans_reglages_ou_flux_coupe_aucune_ligne(K, pose, tmp_path):
    _, _, reglages = pose
    coupe = copy.deepcopy(reglages)
    coupe["carnet"] = {"flux": False}
    K.Relecture(coupe).compactee("s_1", CARTE, kind="summarize")
    K.Relecture().compactee("s_2", CARTE, kind="summarize")
    assert lignes_du_flux(reglages) == []


def test_v26_8_une_panne_du_flux_ne_leve_pas(K, pose, tmp_path):
    carnet, chemin, reglages = pose
    panne = copy.deepcopy(reglages)
    panne["chemins"]["flux"] = str(tmp_path / "absent" / "encore" / "Flux")
    r = K.Relecture(panne)
    r.compactee("s_1", CARTE, kind="summarize")
    assert r.suffixe("s_1") is not None

"""V2-6 : le branchement au suivi, les réglages, le code propre.

Critères V26-19, V26-20 et V26-21 de [source privée].
`suivi.suivre` est appelé tel que la routine de production l'appelle ; l'exécutant est une
doublure : aucune commande Hermes ne part.
"""

from __future__ import annotations

import ast
import calendar
import hashlib
import json
import re
import time

import pytest

from empire_harnais import config

from .conftest import HARNAIS
from .test_v2_6_montage import (
    Doublure,
    avec,
    charger,
    compactions,
    interdit,
    poser_statut,
    refus_porte,
)

ROUTINES = HARNAIS / "src" / "empire_harnais" / "routines"
CARNET = HARNAIS / "src" / "empire_harnais" / "carnet"
NEUFS = [
    ROUTINES / "contexte.py",
    ROUTINES / "arrets.py",
    ROUTINES / "relance.py",
    ROUTINES / "cartes_datees.py",
    ROUTINES / "remontees.py",
    ROUTINES / "coordination.py",
    CARNET / "compaction.py",
    CARNET / "fumee.py",
    CARNET / "recette.py",
]
SHA_ENLISEMENT = "57c50e75ab296a8791eeb931e3ebe458cce681cc01609ba7345bfb48d400ce62"
GENERAUX = {"generaux": {"veilleur": {}, "scribe": {}}}


def boite_de(routines, scene, source=None):
    return [
        a for a in routines.boite(scene.etat) if source is None or a["source"] == source
    ]


def memoire_de(scene) -> dict:
    return json.loads((scene.etat / "memoire.json").read_text(encoding="utf-8"))


def sortes(alertes) -> list[tuple[str, str]]:
    return [(a.get("sorte"), a["niveau"]) for a in alertes]


# ---------------------------------------------------------------- V26-19, sans actes


def test_v26_19_l_alerte_d_un_general_part_par_le_suivi_une_fois(routines, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="veilleur")
    t.evenement(
        "t_a",
        "blocked",
        {"reason": "[N2] besoin d'une décision", "kind": "needs_input"},
    )
    poser_statut(t, "t_a", "blocked")
    routines.suivre(scene.reglages, scene.etat, executer=interdit)
    routines.suivre(scene.reglages, scene.etat, executer=interdit)
    portees = [
        a for a in routines.boite(scene.etat) if a.get("sorte") == "alerte_general"
    ]
    assert [(a["niveau"], a["carte"], a["source"]) for a in portees] == [
        ("N2", "t_a", "amadeus_suivi")
    ]
    assert memoire_de(scene)["suivi"]["remontees"] == {"default:t_a": "N2"}


def test_v26_19_une_carte_garee_part_par_le_suivi_une_fois(routines, scene):
    t = scene.tableau()
    t.carte("t_g", statut="scheduled")
    routines.suivre(scene.reglages, scene.etat, executer=interdit)
    routines.suivre(scene.reglages, scene.etat, executer=interdit)
    garees = [a for a in routines.boite(scene.etat) if a.get("sorte") == "garee"]
    assert [(a["niveau"], a["carte"]) for a in garees] == [("N3", "t_g")]


def test_v26_19_les_coordinations_comptees_par_le_suivi(routines, scene):
    t = scene.tableau()
    for i in range(3):
        t.carte(f"t_{i}", cree_par="veilleur", assigne="scribe")
    reg = avec(scene, {**GENERAUX, "suivi": {"coordination_min": 2}})
    routines.suivre(reg, scene.etat, executer=interdit)
    routines.suivre(reg, scene.etat, executer=interdit)
    coord = [a for a in routines.boite(scene.etat) if a.get("sorte") == "coordination"]
    assert [(a["niveau"], a.get("carte")) for a in coord] == [("N4", None)]
    m = memoire_de(scene)["suivi"]["coordination"]
    assert m["paires"] == {"veilleur>scribe": 3}


def test_v26_19_sans_actes_aucune_commande(routines, scene):
    t = scene.tableau()
    t.carte("t_ctx", statut="running")
    compactions(scene, "t_ctx", 5)
    t.carte("t_ref", statut="blocked")
    refus_porte(scene, "t_ref", "P6")
    reg = avec(
        scene,
        {
            "suivi": {
                "cartes_datees": [
                    {
                        "nom": "revue",
                        "board": "default",
                        "titre": "Revue",
                        "corps": "But : relire.",
                        "assigne": None,
                        "heure": "09:00",
                    }
                ]
            }
        },
    )
    routines.suivre(reg, scene.etat, maintenant=1.0, executer=interdit)
    routines.suivre(reg, scene.etat, maintenant=10.0 * 86400, executer=interdit)
    sources = {a["source"] for a in routines.boite(scene.etat)}
    assert not sources & {"empire_contexte", "empire_relance", "empire_cartes_datees"}
    suivi = memoire_de(scene)["suivi"]
    assert suivi["coordination"] == {"paires": {}, "par_general": {}}
    assert suivi["remontees"] == {}
    assert not {"contexte", "relance", "cartes_datees"} & set(suivi)


# ---------------------------------------------------------------- V26-19, avec actes


def test_v26_19_la_releve_de_contexte_par_le_suivi(routines, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="veilleur")
    compactions(scene, "t_a", 2)
    d = Doublure()
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=d)
    assert d.verbes() == ["create", "block"]
    (alerte,) = boite_de(routines, scene, "empire_contexte")
    assert alerte["sorte"] == "releve_contexte" and alerte["niveau"] == "N3"
    suivi = memoire_de(scene)["suivi"]
    assert "contexte-releve:default:t_a" in suivi["contexte"]["faits"]
    assert "enlisement-releve:default:t_a" in suivi["enlisement"]["faits"]
    assert suivi["enlisement"]["releves"]["default:t_neuve1"] == "t_a"


def test_v26_19_une_releve_par_carte_quel_que_soit_son_motif(routines, scene):
    """Deux corrections ratées et deux compactions au même passage : une seule carte neuve."""
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="veilleur")
    for _ in range(2):
        t.evenement("t_a", "changes_requested", {"reason": "essai"})
    compactions(scene, "t_a", 2)
    d = Doublure()
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=d)
    assert d.verbes().count("create") == 1
    assert boite_de(routines, scene, "empire_contexte") == []
    suivi = memoire_de(scene)["suivi"]
    assert "contexte" in suivi, "contexte.agir a tourné"
    assert "contexte-releve:default:t_a" not in suivi["contexte"].get("faits", [])


def test_v26_19_apres_la_releve_de_contexte_l_enlisement_ne_releve_plus(
    routines, scene
):
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="veilleur")
    compactions(scene, "t_a", 2)
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=Doublure())
    for _ in range(2):
        t.evenement("t_a", "changes_requested", {"reason": "essai"})
    d = Doublure()
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=d)
    assert "create" not in d.verbes()


def test_v26_19_la_relance_par_le_suivi(routines, scene):
    t = scene.tableau()
    t.carte("t_r", statut="blocked")
    refus_porte(scene, "t_r", "P6")
    d = Doublure()
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=d)
    assert d.verbes() == ["unblock"]
    assert sortes(boite_de(routines, scene, "empire_relance")) == [("relance", "N3")]
    assert "default:t_r" in memoire_de(scene)["suivi"]["relance"]["faites"]


def test_v26_19_une_alerte_de_general_n_est_jamais_relancee(routines, scene):
    t = scene.tableau()
    t.carte("t_r", statut="running", assigne="veilleur")
    t.evenement(
        "t_r", "blocked", {"reason": "[N1] arrêt demandé", "kind": "needs_input"}
    )
    poser_statut(t, "t_r", "blocked")
    refus_porte(scene, "t_r", "P6")
    d = Doublure()
    routines.suivre(scene.reglages, scene.etat, actes=True, executer=d)
    assert "unblock" not in d.verbes()
    assert boite_de(routines, scene, "empire_relance") == []
    portees = [a for a in routines.boite(scene.etat) if a.get("sorte") == "alerte_general"]
    assert [(a["niveau"], a["carte"]) for a in portees] == [("N1", "t_r")]
    assert "relance" in memoire_de(scene)["suivi"], "relance.agir a tourné"


@pytest.fixture
def en_utc(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_v26_19_la_carte_datee_par_le_suivi(routines, scene, en_utc):
    entree = {
        "nom": "revue",
        "board": "default",
        "titre": "Revue",
        "corps": "But : relire.",
        "assigne": None,
        "heure": "09:00",
    }
    reg = avec(scene, {"suivi": {"cartes_datees": [entree]}})
    avant = float(calendar.timegm((2026, 11, 20, 8, 0, 0)))
    apres = float(calendar.timegm((2026, 11, 20, 9, 5, 0)))
    routines.suivre(reg, scene.etat, maintenant=avant, actes=True, executer=interdit)
    d = Doublure()
    routines.suivre(reg, scene.etat, maintenant=apres, actes=True, executer=d)
    assert d.verbes() == ["create"]
    cle = d.appels[0][d.appels[0].index("--idempotency-key") + 1]
    assert cle == "carte-datee:revue:2026-11-20T09:00+00:00"
    assert sortes(boite_de(routines, scene, "empire_cartes_datees")) == [
        ("carte_datee", "N5")
    ]


# ---------------------------------------------------------------- V26-20, les réglages


def test_v26_20_le_chargeur_du_harnais_reste_valide():
    resultat = config.charger_detail(HARNAIS / "empire.yaml")
    assert resultat.erreurs == [], resultat.erreurs[:3]


@pytest.mark.parametrize(
    "dessus,cle",
    [
        ({"long_cours": {"contexte": {"compactions_avant_releve": 0}}}, "long_cours.contexte.compactions_avant_releve"),
        ({"long_cours": {"contexte": {"compactions_avant_releve": "2"}}}, "long_cours.contexte.compactions_avant_releve"),
        ({"long_cours": {"contexte": {"alerte_tokens": 0}}}, "long_cours.contexte.alerte_tokens"),
        ({"long_cours": {"contexte": {"alerte_tokens": True}}}, "long_cours.contexte.alerte_tokens"),
    ],
)  # fmt: skip
def test_v26_20_une_cle_du_contexte_hors_forme_est_refusee(scene, dessus, cle):
    from empire_harnais.config import ReglagesInvalides

    from .test_v2_6_montage import lus_de

    ctx = charger("empire_harnais.routines.contexte")
    t = scene.tableau()
    t.carte("t_a", statut="running")
    reg = avec(scene, dessus)
    with pytest.raises(ReglagesInvalides) as refus:
        ctx.agir(reg, lus_de(reg), {}, executer=interdit)
    assert cle in str(refus.value)


@pytest.mark.parametrize("valeur", [0, "3", True])
def test_v26_20_la_boucle_de_blocage_hors_forme_est_refusee(scene, valeur):
    from empire_harnais.config import ReglagesInvalides

    arr = charger("empire_harnais.routines.arrets")
    reg = avec(scene, {"hermes": {"constats": {"boucle_blocage": valeur}}})
    with pytest.raises(ReglagesInvalides) as refus:
        arr.conflits(reg)
    assert "hermes.constats.boucle_blocage" in str(refus.value)


# ---------------------------------------------------------------- V26-21, le code propre


@pytest.mark.parametrize("fichier", NEUFS, ids=lambda p: p.name)
def test_v26_21_un_fichier_neuf_propre_et_agnostique(fichier):
    assert fichier.is_file(), f"{fichier} absent"
    texte = fichier.read_text(encoding="utf-8")
    assert chr(0x2014) not in texte and chr(0x2013) not in texte, "tiret cadratin ou demi-cadratin"
    for nom in ("dupont", "amadeus", "juriste", "chasseur"):
        assert not re.search(nom, texte, re.IGNORECASE), f"{fichier.name} nomme {nom}"
    assert "/Users/" not in texte
    assert len(texte.splitlines()) <= 400
    arbre = ast.parse(texte)
    importes = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            importes |= {a.name.split(".")[0] for a in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            importes.add(noeud.module.split(".")[0])
    assert not importes & {"socket", "urllib", "http", "requests", "httpx"}


def test_v26_21_l_enlisement_de_l3_reste_tel_quel():
    octets = (ROUTINES / "enlisement.py").read_bytes()
    assert hashlib.sha256(octets).hexdigest() == SHA_ENLISEMENT


def test_v26_21_aucun_defauts_yaml_neuf():
    assert not (ROUTINES / "defauts.yaml").exists()
    assert not (CARNET / "defauts.yaml").exists()

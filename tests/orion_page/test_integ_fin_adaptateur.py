"""L'adaptateur d'orion (intégration de la fin, vague 1) : la page d'A2 lit l'instantané d'A1.

La page (`plugins/orion/desktop/plugin.js`, `instantaneValide`) n'accepte qu'un document qui a
`sections`. L'instantané que sert A1 par `GET /instantane` (`orion.api.instantane`) se juge
ici dans l'hôte simulé d'A2, sur une scène réelle d'A1 : flux, board, catalogues, registre
personnel. Rien n'est inventé : chaque chiffre affiché vient de l'instantané d'A1.
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import Any

import pytest

from orion import montage_fin_a1 as A1
from empire_harnais.orion import api
from empire_harnais.orion import sources as A1_sources

from .conftest import (
    MAINTENANT,
    attr,
    bandeaux,
    chiffres,
    chiffres_attendus,
    fraicheur,
    racine,
    rendre,
    resoudre,
    texte,
    widget,
)

PRINCIPAL = "Octavia"
SENTINELLE = "SENTINELLE-INTEG"
PAGE = {"largeur_min": 280, "colonnes_max": 3, "perimee_apres_s": 1200}


def _ts(minutes_avant: float) -> str:
    return (MAINTENANT - timedelta(minutes=minutes_avant)).isoformat()


def scene(tmp_path) -> dict[str, Any]:
    """Une scène d'A1 entière ; rend les réglages."""
    jour = MAINTENANT.astimezone().date()
    A1.ecrire_flux(
        tmp_path,
        jour,
        [
            {"type": "appel_modele", "ts": _ts(30), "profil": "poste",
             "tokens_entree": 1200, "tokens_sortie": 340, "cout_usd": 0.5},
            {"type": "appel_modele", "ts": _ts(20), "profil": "poste",
             "tokens_entree": 800, "tokens_sortie": 60, "cout_usd": 0.25},
            {"type": "appel_modele", "ts": _ts(10), "profil": "juriste",
             "tokens_entree": 4000, "tokens_sortie": 900, "cout_usd": 1.75},
            {"type": "porte", "ts": _ts(9), "board": "default", "carte": "t_run",
             "porte": "socle"},
            {"type": "verdict", "statut": "accepte", "ts": _ts(8)},
            {"type": "verdict", "statut": "refuse", "ts": _ts(7)},
        ],
    )  # fmt: skip
    db = A1.board(tmp_path)
    A1.carte(db, "t_run", statut="running", assigne="poste", titre="Relever le courrier",
             projet="proj-a")  # fmt: skip
    A1.carte(db, "t_att", statut="blocked", assigne="juriste", titre="Choisir la date",
             genre_blocage="needs_input")  # fmt: skip
    A1.carte(db, "t_tri", statut="triage", assigne=None, titre="Trier la demande")
    A1.carte(db, "t_fin", statut="done", assigne="poste", titre="Carte close")
    A1.evenement_carte(db, "t_run", "created", A1.epoque(5))
    A1.ecrire_json(A1.lieu_pulse(tmp_path), A1.catalogue_pulse(_ts(60)))
    A1.ecrire_json(A1.lieu_armurerie(tmp_path), A1.catalogue_armurerie())
    A1.registre_personnel(
        tmp_path, [{"cas": SENTINELLE + "-CAS"}, {"cas": SENTINELLE + "-AUTRE"}]
    )
    return A1.reglages(tmp_path, {"page": PAGE}, principal={"titre": PRINCIPAL})


@pytest.fixture
def document(tmp_path, monkeypatch) -> dict[str, Any]:
    """Le document de `GET /instantane`, tel qu'A1 le sert, l'heure de l'essai figée."""
    reg = scene(tmp_path)
    vrai = A1_sources.instantane

    def a_l_heure(reglages, maintenant=None):
        return vrai(reglages, maintenant=MAINTENANT)

    monkeypatch.setattr(A1_sources, "instantane", a_l_heure)
    monkeypatch.setattr(api, "reglages", lambda chemin=None: reg)
    return json.loads(json.dumps(api.instantane()))


def test_integ_fin_l_instantane_d_a1_a_la_forme_de_la_page(document):
    for cle in ("version", "genere_a", "principal", "page", "sources", "sections"):
        assert cle in document, cle
    assert document["version"] == 1
    assert document["principal"] == PRINCIPAL
    assert document["page"] == PAGE, "orion.page est recopiée"
    assert set(document["sections"]) == {
        "effet", "attente", "quetes", "cartes", "travail", "pulse", "armurerie",
        "personnel",
    }  # fmt: skip
    for nom, section in document["sections"].items():
        assert section["sources"], nom
        for cle in section["sources"]:
            src = document["sources"][cle]
            assert src["statut"] in ("ok", "perimee", "coupee"), (nom, cle)
            for champ in ("libelle", "lu_a", "erreur"):
                assert champ in src, (nom, cle, champ)


def test_integ_fin_la_page_affiche_l_instantane_d_a1(document):
    vue = rendre(document, 1440)["captures"]["vue"]
    racine(vue)
    assert not [attr(b, "data-bandeau") for b in bandeaux(vue)], (
        "aucune source coupée, l'instantané joignable : aucun bandeau"
    )
    for ident in ("attente", "cartes", "travail", "pulse", "armurerie", "personnel"):
        assert attr(fraicheur(widget(vue, ident)), "data-fraicheur") != "coupee", ident
    assert attr(racine(vue), "data-colonnes") in (3, "3"), "orion.page est lue"
    attente = texte(widget(vue, "attente"))
    assert PRINCIPAL in attente
    assert "Choisir la date" in attente and "Trier la demande" in attente
    cartes = texte(widget(vue, "cartes"))
    assert "Relever le courrier" in cartes and "socle" in cartes
    travail = texte(widget(vue, "travail"))
    assert "poste" in travail and "juriste" in travail


def test_integ_fin_chaque_chiffre_affiche_vient_de_l_instantane(document):
    vue = rendre(document, 1440)["captures"]["vue"]
    vus = chiffres(vue["arbre"])
    chemins = {attr(n, "data-chiffre") for n in vus}
    for attendu in (
        "attente.total", "cartes.total", "travail.total.tokens_entree",
        "travail.total.cout_usd", "travail.agents.0.tokens_entree", "pulse.routines",
        "armurerie.outils", "armurerie.skills", "personnel.compte",
    ):  # fmt: skip
        assert attendu in chemins, attendu
    for n in vus:
        chemin = attr(n, "data-chiffre")
        valeur = resoudre(document, chemin)
        assert re.sub(r"\D", "", texte(n)) == chiffres_attendus(valeur, chemin), chemin
    assert resoudre(document, "travail.total.tokens_entree") == 6000
    assert resoudre(document, "travail.total.cout_usd") == 2.5
    assert resoudre(document, "attente.total") == 2
    assert resoudre(document, "armurerie.outils") == 4
    assert resoudre(document, "armurerie.skills") == 7
    assert resoudre(document, "pulse.routines") == 7
    assert resoudre(document, "personnel.compte") == 2


def test_integ_fin_le_registre_personnel_reste_un_compte(document):
    sortie = rendre(document, 1024)
    assert SENTINELLE not in json.dumps(document, ensure_ascii=False)
    assert SENTINELLE not in json.dumps(sortie, ensure_ascii=False)
    assert document["sections"]["personnel"]["donnees"] == {"compte": 2}


def test_integ_fin_une_source_coupee_d_a1_donne_son_bandeau(tmp_path, monkeypatch):
    reg = scene(tmp_path)
    A1.lieu_pulse(tmp_path).unlink()
    vrai = A1_sources.instantane
    monkeypatch.setattr(
        A1_sources,
        "instantane",
        lambda r, maintenant=None: vrai(r, maintenant=MAINTENANT),
    )
    monkeypatch.setattr(api, "reglages", lambda chemin=None: reg)
    document = json.loads(json.dumps(api.instantane()))
    vue = rendre(document, 1280)["captures"]["vue"]
    assert [attr(b, "data-bandeau") for b in bandeaux(vue)] == ["pulse"]
    assert attr(fraicheur(widget(vue, "pulse")), "data-fraicheur") == "coupee"
    assert attr(fraicheur(widget(vue, "armurerie")), "data-fraicheur") != "coupee"

"""V20-9 : l'adaptateur remplit la page d'A2 depuis l'instantané complet (R51, R53).

Spécification : `[source privée]` de la campagne. La scène est celle des tests
de V2-0 (`tests/orion/test_v2_0_montage.py`), datée de l'heure de l'hôte simulé d'A2. Le
document est `page.document`, rendu dans l'hôte simulé d'A2 sans rien changer à ses tests.
"""

from __future__ import annotations

import json
import re
from typing import Any

from orion import test_v2_0_montage as V
from empire_harnais.orion import page

from .conftest import (
    MAINTENANT,
    attr,
    bandeaux,
    chiffres,
    chiffres_attendus,
    fraicheur,
    noeuds,
    rendre,
    resoudre,
    texte,
    widget,
)

PRINCIPAL = "Octavia"


def scene(tmp_path, monkeypatch, complet: bool = True) -> dict[str, Any]:
    return V.scene(
        tmp_path,
        monkeypatch,
        base=MAINTENANT,
        orion={"complet": complet},
        principal={"titre": PRINCIPAL},
    )


def document(reg: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(page.document(reg, maintenant=MAINTENANT)))


def test_v20_9_faux_le_document_d_a2_inchange(tmp_path, monkeypatch):
    doc = document(scene(tmp_path, monkeypatch, complet=False))
    s = doc["sections"]
    assert s["quetes"]["donnees"] is None
    assert s["effet"]["sources"] == ["flux"]
    assert s["effet"]["donnees"]["parcours_verifies"] is None
    assert s["pulse"]["sources"] == ["pulse"]
    assert s["pulse"]["donnees"] == {"routines": 7, "actives": None, "en_echec": None}
    for cle in V.NEUVES:
        assert cle not in doc["sources"], cle


def test_v20_9_les_sections_completes(tmp_path, monkeypatch):
    doc = document(scene(tmp_path, monkeypatch))
    s = doc["sections"]
    assert s["effet"]["sources"] == ["flux", "effet"]
    assert s["effet"]["donnees"] == {
        "parcours_verifies": 2, "verdicts": 2, "elements_verifies": 2,
        "cout_par_element_usd": 1.25, "burnup": V.EFFET["burnup"],
    }  # fmt: skip
    attente = V.par_id(s["attente"]["donnees"]["elements"])
    assert attente["t_att"]["limite"] == V.ECHEANCE
    assert s["quetes"]["sources"] == ["tableau:default", "projets"]
    assert s["quetes"]["donnees"] == {"elements": [
        {"id": "q1", "nature": "quete", "titre": "Quête du courrier",
         "cartes_ouvertes": 2, "cartes_finies": 1},
        {"id": "k1", "nature": "campagne", "titre": "Campagne de printemps",
         "cartes_ouvertes": 0, "cartes_finies": 1},
        {"id": "proj-a", "nature": "projet", "titre": "Le projet A",
         "cartes_ouvertes": 1, "cartes_finies": 1},
        {"id": "proj-b", "nature": "projet", "titre": "Le projet B",
         "cartes_ouvertes": 1, "cartes_finies": 0},
        {"id": "sans-entete", "nature": "projet", "titre": "sans-entete",
         "cartes_ouvertes": 0, "cartes_finies": 0},
    ]}  # fmt: skip
    cartes = V.par_id(s["cartes"]["donnees"]["elements"])
    assert cartes["t_p4"]["porte"] == {"nom": "P4", "manque": V.condition("P4")}
    assert cartes["t_g"]["porte"] == {"nom": "socle", "manque": None}
    assert s["pulse"]["sources"] == ["pulse", "routines"]
    assert s["pulse"]["donnees"] == {"routines": 7, "actives": 5, "en_echec": 2}
    for cle in V.NEUVES:
        src = doc["sources"][cle]
        assert isinstance(src["libelle"], str) and src["libelle"], cle
        assert "erreur" in src and src["erreur"] is None, cle
    assert V.SENTINELLE not in json.dumps(doc, ensure_ascii=False)


CHIFFRES_NEUFS = (
    "effet.parcours_verifies", "effet.elements_verifies", "effet.cout_par_element_usd",
    "pulse.actives", "pulse.en_echec", "quetes.elements.0.cartes_ouvertes",
    "quetes.elements.0.cartes_finies", "quetes.elements.2.cartes_ouvertes",
    "quetes.elements.3.cartes_finies",
)  # fmt: skip


def test_v20_9_la_page_affiche_chaque_chiffre(tmp_path, monkeypatch):
    doc = document(scene(tmp_path, monkeypatch))
    vue = rendre(doc, 1440)["captures"]["vue"]
    assert [attr(b, "data-bandeau") for b in bandeaux(vue)] == []
    vus = chiffres(vue["arbre"])
    chemins = {attr(n, "data-chiffre") for n in vus}
    for attendu in CHIFFRES_NEUFS:
        assert attendu in chemins, attendu
    for n in vus:
        chemin = attr(n, "data-chiffre")
        assert re.sub(r"\D", "", texte(n)) == chiffres_attendus(
            resoudre(doc, chemin), chemin
        )
    for ident in ("effet", "pulse", "quetes"):
        assert "n/d" not in texte(widget(vue, ident)), ident


def test_v20_9_la_page_affiche_les_titres_la_limite_et_le_manque(tmp_path, monkeypatch):
    doc = document(scene(tmp_path, monkeypatch))
    vue = rendre(doc, 1280)["captures"]["vue"]
    quetes = texte(widget(vue, "quetes"))
    for titre in (
        "Quête du courrier",
        "Campagne de printemps",
        "Le projet A",
        "Le projet B",
    ):
        assert titre in quetes, titre
    assert V.ECHEANCE in texte(widget(vue, "attente"))
    manque = V.condition("P4").replace("\u00a0", " ").replace("\u202f", " ")
    assert " ".join(manque.split()) in texte(widget(vue, "cartes"))
    lignes = [n for n in noeuds(widget(vue, "effet")) if n.get("t") == "polyline"]
    assert lignes, "le burn-up a ses points"


def test_v20_9_une_source_neuve_coupee_donne_son_bandeau(tmp_path, monkeypatch):
    reg = scene(tmp_path, monkeypatch)
    (tmp_path / "recette.md").unlink()
    for f in V.jobs(tmp_path):
        f.unlink()
    doc = document(reg)
    assert doc["sections"]["effet"]["donnees"] is None
    assert doc["sections"]["pulse"]["donnees"] is None
    vue = rendre(doc, 1024)["captures"]["vue"]
    assert sorted(attr(b, "data-bandeau") for b in bandeaux(vue)) == [
        "effet",
        "routines",
    ]
    assert attr(fraicheur(widget(vue, "effet")), "data-fraicheur") == "coupee"
    assert attr(fraicheur(widget(vue, "pulse")), "data-fraicheur") == "coupee"
    assert attr(fraicheur(widget(vue, "quetes")), "data-fraicheur") != "coupee"

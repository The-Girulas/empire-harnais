"""V2-1 · le brief de soldat et les soldats en parallèle : critères V21-13 et V21-14.

Spécification : [source privée] (campagne).
EX-094 (brief au gabarit, résultat validé contre un schéma), EX-192 (copies de brouillon
isolées, intégration en un seul point), P40 (deux soldats jamais sous le même angle).
Hermes valide le résultat contre `output_schema` (tools/delegate_tool_child_run.py:530, :675) ;
la tâche de `delegate_task` a pour clés goal, context, output_schema, images, group
(tools/delegate_tool.py:790-830).
"""

from __future__ import annotations

import pytest

from .test_v2_1_blocs import c, module, nomme

CLES_HERMES = {"goal", "context", "output_schema", "images", "group"}

BRIEF = {
    "objectif": "relever les créneaux libres de la semaine",
    "format_sortie": {
        "type": "object",
        "properties": {
            "creneaux": {"type": "array", "items": {"type": "string"}},
            "source": {"type": "string"},
        },
        "required": ["creneaux"],
    },
    "outils": ["lecture de fichiers"],
    "limites": ["lecture seule", "vingt minutes au plus"],
    "angle": "par les rendez-vous déjà pris",
    "brouillon": "/tmp/essai/brouillons/soldat-1",
}


def _second() -> dict:
    b = c(BRIEF)
    b["angle"] = "par les habitudes notées au journal"
    b["brouillon"] = "/tmp/essai/brouillons/soldat-2"
    return b


# ------------------------------------------------------------------ V21-13


def test_v21_13_brief_complet_accepte():
    assert module("brief").verifier_brief(c(BRIEF)) == []


@pytest.mark.parametrize(
    "champ", ["objectif", "format_sortie", "outils", "limites", "angle", "brouillon"]
)
def test_v21_13_champ_absent_refuse(champ):
    b = c(BRIEF)
    del b[champ]
    manques = module("brief").verifier_brief(b)
    assert nomme(manques, champ), manques


@pytest.mark.parametrize("champ", ["outils", "limites"])
def test_v21_13_liste_vide_refusee(champ):
    b = c(BRIEF)
    b[champ] = []
    manques = module("brief").verifier_brief(b)
    assert nomme(manques, champ), manques


@pytest.mark.parametrize(
    "schema",
    [
        "un objet avec des créneaux",
        {"type": "string"},
        {"type": "object", "properties": {}},
        {
            "type": "object",
            "properties": {"creneaux": {"type": "array"}},
            "required": ["source"],
        },
    ],
    ids=["texte", "pas_un_objet", "sans_proprietes", "requis_hors_proprietes"],
)
def test_v21_13_schema_mal_forme_refuse(schema):
    b = c(BRIEF)
    b["format_sortie"] = schema
    manques = module("brief").verifier_brief(b)
    assert nomme(manques, "format_sortie"), manques


def test_v21_13_brouillon_relatif_refuse():
    b = c(BRIEF)
    b["brouillon"] = "brouillons/soldat-1"
    manques = module("brief").verifier_brief(b)
    assert nomme(manques, "brouillon"), manques


def test_v21_13_tache_hermes():
    tache = module("brief").tache_hermes(c(BRIEF))
    assert set(tache) <= CLES_HERMES, set(tache)
    assert tache["goal"] == BRIEF["objectif"]
    assert tache["output_schema"] == BRIEF["format_sortie"]
    contexte = tache["context"]
    for texte in BRIEF["outils"] + BRIEF["limites"]:
        assert texte in contexte
    assert f"Angle : {BRIEF['angle']}" in contexte
    assert f"Brouillon : {BRIEF['brouillon']}" in contexte


def test_v21_13_tache_refusee_sur_brief_incomplet():
    b = c(BRIEF)
    del b["format_sortie"]
    with pytest.raises(ValueError):
        module("brief").tache_hermes(b)


def test_v21_13_resultat_valide():
    entree = {"status": "completed", "summary": "{}", "schema_valid": True}
    assert module("brief").resultat_valide(entree) == []


def test_v21_13_resultat_hors_schema_refuse():
    entree = {
        "status": "completed",
        "summary": "{}",
        "schema_valid": False,
        "schema_errors": ["$: 'creneaux' is a required property"],
    }
    manques = module("brief").resultat_valide(entree)
    assert nomme(manques, "schema"), manques
    assert nomme(manques, "'creneaux' is a required property"), manques


def test_v21_13_resultat_non_valide_refuse():
    entree = {"status": "completed", "summary": "texte libre"}
    manques = module("brief").resultat_valide(entree)
    assert nomme(manques, "schema"), manques


# ------------------------------------------------------------------ V21-14


def test_v21_14_lot_parallele_isole_accepte():
    assert module("brief").verifier_lot([c(BRIEF), _second()], forme="parallele") == []


def test_v21_14_brief_du_lot_juge_seul():
    b = _second()
    del b["objectif"]
    manques = module("brief").verifier_lot([c(BRIEF), b], forme="parallele")
    assert nomme(manques, "briefs[1]"), manques
    assert nomme(manques, "objectif"), manques


def test_v21_14_meme_brouillon_refuse():
    b = _second()
    b["brouillon"] = BRIEF["brouillon"]
    manques = module("brief").verifier_lot([c(BRIEF), b], forme="parallele")
    assert nomme(manques, "brouillon"), manques


def test_v21_14_brouillon_imbrique_refuse():
    b = _second()
    b["brouillon"] = BRIEF["brouillon"] + "/sous-dossier"
    manques = module("brief").verifier_lot([c(BRIEF), b], forme="parallele")
    assert nomme(manques, "brouillon"), manques


def test_v21_14_brouillons_voisins_au_prefixe_commun_acceptes():
    b = _second()
    b["brouillon"] = BRIEF["brouillon"] + "-bis"
    assert module("brief").verifier_lot([c(BRIEF), b], forme="parallele") == []


def test_v21_14_meme_angle_refuse():
    b = _second()
    b["angle"] = "  PAR les rendez-vous déjà pris "
    manques = module("brief").verifier_lot([c(BRIEF), b], forme="parallele")
    assert nomme(manques, "angle"), manques


def test_v21_14_sequentielle_permet_le_meme_brouillon():
    b = _second()
    b["brouillon"] = BRIEF["brouillon"]
    manques = module("brief").verifier_lot([c(BRIEF), b], forme="sequentielle")
    assert not nomme(manques, "brouillon"), manques


def test_v21_14_taches_tirees_de_briefs_isoles_passent():
    m = module("brief")
    taches = [m.tache_hermes(c(BRIEF)), m.tache_hermes(_second())]
    assert m.verifier_taches(taches) == []


def test_v21_14_tache_sans_schema_refusee():
    m = module("brief")
    tache = m.tache_hermes(c(BRIEF))
    del tache["output_schema"]
    manques = m.verifier_taches([tache])
    assert nomme(manques, "output_schema"), manques


def test_v21_14_tache_au_schema_mal_forme_refusee():
    m = module("brief")
    tache = m.tache_hermes(c(BRIEF))
    tache["output_schema"] = {"type": "object", "properties": {}}
    manques = m.verifier_taches([tache])
    assert nomme(manques, "output_schema"), manques


def test_v21_14_tache_sans_but_refusee():
    m = module("brief")
    tache = m.tache_hermes(c(BRIEF))
    tache["goal"] = " "
    manques = m.verifier_taches([tache])
    assert nomme(manques, "goal"), manques


def test_v21_14_taches_au_meme_brouillon_refusees():
    m = module("brief")
    b = _second()
    b["brouillon"] = BRIEF["brouillon"]
    taches = [m.tache_hermes(c(BRIEF)), m.tache_hermes(b)]
    manques = m.verifier_taches(taches)
    assert nomme(manques, "brouillon"), manques


def test_v21_14_taches_au_meme_angle_refusees():
    m = module("brief")
    b = _second()
    b["angle"] = BRIEF["angle"]
    taches = [m.tache_hermes(c(BRIEF)), m.tache_hermes(b)]
    manques = m.verifier_taches(taches)
    assert nomme(manques, "angle"), manques


def test_v21_14_lot_sans_ligne_de_brouillon_refuse():
    m = module("brief")
    taches = [m.tache_hermes(c(BRIEF)), m.tache_hermes(_second())]
    taches[1]["context"] = "\n".join(
        ligne
        for ligne in taches[1]["context"].splitlines()
        if not ligne.startswith("Brouillon :")
    )
    manques = m.verifier_taches(taches)
    assert nomme(manques, "brouillon"), manques


def test_v21_14_tache_seule_sans_brouillon_permise():
    m = module("brief")
    tache = {"goal": "relever les créneaux", "output_schema": c(BRIEF["format_sortie"])}
    assert m.verifier_taches([tache]) == []

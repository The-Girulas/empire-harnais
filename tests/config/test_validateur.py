"""Le petit validateur de schéma : chaque mot du sous-ensemble, un refus nommé par écart."""

from __future__ import annotations

import pytest

from empire_harnais.config import MOTS_DU_SCHEMA, valider, verifier_schema


def chemins(erreurs):
    return [e.chemin for e in erreurs]


def test_type_simple_et_liste_de_types():
    assert valider(3, {"type": "integer"}) == []
    assert valider(None, {"type": ["integer", "null"]}) == []
    erreurs = valider("trois", {"type": "integer"})
    assert len(erreurs) == 1 and "entier" in erreurs[0].attendu


def test_un_booleen_n_est_pas_un_entier():
    assert valider(True, {"type": "integer"})
    assert valider(True, {"type": "number"})
    assert valider(2, {"type": "number"}) == []


def test_enum_distingue_booleen_et_entier():
    assert valider(1, {"enum": [1, 2]}) == []
    erreurs = valider(True, {"enum": [1, 2]})
    assert len(erreurs) == 1 and "parmi" in erreurs[0].attendu


def test_bornes():
    schema = {"type": "number", "minimum": 0, "maximum": 1}
    assert valider(0.5, schema) == []
    assert "au moins 0" in valider(-1, schema)[0].attendu
    assert "au plus 1" in valider(2, schema)[0].attendu


def test_motif_sur_texte_avec_description():
    schema = {
        "type": "string",
        "pattern": "^[0-9]+h$",
        "description": "une durée en heures",
    }
    assert valider("24h", schema) == []
    assert valider("24 heures", schema)[0].attendu == "une durée en heures"


def test_objet_cle_obligatoire_et_cle_inconnue():
    schema = {
        "type": "object",
        "properties": {"boucle_max": {"type": "integer"}},
        "required": ["boucle_max"],
        "additionalProperties": False,
    }
    erreurs = valider({"boucle_maxi": 3}, schema, chemin="patron")
    assert sorted(chemins(erreurs)) == ["patron.boucle_max", "patron.boucle_maxi"]
    inconnue = next(e for e in erreurs if e.chemin == "patron.boucle_maxi")
    assert "clé inconnue" in inconnue.attendu and "boucle_max" in inconnue.attendu


def test_proprietes_additionnelles_par_schema():
    schema = {"type": "object", "additionalProperties": {"type": "integer"}}
    assert valider({"a": 1, "b": 2}, schema) == []
    assert chemins(valider({"a": 1, "b": "x"}, schema)) == ["b"]


def test_items_et_chemin_indexe():
    schema = {
        "type": "object",
        "properties": {"l": {"type": "array", "items": {"enum": ["P0", "P1"]}}},
    }
    assert chemins(valider({"l": ["P0", "P7"]}, schema)) == ["l[1]"]


def test_reference_locale():
    schema = {
        "$defs": {"porte": {"enum": ["P0", "P1"]}},
        "properties": {"p": {"$ref": "#/$defs/porte"}},
    }
    assert valider({"p": "P1"}, schema) == []
    assert chemins(valider({"p": "P9"}, schema)) == ["p"]


def test_une_faute_de_type_ne_descend_pas():
    schema = {
        "type": "object",
        "properties": {"a": {"type": "object", "required": ["b"]}},
    }
    assert len(valider({"a": [1, 2]}, schema)) == 1


def test_ligne_nommee_contient_chemin_valeur_attendu():
    erreur = valider({"x": "trois"}, {"properties": {"x": {"type": "integer"}}})[0]
    ligne = erreur.ligne()
    assert (
        ligne.startswith("x : ") and '"trois"' in ligne and "attendu : entier" in ligne
    )


def test_le_schema_n_utilise_que_le_sous_ensemble():
    verifier_schema(
        {"type": "object", "properties": {"a": {"type": "string", "description": "d"}}}
    )
    with pytest.raises(ValueError, match="anyOf"):
        verifier_schema({"properties": {"a": {"anyOf": [{"type": "string"}]}}})
    assert {
        "type",
        "enum",
        "required",
        "properties",
        "additionalProperties",
        "items",
        "minimum",
        "maximum",
    } <= MOTS_DU_SCHEMA


# ---------------------------------------------------------------- minItems (S1, besoin de B4)


def test_min_items_refuse_une_liste_trop_courte_au_format_des_autres():
    schema = {"type": "array", "items": {"type": "string"}, "minItems": 1}
    assert valider(["hermes"], schema) == []
    (erreur,) = valider([], schema, chemin="commandes.hermes")
    assert (erreur.chemin, erreur.valeur) == ("commandes.hermes", [])
    assert erreur.attendu == "au moins un élément"
    assert erreur.ligne() == "commandes.hermes : [] ; attendu : au moins un élément"


def test_min_items_au_pluriel():
    schema = {"type": "array", "minItems": 2}
    assert valider(["a", "b"], schema) == []
    assert valider(["a"], schema)[0].attendu == "au moins 2 éléments"


def test_min_items_ne_vaut_que_pour_une_liste():
    """Comme JSON Schema : `minItems` ne juge pas un texte ni une table."""
    assert valider("", {"minItems": 1}) == []
    assert valider({}, {"minItems": 1}) == []


def test_min_items_est_du_sous_ensemble_et_doit_etre_un_entier_positif():
    assert "minItems" in MOTS_DU_SCHEMA
    verifier_schema({"properties": {"l": {"type": "array", "minItems": 0}}})
    for faux in (-1, "1", 1.5, True, None):
        with pytest.raises(ValueError, match="minItems"):
            verifier_schema({"properties": {"l": {"type": "array", "minItems": faux}}})

"""L1 de la dette (A1) : un nombre non fini est refusé sous un type `number`.

Points : `[source privée]` (NaN passe minimum et maximum)
et `[source privée]` (+inf passe une clé bornée par un seul
minimum). Le validateur refuse par comparaison (`v < minimum`, `v > maximum`) : NaN ne se
compare pas, +inf n'a pas de borne haute. Attendu : sous un type qui admet `number`, NaN, +inf
et -inf sont refusés, avec l'attendu exact « un nombre fini », dans `_erreur_domaine` de
`src/empire_harnais/config_schema.py`, sur chaque noeud du schéma du paquet, par
`charger_detail` et par `empire config verifier`. Un nombre fini reste accepté, un très grand
entier compris. Tests d'acceptation écrits avant la correction : le soldat ne les récrit pas
(spécification : `[source privée]` du dépôt de la campagne).
"""

from __future__ import annotations

import json
import math

import pytest

from empire_harnais.cli import main
from empire_harnais.config import charger_detail, lire_schema, valider
from empire_harnais.config_schema import resoudre

ATTENDU = "un nombre fini"
NON_FINIS = {"nan": math.nan, "+inf": math.inf, "-inf": -math.inf}

SCHEMAS = {
    "number sans borne": {"type": "number"},
    "number borné des deux côtés": {"type": "number", "minimum": 0, "maximum": 1},
    "number borné par un seul minimum": {"type": "number", "minimum": 1},
    "number borné par un seul maximum": {"type": "number", "maximum": 25},
    "number ou null, un minimum": {"type": ["number", "null"], "minimum": 0},
    "texte, number ou null": {"type": ["string", "number", "null"]},
}


def _noeuds_number(schema: dict) -> list[tuple[str, dict]]:
    """(chemin, noeud) de chaque noeud du schéma dont le type admet `number`, `$ref` suivis.

    Un `$defs` partagé se visite sous chacun de ses chemins ; seule la pile des ancêtres
    arrête une boucle de références."""
    sortie: list[tuple[str, dict]] = []

    def marche(noeud, chemin: str, ancetres: frozenset[int]) -> None:
        noeud = resoudre(noeud, schema) if isinstance(noeud, dict) else noeud
        if not isinstance(noeud, dict) or id(noeud) in ancetres:
            return
        ancetres = ancetres | {id(noeud)}
        types = noeud.get("type")
        types = [types] if isinstance(types, str) else list(types or [])
        if "number" in types:
            sortie.append((chemin, noeud))
        for cle, sous in noeud.get("properties", {}).items():
            marche(sous, f"{chemin}.{cle}" if chemin else cle, ancetres)
        if isinstance(noeud.get("additionalProperties"), dict):
            marche(noeud["additionalProperties"], f"{chemin}.*", ancetres)
        if isinstance(noeud.get("items"), dict):
            marche(noeud["items"], f"{chemin}[]", ancetres)

    marche(schema, "", frozenset())
    return sortie


# ---------------------------------------------------------------- le validateur seul


@pytest.mark.parametrize("nom_valeur", list(NON_FINIS))
@pytest.mark.parametrize("nom_schema", list(SCHEMAS))
def test_un_nombre_non_fini_est_refuse_avec_l_attendu_un_nombre_fini(
    nom_schema, nom_valeur
):
    erreurs = valider(NON_FINIS[nom_valeur], SCHEMAS[nom_schema], chemin="x")
    assert [(e.chemin, e.attendu) for e in erreurs] == [("x", ATTENDU)]


def test_la_ligne_du_refus_nomme_la_cle_et_l_attendu():
    (erreur,) = valider(math.nan, SCHEMAS["number borné des deux côtés"], chemin="x")
    ligne = erreur.ligne()
    assert ligne.startswith("x : ") and ligne.endswith(f"attendu : {ATTENDU}")


@pytest.mark.parametrize(
    "valeur, schema",
    [
        (0.5, {"type": "number", "minimum": 0, "maximum": 1}),
        (1e308, {"type": "number", "minimum": 0}),
        (-1e-300, {"type": "number"}),
        (10**400, {"type": "number", "minimum": 0}),
        (3, {"type": "integer", "minimum": 0}),
        (None, {"type": ["number", "null"], "minimum": 0}),
        ("nan", {"type": ["string", "number", "null"]}),
    ],
    ids=["0.5", "1e308", "-1e-300", "10**400", "entier 3", "null", "texte nan"],
)
def test_un_nombre_fini_et_les_autres_types_restent_acceptes(valeur, schema):
    assert valider(valeur, schema) == []


# ---------------------------------------------------------------- le schéma du paquet


def test_chaque_noeud_number_du_schema_du_paquet_refuse_les_non_finis():
    schema = lire_schema()
    noeuds = _noeuds_number(schema)
    chemins = {chemin for chemin, _ in noeuds}
    # Les clés que nomment le point et la réserve : la marche du schéma les trouve.
    assert {
        "budget.avertissement",
        "budget.campagne",
        "budget.facteur_exception",
        "playbooks.delai_commande_s",
        "observateur.delai_commande_s",
        "registres.verrou_attente_s",
    } <= chemins
    acceptes = [
        f"{chemin} = {nom}"
        for chemin, noeud in noeuds
        for nom, v in NON_FINIS.items()
        if [e.attendu for e in valider(v, noeud, schema, chemin)] != [ATTENDU]
    ]
    assert acceptes == []


# ---------------------------------------------------------------- un vrai fichier de réglages


@pytest.mark.parametrize(
    "cle, texte",
    [
        ("budget.avertissement", ".nan"),
        ("budget.avertissement", ".inf"),
        ("budget.campagne", ".inf"),
        ("budget.campagne", ".nan"),
        ("budget.facteur_exception", ".inf"),
        ("playbooks.delai_commande_s", ".inf"),
        ("playbooks.delai_commande_s", "-.inf"),
    ],
)
def test_un_fichier_de_reglages_non_fini_est_refuse(ecrire, cle, texte):
    racine, feuille = cle.split(".")
    chemin = ecrire("reglages.yaml", f"{racine}:\n  {feuille}: {texte}\n")
    erreurs = charger_detail(chemin).erreurs
    assert [(e.chemin, e.attendu) for e in erreurs] == [(cle, ATTENDU)]


def test_le_meme_fichier_avec_un_nombre_fini_est_accepte(ecrire):
    chemin = ecrire(
        "reglages.yaml",
        "budget:\n  avertissement: 0.5\n  campagne: 120\n  facteur_exception: 2.0\n",
    )
    assert charger_detail(chemin).erreurs == []


def test_empire_config_verifier_refuse_nan(capsys, ecrire):
    chemin = ecrire("reglages.yaml", "budget:\n  avertissement: .nan\n")
    assert main(["config", "verifier", str(chemin)]) == 1
    lignes = capsys.readouterr().out.strip().splitlines()
    assert len(lignes) == 1
    assert lignes[0].startswith("budget.avertissement : ")
    assert f"attendu : {ATTENDU}" in lignes[0]


def test_empire_config_verifier_json_refuse_inf(capsys, ecrire):
    chemin = ecrire("reglages.yaml", "budget:\n  campagne: .inf\n")
    assert main(["config", "verifier", str(chemin), "--json"]) == 1
    rapport = json.loads(capsys.readouterr().out)
    assert rapport["accepte"] is False
    assert [(e["chemin"], e["attendu"]) for e in rapport["erreurs"]] == [
        ("budget.campagne", ATTENDU)
    ]

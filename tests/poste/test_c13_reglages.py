"""C13-1 · Les clés de la Poste : au schéma et dans empire.yaml, chacune avec son défaut, son refus
et son lecteur. Les essais à deux valeurs de chaque clé sont dans les tests du comportement
(test_c13_releve.py, test_c13_compte_rendu.py, test_c13_manifeste.py).

Spécification : [source privée], C13-1.
"""

from __future__ import annotations

import json

import pytest
import yaml

from empire_harnais import config

from .aides_c13 import EXEMPLE, SCHEMA, SRC_POSTE

DEFAUTS = {
    "boites": [],
    "expediteurs": [],
    "rattrapage": "48h",
    "plafond_passage": 300,
    "reveils_max": 2,
    "alerte_echeance": "48h",
    "texte_entier_max": 2000,
    "compte_rendu": ["08:30", "17:30"],
}
BOITE = {
    "nom": "principale",
    "hote": "imap.principale.invalid",
    "cle_utilisateur": "POSTE_PRINCIPALE_UTILISATEUR",
    "cle_mot_de_passe": "POSTE_PRINCIPALE_MOT_DE_PASSE",
}
EXPEDITEUR = {"motif": "cabinet.invalid", "general": "juriste"}


def _charger(tmp_path, cle: str, valeur) -> dict:
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    donnees["generaux"]["poste"][cle] = valeur
    chemin = tmp_path / f"empire-{len(list(tmp_path.iterdir()))}.yaml"
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return config.charger(chemin)


def test_c13_1_l_exemple_porte_chaque_cle_avec_son_defaut():
    table = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))["generaux"]["poste"]
    manquantes = sorted(set(DEFAUTS) - set(table))
    assert manquantes == [], (
        f"clés absentes de generaux.poste dans empire.yaml : {manquantes}"
    )
    assert {k: table[k] for k in DEFAUTS} == DEFAUTS
    assert table["intervalle_releve"] == "5min"


def test_c13_1_le_schema_porte_chaque_cle_avec_son_defaut():
    proprietes = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]["general"][
        "properties"
    ]
    manquantes = sorted(set(DEFAUTS) - set(proprietes))
    assert manquantes == [], f"clés absentes de $defs/general : {manquantes}"
    sans_defaut = {k: proprietes[k].get("default") for k in DEFAUTS}
    assert sans_defaut == DEFAUTS


def test_c13_1_l_exemple_se_charge_et_rend_les_defauts():
    poste = config.charger(EXEMPLE)["generaux"]["poste"]
    assert {k: poste[k] for k in DEFAUTS} == DEFAUTS


@pytest.mark.parametrize(
    "cle, valide, refusee",
    [
        ("boites", [BOITE], [{k: v for k, v in BOITE.items() if k != "hote"}]),
        ("boites", [BOITE], [{**BOITE, "cle_mot_de_passe": "poste_mdp_en_minuscules"}]),
        ("boites", [BOITE], [{**BOITE, "valeur_du_mot_de_passe": "x"}]),
        ("boites", [{**BOITE, "port": 993}], [{**BOITE, "port": 0}]),
        (
            "boites",
            [{**BOITE, "dossiers_exclus": ["Sent"]}],
            [{**BOITE, "dossiers_exclus": "Sent"}],
        ),
        ("expediteurs", [EXPEDITEUR], [{"motif": "cabinet.invalid"}]),
        (
            "expediteurs",
            [EXPEDITEUR],
            [{**EXPEDITEUR, "general": "Juriste du cabinet"}],
        ),
        ("rattrapage", "24h", "deux jours"),
        ("alerte_echeance", "36h", "36"),
        ("plafond_passage", 2, 0),
        ("reveils_max", 1, 0),
        ("texte_entier_max", 500, 0),
        ("compte_rendu", ["09:00"], ["8h30"]),
        ("compte_rendu", ["23:59"], ["24:00"]),
    ],
)
def test_c13_1_le_schema_accepte_puis_refuse(tmp_path, cle, valide, refusee):
    """Une valeur bien formée est acceptée, une mal formée refusée : une boîte sans hôte, un nom
    de clé qui n'est pas un nom de variable, une valeur de secret dans la boîte, un port nul, un
    expéditeur sans général ou au général qui n'est pas un nom de profil, une durée sans unité,
    un plafond nul, une heure hors du format HH:MM."""
    assert _charger(tmp_path, cle, valide)["generaux"]["poste"][cle] == valide
    with pytest.raises(config.ReglagesInvalides):
        _charger(tmp_path, cle, refusee)


def test_c13_1_chaque_cle_a_son_lecteur_dans_le_module_de_la_poste():
    """C13 est le lecteur de ces clés : chacune est nommée dans le code de
    src/empire_harnais/poste/, faute de quoi elle serait déclarée sans lecteur."""
    assert SRC_POSTE.is_dir(), f"module absent : {SRC_POSTE}"
    code = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(SRC_POSTE.rglob("*.py"))
    )
    sans_lecteur = sorted(k for k in [*DEFAUTS, "intervalle_releve"] if k not in code)
    assert sans_lecteur == [], f"clés sans lecteur dans {SRC_POSTE} : {sans_lecteur}"

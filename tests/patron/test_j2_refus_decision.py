"""J2, paquet A6 : les refus de R67 par `controle-etape`, à l'étape 6 (A6-7), et les exemples qui
restent acceptés (A6-12).

Critères : `[source privée]` de la campagne. La fiche de décision gagne
`generateurs` (`[{nom, famille}]`), `options[].archetype` (facultatif), `archetypes_ecartes`
(`[{archetype, raison}]`, vide permise) et `ponderation` (facultatif, `methode` à
`echanges_equivalents` ou `poids_amplitude`). Quand l'outil `premortem` est exigé, elle porte
`premortem.soldats` (A6-9). Les réglages passent par un dictionnaire, aux valeurs de l'exemple
`empire.yaml` du harnais (`decision.options_min`, `decision.archetypes`,
`modeles.generateurs_familles`).

HQ-6 (paquet HQ) : à un palier qui exige un minimum de générateurs, la fiche se relie aux sorties
de ses générateurs ; `relier` complète ainsi une fiche que l'essai veut acceptée.
"""

from __future__ import annotations

import copy as copie_profonde
import hashlib
from pathlib import Path

import pytest
import yaml

from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import ECHEANCE, REGLAGES, copie

RACINE = Path(__file__).resolve().parents[2]
GABARIT_6 = RACINE / "skills" / "patron" / "templates" / "etape-06-choisir.yaml"

ARCHETYPES = [
    "statu_quo", "attendre", "essai", "a_et_b", "se_couvrir", "abandonner", "deleguer", "inverse",
]  # fmt: skip
OPTIONS_MIN = {
    "D1": {"options": 3, "statu_quo": True, "generateurs": 1, "generateurs_decorreles": False,
           "stimuli": ["archetypes", "options_disparues"]},
    "D2": {"options": 5, "statu_quo": True, "generateurs": 2, "generateurs_decorreles": False,
           "stimuli": ["objectif_par_objectif", "ideal_d_abord"]},
    "D3": {"options": None, "statu_quo": True, "generateurs": 3, "generateurs_decorreles": True,
           "stimuli": ["boite_morphologique", "regard_dehors"]},
}  # fmt: skip
FAMILLES = {"D1": 1, "D2": 2, "D3": 3}


def reglages_decision(options_min=None, archetypes=None, familles=None) -> dict:
    """Les réglages de la décision, aux valeurs de l'exemple sauf celles qu'on donne."""
    return {
        **REGLAGES,
        "decision": {
            "options_min": options_min if options_min is not None else OPTIONS_MIN,
            "archetypes": list(archetypes if archetypes is not None else ARCHETYPES),
        },
        "modeles": {
            "generateurs_familles": familles if familles is not None else FAMILLES
        },
    }


def instance_decision(options_min=None, archetypes=None, familles=None) -> str:
    """Le texte d'une instance empire.yaml qui pose ces réglages de la décision."""
    reglages = reglages_decision(options_min, archetypes, familles)
    return yaml.safe_dump(
        {"decision": reglages["decision"], "modeles": reglages["modeles"]},
        allow_unicode=True, sort_keys=False,
    )  # fmt: skip


def outils_de_l_etape_6() -> dict:
    """Une trace pour chaque outil de l'étape 6 : exigé ou non, aucun ne manque."""
    return {
        o["id"]: f"trace de {o['id']}"
        for o in contrats.charger()["outils"]
        if 6 in o["etapes"]
    }


def fiche(
    palier: str = "D2",
    options: int = 5,
    archetypes_options=("statu_quo", "attendre", "essai", "a_et_b", "se_couvrir"),
    ecarter: bool = True,
    familles=("famille-a", "famille-b"),
) -> dict:
    """Une fiche de décision complète au niveau operation : `options` options, dont les
    premières portent `archetypes_options` ; les autres archétypes de l'exemple écartés avec
    une raison (si `ecarter`) ; un générateur par famille donnée ; trois soldats au pré-mortem."""
    noms = "ABCDEFGH"[:options]
    liste = []
    for i, nom in enumerate(noms):
        option = {"nom": nom, "description": f"option {nom}", "risques": ["fatigue"]}
        if i < len(archetypes_options):
            option = {**option, "archetype": archetypes_options[i]}
        liste.append(option)
    couverts = {o.get("archetype") for o in liste}
    ecartes = [
        {"archetype": a, "raison": f"écarté pour ce choix : {a}"}
        for a in ARCHETYPES
        if ecarter and a not in couverts
    ]
    return {
        "etape": 6,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "tour": 1,
        "outils": outils_de_l_etape_6(),
        "palier": palier,
        "decideur": "orchestrateur",
        "echeance": ECHEANCE,
        "options": liste,
        "choix": "B",
        "raison": "la plus réversible",
        "conditions_bascule": ["deux semaines sans tenue"],
        "registre": "decisions.md, ligne 4",
        "generateurs": [
            {"nom": f"generateur-{i + 1}", "famille": f} for i, f in enumerate(familles)
        ],
        "archetypes_ecartes": ecartes,
        "ponderation": {"methode": "echanges_equivalents"},
        "premortem": {"soldats": ["soldat 1", "soldat 2", "soldat 3"]},
        # V2-1 (V21-9, V21-10) : la version réversible cherchée, la règle d'arrêt nommée.
        "version_reversible": {"cherchee": "un essai d'une semaine", "retenue": False},
        "arret": {"regle": "saturation", "constat": "deux passes sans option neuve"},
    }


def relier(donnees: dict, dossier: Path) -> dict:
    """Une copie de la fiche reliée aux sorties de ses générateurs (HQ-6) : les options vont aux
    générateurs à tour de rôle, chacun en a une au moins et joue une passe qui les apporte ;
    chaque sortie est écrite dans `dossier` et citée relativement à lui, avec son SHA-256."""
    reliee = copie_profonde.deepcopy(donnees)
    noms = [g["nom"] for g in reliee["generateurs"]]
    apports: dict[str, list[str]] = {n: [] for n in noms}
    for i, option in enumerate(reliee["options"]):
        option.update(generateur=noms[i % len(noms)], passe=1)
        apports[option["generateur"]].append(option["nom"])
    reliee["passes"] = []
    for g in reliee["generateurs"]:
        relatif = f"generateurs/{g['nom']}.md"
        chemin = dossier / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            "".join(f"- {n}\n" for n in apports[g["nom"]]), encoding="utf-8"
        )
        sortie = {
            "sortie": relatif,
            "empreinte": hashlib.sha256(chemin.read_bytes()).hexdigest(),
        }
        g.update(sortie)
        reliee["passes"].append(
            {"origine": "archetypes", "apport": len(apports[g["nom"]]),
             "generateur": g["nom"], **sortie}
        )  # fmt: skip
    return reliee


def _verifier(donnees: dict, tmp_path: Path, reglages: dict | None = None) -> list[str]:
    return verifier_sortie(
        6, donnees, reglages=reglages or reglages_decision(), base=tmp_path
    )


# ------------------------------------------------------------------ l'acceptation


def test_fiche_d2_complete_acceptee(tmp_path):
    """A6-7 : une fiche D2 complète, reliée à ses générateurs (HQ-6), est acceptée."""
    assert _verifier(relier(fiche(), tmp_path), tmp_path) == []


def test_le_contrat_et_le_gabarit_portent_les_quatre_champs():
    """A6-7 : le contrat de l'étape 6 et le gabarit régénéré portent `generateurs`,
    `options[].archetype`, `archetypes_ecartes` et `ponderation`."""
    champs = contrats.etape(6)["sortie"]["champs"]
    for nom in ("generateurs", "archetypes_ecartes", "ponderation"):
        assert nom in champs, nom
    assert "archetype" in champs["options"]["element"]["champs"]
    gabarit = yaml.safe_load(GABARIT_6.read_text(encoding="utf-8"))
    for nom in ("generateurs", "archetypes_ecartes", "ponderation"):
        assert nom in gabarit, nom
    assert "archetype" in gabarit["options"][0]


# ------------------------------------------------------------------ (a) palier, décideur, échéance


@pytest.mark.parametrize("champ", ["palier", "decideur", "echeance"])
def test_refus_a_sans_palier_decideur_ou_echeance(champ: str, tmp_path):
    """A6-7 (a) : une fiche sans `palier`, sans `decideur` ou sans `echeance` est refusée, le
    manque nomme le champ."""
    donnees = fiche()
    del donnees[champ]
    manques = _verifier(donnees, tmp_path)
    assert any(champ in m for m in manques), manques


# ------------------------------------------------------------------ (b) les options


def test_refus_b_moins_d_options_que_le_minimum(tmp_path):
    """A6-7 (b) : une fiche D2 à quatre options, sous `decision.options_min.D2.options` (5)."""
    donnees = fiche(
        options=4, archetypes_options=("statu_quo", "attendre", "essai", "a_et_b")
    )
    manques = _verifier(donnees, tmp_path)
    assert manques and any("options" in m for m in manques), manques


# ------------------------------------------------------------------ (c) les générateurs


def test_refus_c_moins_de_generateurs_que_le_minimum(tmp_path):
    """A6-7 (c) : une fiche D2 à un seul générateur, sous `decision.options_min.D2.generateurs`
    (2)."""
    manques = _verifier(fiche(familles=("famille-a",)), tmp_path)
    assert manques and any("generateurs" in m for m in manques), manques


def test_refus_c_moins_de_familles_que_le_minimum(tmp_path):
    """A6-7 (c) : une fiche D2 à deux générateurs d'une même famille, sous
    `modeles.generateurs_familles.D2` (2)."""
    manques = _verifier(fiche(familles=("famille-a", "famille-a")), tmp_path)
    assert manques and any("famille" in m for m in manques), manques


def test_c_un_palier_sans_minimum_n_exige_rien(tmp_path):
    """A6-7 (c) : un palier sans minimum (D0, que l'exemple ne règle pas) n'exige rien : un seul
    générateur suffit."""
    donnees = fiche(palier="D0", options=2, archetypes_options=(), ecarter=False,
                    familles=("famille-a",))  # fmt: skip
    assert _verifier(donnees, tmp_path) == []


# ------------------------------------------------------------------ (d) les archétypes


def test_refus_d_archetype_ni_present_ni_ecarte(tmp_path):
    """A6-7 (d) : l'outil `archetypes` exigé (D1 par défaut), un archétype de
    `decision.archetypes` ni porté par une option ni écarté : refusée, l'archétype nommé."""
    donnees = fiche()
    donnees["archetypes_ecartes"] = [
        e for e in donnees["archetypes_ecartes"] if e["archetype"] != "inverse"
    ]
    manques = _verifier(donnees, tmp_path)
    assert any("inverse" in m for m in manques), manques


def test_refus_d_archetype_ecarte_sans_raison(tmp_path):
    """A6-7 (d) : un archétype écarté sans raison non vide n'est pas écarté."""
    donnees = fiche()
    donnees["archetypes_ecartes"] = [
        {**e, "raison": ""} if e["archetype"] == "inverse" else e
        for e in donnees["archetypes_ecartes"]
    ]
    manques = _verifier(donnees, tmp_path)
    assert any("inverse" in m for m in manques), manques


def test_d_archetypes_non_exiges_sous_le_seuil(tmp_path):
    """A6-7 (d) : l'outil `archetypes` non exigé pour la fiche (seuil réglé à D3), un archétype
    manquant ne la fait pas refuser."""
    donnees = relier(fiche(), tmp_path)
    donnees["archetypes_ecartes"] = [
        e for e in donnees["archetypes_ecartes"] if e["archetype"] != "inverse"
    ]
    reglages = {
        **reglages_decision(),
        "patron": {"outils_obligatoires_des": {"archetypes": "D3"}},
    }
    assert _verifier(donnees, tmp_path, reglages) == []


# ------------------------------------------------------------------ (e) la pondération


def test_refus_e_ponderation_importance_de_1_a_10(tmp_path):
    """A6-7 (e) : `ponderation.methode` à `importance_1_10` : refusée, le manque dit « importance
    de 1 à 10 »."""
    donnees = fiche()
    donnees["ponderation"] = {"methode": "importance_1_10"}
    manques = _verifier(donnees, tmp_path)
    assert any("importance de 1 à 10" in m for m in manques), manques


def test_refus_e_ponderation_autre_methode(tmp_path):
    """A6-7 (e) : une `methode` qui n'est ni `echanges_equivalents` ni `poids_amplitude`."""
    donnees = fiche()
    donnees["ponderation"] = {"methode": "somme_des_notes"}
    manques = _verifier(donnees, tmp_path)
    assert manques and any("ponderation" in m for m in manques), manques


@pytest.mark.parametrize("methode", ["echanges_equivalents", "poids_amplitude"])
def test_e_les_deux_methodes_permises(methode: str, tmp_path):
    """A6-7 (e) : les deux méthodes permises passent."""
    donnees = relier(fiche(), tmp_path)
    donnees["ponderation"] = {"methode": methode}
    assert _verifier(donnees, tmp_path) == []


# ------------------------------------------------------------------ A6-12


@pytest.mark.parametrize("etape", range(1, 13))
def test_a6_12_les_douze_exemples_restent_acceptes(etape: int, sorties, dossier):
    """A6-12 : les douze sorties de `tests/patron/exemples.py`, la fiche de décision complétée
    des champs neufs comprise, restent acceptées."""
    assert (
        verifier_sortie(etape, copie(sorties[etape]), reglages=REGLAGES, base=dossier)
        == []
    )

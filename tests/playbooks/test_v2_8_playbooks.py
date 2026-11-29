"""V2-8 : les trois playbooks du harnais (V28-11), leur lien aux cas de référence du banc de
l'orchestrateur (V28-12) et leur agnosticisme (V28-3, pour les playbooks).

Spécification : [source privée] du dépôt de la
campagne. Les playbooks vivent sous `playbooks/` à la racine du harnais ; le bloc final les
installe dans le dossier des playbooks de l'instance. La structure du playbook de recrutement
est celle de sa version 1 ([source privée] de la campagne),
recopiée ici en tuples.
"""

from __future__ import annotations

import importlib
import re
import unicodedata
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.playbooks.valider import valider

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "playbooks"
DOSSIER_CAS = RACINE / "src" / "empire_harnais" / "banc" / "cas_orchestrateur"
NOMS = ("controle-fiscal", "demenager", "recrutement-general")
GENERAUX = frozenset(d.name for d in (RACINE / "profils").iterdir() if d.is_dir()) - {
    "default",
    "controleur",
}
INTERDITS = re.compile(
    r"dupont|amadeus|k[oö]chel|orion|girulas|/users/", re.IGNORECASE
)
TIRETS = (chr(0x2014), chr(0x2013))  # cadratin, demi-cadratin
# (id, étape, porte, monarque, rôle de l'assignee) de la version 1 du recrutement.
RECRUTEMENT_V1 = [
    ("classement", 1, "P0", False, "@orchestrateur"),
    ("cadrage", 2, "P1", False, "@orchestrateur"),
    ("mission", 2, "P1", True, "@orchestrateur"),
    ("inventaire", 3, None, False, "@orchestrateur"),
    ("reconnaissance", 4, None, False, "@orchestrateur"),
    ("manques", 5, "P2", False, "@orchestrateur"),
    ("arbitrage", 5, "P2", True, "@orchestrateur"),
    ("configurations", 6, "P3", False, "@orchestrateur"),
    ("dossier", 7, "P4", False, "@orchestrateur"),
    ("examen-pret", 8, "P5", False, "@controleur"),
    ("creation", 8, "P5", True, "@orchestrateur"),
    ("examen", 9, "P6", False, "@controleur"),
    ("verification", 10, "P7", False, "@controleur"),
    ("nomination", 11, "P8", True, "@orchestrateur"),
    ("cloture", 12, "P9", False, "@orchestrateur"),
    ("correction", 7, "P4", False, "@orchestrateur"),
    ("mise-a-jour", 8, "P5", True, "@orchestrateur"),
    ("reexamen", 9, "P6", False, "@controleur"),
    ("reverification", 10, "P7", False, "@controleur"),
]
BRANCHE_RECRUTEMENT = ["correction", "mise-a-jour", "reexamen", "reverification"]


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    """Aucun empire.yaml du poste ni du dépôt ne pèse sur un test."""
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))


def charger(nom: str) -> dict:
    chemin = DOSSIER / f"{nom}.yaml"
    assert chemin.is_file(), f"V28-11 : {chemin} absent"
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def reglages(orchestrateur: str = "chef", controleur: str = "juge") -> dict:
    return config.fusionner(
        config.charger(),
        {"profils": {"orchestrateur": orchestrateur, "controleur": controleur}},
    )


def sans_accents(texte: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texte)
        if unicodedata.category(c) != "Mn"
    ).casefold()


def cartes(pb: dict) -> dict[str, dict]:
    return {c["id"]: c for c in pb["cartes"]}


def etapes_du_niveau(niveau: str) -> set[int]:
    etapes = config.valeur(config.charger(), f"patron.niveaux.{niveau}.etapes")
    return set(range(1, 13)) if etapes == "all" else set(etapes)


def ancetres(index: dict[str, dict], cid: str) -> set[str]:
    vus: set[str] = set()
    pile = list(index[cid].get("parents") or [])
    while pile:
        p = pile.pop()
        if p not in vus:
            vus.add(p)
            pile += list(index[p].get("parents") or [])
    return vus


# ---------------------------------------------------------------- V28-11


@pytest.mark.parametrize("nom", NOMS)
def test_v28_11_le_fichier_existe(nom):
    assert (DOSSIER / f"{nom}.yaml").is_file()


@pytest.mark.parametrize("roles", [("chef", "juge"), ("default", "controleur")])
@pytest.mark.parametrize("nom", NOMS)
def test_v28_11_valider_accepte(nom, roles):
    """Deux valeurs des rôles : les profils de l'instance sont ceux que nomment les réglages."""
    profils = GENERAUX | set(roles)
    assert valider(charger(nom), profils, reglages(*roles)) == []


@pytest.mark.parametrize("nom", NOMS)
def test_v28_11_chaque_etape_du_niveau_a_sa_carte(nom):
    pb = charger(nom)
    presentes = {c["etape"] for c in pb["cartes"]}
    assert etapes_du_niveau(pb["niveau"]) <= presentes


@pytest.mark.parametrize("nom", NOMS)
def test_v28_11_une_carte_du_principal_nomme_l_appel(nom):
    for carte in charger(nom)["cartes"]:
        if carte.get("monarque") is True:
            assert any("{{appel}}" in c for c in carte.get("criteres") or []), carte[
                "id"
            ]


def test_v28_11_le_controle_fiscal():
    pb = charger("controle-fiscal")
    assert pb["niveau"] == "operation" and pb["pilote"] == "juriste"
    assert {"juriste", "tresorier"} <= set(pb["generaux"])
    assert pb["intensite_controle"] == 3
    assert "controle fiscal" in sans_accents(pb["declencheur"])
    index = cartes(pb)
    assert index["envoi"]["etape"] == 11 and index["envoi"]["monarque"] is True
    assert any(
        c["etape"] == 10 and c["assignee"] == "@controleur" for c in pb["cartes"]
    )


def test_v28_11_le_demenagement():
    pb = charger("demenager")
    assert pb["niveau"] == "campagne" and pb["pilote"] == "@orchestrateur"
    assert len(set(pb["generaux"]) & GENERAUX) >= 3
    assert pb["intensite_controle"] == 2
    index = cartes(pb)
    for cid in ("signature-bail", "resiliations"):
        carte = index[cid]
        assert (
            carte["etape"] == 11
            and carte["irreversible"] is True
            and carte["monarque"] is True
        )
    lots = [c for c in pb["cartes"] if c["etape"] == 9]
    paires = [
        (a, b) for a in lots for b in lots
        if a["id"] < b["id"] and a["assignee"] != b["assignee"]
        and a["id"] not in ancetres(index, b["id"]) and b["id"] not in ancetres(index, a["id"])
    ]  # fmt: skip
    assert paires, "V28-11 : deux lots parallèles d'étape 9, d'assignees différents"


def test_v28_11_les_portes_du_principal_en_campagne():
    pb = charger("demenager")
    portes = config.valeur(config.charger(), "patron.niveaux.campagne.portes_monarque")
    for porte in portes:
        assert any(
            c.get("porte") == porte and c.get("monarque") is True for c in pb["cartes"]
        ), porte


def test_v28_11_le_recrutement_garde_sa_structure():
    pb = charger("recrutement-general")
    rendu = [
        (c["id"], c["etape"], c.get("porte"), c.get("monarque") is True, c["assignee"])
        for c in pb["cartes"]
    ]
    assert sorted(rendu, key=lambda x: x[0]) == sorted(
        RECRUTEMENT_V1, key=lambda x: x[0]
    )
    assert pb["pilote"] == "@orchestrateur" and pb["niveau"] == "operation"
    assert pb["branches"][0]["ajouter"] == BRANCHE_RECRUTEMENT
    assert isinstance(pb["version"], int) and pb["version"] >= 1


@pytest.mark.parametrize("nom", ["controle-fiscal", "demenager"])
def test_v28_11_l_etape_6_exige_une_fiche_de_decision_conforme(nom):
    """R67, touchée : palier, décideur et échéance, contrôlés par controle-etape."""
    six = [c for c in charger(nom)["cartes"] if c["etape"] == 6]
    assert six, f"{nom} : aucune carte d'étape 6"
    texte = sans_accents(
        " ".join(c for carte in six for c in carte.get("criteres") or [])
    )
    for mot in ("controle-etape", "palier", "decideur", "echeance"):
        assert mot in texte, f"{nom} : « {mot} » absent des critères de l'étape 6"


# ---------------------------------------------------------------- V28-3 (les playbooks)


def _textes(valeur):
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from _textes(v)
    elif isinstance(valeur, list):
        for v in valeur:
            yield from _textes(v)


@pytest.mark.parametrize("nom", NOMS)
def test_v28_3_les_playbooks_sont_agnostiques(nom):
    chemin = DOSSIER / f"{nom}.yaml"
    assert chemin.is_file(), f"{chemin} absent"
    brut = chemin.read_text(encoding="utf-8")
    assert not INTERDITS.search(brut), f"{nom} : nom d'instance"
    assert not any(t in brut for t in TIRETS), (
        f"{nom} : tiret cadratin ou demi-cadratin"
    )
    commentaires = [l.split("#", 1)[1] for l in brut.splitlines() if "#" in l]
    for texte in [*_textes(yaml.safe_load(brut)), *commentaires]:
        assert "monarque" not in sans_accents(texte), f"{nom} : « {texte[:60]} »"
    pb = yaml.safe_load(brut)
    noms = [pb["pilote"], *pb["generaux"], *(c["assignee"] for c in pb["cartes"])]
    assert "default" not in noms and "controleur" not in noms, "les rôles s'écrivent @"


# ---------------------------------------------------------------- V28-12


def _attendus() -> dict[str, dict]:
    from empire_harnais.banc import cas as cs

    rendus = {}
    for i in range(1, 6):
        chemin = DOSSIER_CAS / f"banc-orchestrateur-00{i}.md"
        assert chemin.is_file(), f"{chemin} absent"
        entete, _ = cs.lire(chemin.read_text(encoding="utf-8"))
        rendus[chemin.stem] = entete["attendu"]
    return rendus


def test_v28_12_chaque_cas_et_son_playbook():
    vus = 0
    for ident, att in _attendus().items():
        if att["playbook"] == "aucun":
            continue
        vus += 1
        pb = charger(att["playbook"])
        assert pb["niveau"] == att["niveau"], ident
        assert pb["pilote"] == att["proprietaire"], ident
        assert pb["intensite_controle"] == att["intensite_controle"], ident
    assert vus == 2, "les cas 002 et 004 attendent un playbook"


def test_v28_12_l_index_porte_le_playbook_de_chaque_cas():
    index = importlib.import_module("empire_harnais.playbooks.index")
    entrees = {e.playbook: e for e in index.construire(DOSSIER)}
    assert set(entrees) >= set(NOMS)
    for att in _attendus().values():
        if att["playbook"] != "aucun":
            e = entrees[att["playbook"]]
            assert e.declencheur == charger(att["playbook"])["declencheur"]

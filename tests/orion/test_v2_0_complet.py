"""V20-2 à V20-8, V20-10, V20-12 : l'instantané complet d'orion (R51, R53 ; EX-554).

Spécification : `[source privée]` de la campagne. Les modules du paquet sont
importés à l'appel. La scène entière est `V.scene` ; l'heure est celle d'A1 (`M.MAINTENANT`).
"""

from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timedelta

import pytest

from empire_harnais import config

from . import montage_fin_a1 as M
from . import test_v2_0_montage as V

ORDRE_COMPLET = ["flux", "tableau:default", "pulse", "armurerie", "routines", "effet",
                 "projets", "personnel"]  # fmt: skip


def source(inst: dict, nom: str) -> dict:
    src = inst["sources"][nom]
    assert src["statut"] != "coupee", f"{nom} coupée : {src['raison']}"
    return src


def coupee(inst: dict, nom: str) -> dict:
    src = inst["sources"][nom]
    assert src["statut"] == "coupee", f"{nom} attendue coupée, rendue {src['statut']}"
    assert src["valeur"] is None
    assert isinstance(src["raison"], str) and 0 < len(src["raison"]) <= 200
    return src


def heure_du_fichier(minutes_avant: float) -> datetime:
    return (M.MAINTENANT - timedelta(minutes=minutes_avant)).replace(microsecond=0)


# ---------------------------------------------------------------- V20-2


def test_v20_2_faux_par_defaut_l_instantane_d_a1(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    reg["orion"].pop("complet")
    inst = M.instant(reg)
    assert inst["format"] == 1
    assert list(inst["sources"]) == ["flux", "tableau:default", "pulse", "armurerie",
                                     "personnel"]  # fmt: skip
    assert set(inst["sources"]["tableau:default"]["valeur"]) == V.CLES_TABLEAU_A1
    assert set(inst["sources"]["pulse"]["valeur"]) == {
        "total",
        "par_categorie",
        "a_qualifier",
    }


def test_v20_2_vrai_le_format_2_et_l_ordre(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    inst = M.instant(reg)
    assert inst["format"] == 2
    assert list(inst) == ["format", "genere_le", "sources"]
    assert list(inst["sources"]) == ORDRE_COMPLET
    for nom, src in inst["sources"].items():
        assert set(src) == V.CLES_SOURCE, nom
        assert src["lu_a"] == inst["genere_le"], nom
    json.dumps(inst)


def test_v20_2_l_ordre_avec_les_couts_deux_boards_sans_personnel(tmp_path, monkeypatch):
    V.poser_etat(monkeypatch, tmp_path)
    reg = V.reglages(
        tmp_path,
        {"boards": ["default", "b2"], "couts": {"fichier": str(tmp_path / "c.jsonl")}},
        personnel={"actif": False},
    )
    assert list(M.instant(reg)["sources"]) == [
        "flux", "tableau:default", "tableau:b2", "couts", "pulse", "armurerie", "routines",
        "effet", "projets",
    ]  # fmt: skip


@pytest.mark.parametrize("nom", V.NEUVES)
def test_v20_2_la_peremption_des_sources_neuves(tmp_path, monkeypatch, nom):
    reg = V.scene(tmp_path, monkeypatch)
    for f in V.jobs(tmp_path) + [tmp_path / "recette.md"]:
        M.date_fichier(f, 120)
    for f in V.dossier_projets(tmp_path).glob("*.md"):
        M.date_fichier(f, 120)
    assert source(M.instant(reg), nom)["statut"] == "ok", "péremption nulle par défaut"
    regle = V.reglages(tmp_path, {"peremption_s": {nom: 60}}, effet=reg["effet"])
    src = source(M.instant(regle), nom)
    assert src["statut"] == "perimee"
    assert src["age_s"] == 7200


# ---------------------------------------------------------------- V20-3


def test_v20_3_les_quetes_et_leurs_descendants(tmp_path, monkeypatch):
    tab = source(M.instant(V.scene(tmp_path, monkeypatch)), "tableau:default")["valeur"]
    assert tab["quetes"] == V.QUETES


def test_v20_3_les_cartes_par_projet(tmp_path, monkeypatch):
    tab = source(M.instant(V.scene(tmp_path, monkeypatch)), "tableau:default")["valeur"]
    assert tab["par_projet"] == V.PAR_PROJET


def test_v20_3_la_limite_et_ce_qui_manque(tmp_path, monkeypatch):
    tab = source(M.instant(V.scene(tmp_path, monkeypatch)), "tableau:default")["valeur"]
    assert set(tab) == V.CLES_TABLEAU_A1 | {"quetes", "par_projet"}
    liste = V.par_id(tab["liste"])
    for e in tab["liste"]:
        assert set(e) == V.CLES_LISTE_A1 | {"limite", "manque"}, e["id"]
    assert liste["t_att"]["limite"] == V.ECHEANCE
    assert liste["t_att"]["manque"] is None
    assert liste["t_p4"]["porte"] == "P4"
    assert liste["t_p4"]["manque"] == V.condition("P4")
    assert liste["t_p4"]["limite"] is None
    assert liste["t_g"]["porte"] == "socle"
    assert liste["t_g"]["manque"] is None, (
        "aucune condition au patron pour une autre porte"
    )
    attente = V.par_id(tab["attente"])
    for e in tab["attente"]:
        assert set(e) == V.CLES_ATTENTE_A1 | {"limite"}, e["id"]
    assert attente["t_att"]["limite"] == V.ECHEANCE


def test_v20_3_la_valeur_d_a1_reste_entiere(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    complet = source(M.instant(reg), "tableau:default")["valeur"]
    a1 = M.instant(V.reglages(tmp_path, complet=False))["sources"]["tableau:default"][
        "valeur"
    ]
    reduit = {k: copy.deepcopy(v) for k, v in complet.items() if k in V.CLES_TABLEAU_A1}
    for e in reduit["liste"]:
        e.pop("limite", None)
        e.pop("manque", None)
    for e in reduit["attente"]:
        e.pop("limite", None)
    assert reduit == a1
    pulse = source(M.instant(reg), "pulse")["valeur"]
    assert {k: v for k, v in pulse.items() if k != "actives"} == (
        M.instant(V.reglages(tmp_path, complet=False))["sources"]["pulse"]["valeur"]
    )


def test_v20_3_titres_coupes_et_plafond_des_quetes(tmp_path, monkeypatch):
    reg = V.scene(
        tmp_path, monkeypatch, orion={"tableau": {"max_cartes": 1, "titre_max": 8}}
    )
    tab = source(M.instant(reg), "tableau:default")["valeur"]
    assert [q["id"] for q in tab["quetes"]] == ["q1"]
    assert tab["quetes"][0]["titre"] == "Quête du courrier"[:8]


def test_v20_3_rien_du_contenu_n_entre(tmp_path, monkeypatch):
    texte = json.dumps(M.instant(V.scene(tmp_path, monkeypatch)), ensure_ascii=False)
    assert V.SENTINELLE not in texte
    assert "RESULTAT-JAMAIS-LU" not in texte and "CHARGE-JAMAIS-LUE" not in texte


# ---------------------------------------------------------------- V20-4


def test_v20_4_pulse_compte_les_actives(tmp_path, monkeypatch):
    pulse = source(M.instant(V.scene(tmp_path, monkeypatch)), "pulse")["valeur"]
    assert pulse == {
        "total": 7, "par_categorie": {"cron_hermes": 4, "launchagents": 3},
        "a_qualifier": 2, "actives": 5,
    }  # fmt: skip


def test_v20_4_sans_etat_aucune_active(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(M.ts(60)))
    assert source(M.instant(reg), "pulse")["valeur"]["actives"] == 0


# ---------------------------------------------------------------- V20-5


def test_v20_5_les_routines_de_hermes(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    racine, profil = V.jobs(tmp_path)
    M.date_fichier(racine, 90)
    M.date_fichier(profil, 30)
    src = source(M.instant(reg), "routines")
    assert src["valeur"] == V.ROUTINES
    assert M.heure(src["heure"]) == heure_du_fichier(30)
    assert src["age_s"] == 1800


def test_v20_5_sans_magasin_coupee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    for f in V.jobs(tmp_path):
        f.unlink()
    inst = M.instant(reg)
    coupee(inst, "routines")
    assert source(inst, "pulse")["valeur"]["actives"] == 5, "les autres sources restent"


def test_v20_5_un_magasin_illisible_coupee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    V.jobs(tmp_path)[1].write_text("{ pas du json", encoding="utf-8")
    inst = M.instant(reg)
    coupee(inst, "routines")
    source(inst, "effet")


# ---------------------------------------------------------------- V20-6


def test_v20_6_l_effet(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    M.date_fichier(tmp_path / "recette.md", 45)
    src = source(M.instant(reg), "effet")
    assert src["valeur"] == V.EFFET
    assert M.heure(src["heure"]) == heure_du_fichier(45)


def test_v20_6_sans_registre_regle_coupee_et_nommee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    reg["effet"]["recette"] = None
    inst = M.instant(reg)
    assert "effet.recette" in coupee(inst, "effet")["raison"]
    for nom in ("flux", "tableau:default", "routines", "projets", "pulse"):
        source(inst, nom)


def test_v20_6_registre_absent_coupee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    (tmp_path / "recette.md").unlink()
    coupee(M.instant(reg), "effet")


def test_v20_6_memoire_absente_burnup_vide(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    V.memoire(reg).unlink()
    valeur = source(M.instant(reg), "effet")["valeur"]
    assert valeur["burnup"] == []
    assert valeur["parcours_verifies"] == 2


def test_v20_6_memoire_illisible_coupee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    V.memoire(reg).write_text("{ illisible", encoding="utf-8")
    coupee(M.instant(reg), "effet")


def test_v20_6_l_orchestrateur_nomme_donne_sa_memoire(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch, profils={"orchestrateur": "chef"})
    V.memoire(reg, {"2026-11-18": 1}, orchestrateur="chef")
    valeur = source(M.instant(reg), "effet")["valeur"]
    assert valeur["burnup"] == [{"jour": "2026-11-18", "verifies": 1, "prevus": 4}]


def test_v20_6_la_depense_suit_la_campagne(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    M.ecrire_flux(tmp_path, M.VEILLE, [
        {"type": "appel_modele", "ts": M.ts(60 * 24), "profil": "p1", "cout_usd": 10.0},
        {"type": "appel_modele", "ts": M.ts(60 * 24 + 1), "profil": "p1"},
    ])  # fmt: skip
    tout = source(M.instant(reg), "effet")["valeur"]
    assert tout["depense_usd"] == 12.5 and tout["appels_sans_cout"] == 1
    assert tout["cout_par_element_usd"] == 6.25
    reg["effet"]["campagne"] = {"debut": M.JOUR.isoformat(), "echeance": "2026-12-31"}
    reg["tolerances"] = {"ecart_delai_exception": 0.25}  # lu par effet.lire_reglages
    depuis = source(M.instant(reg), "effet")["valeur"]
    assert depuis["depense_usd"] == 2.5 and depuis["appels_sans_cout"] == 0


def test_v20_6_sans_verifie_aucun_cout_par_element(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    reg["effet"]["statuts_verifies"] = ["jamais"]
    valeur = source(M.instant(reg), "effet")["valeur"]
    assert valeur["parcours_verifies"] == 0 and valeur["elements_verifies"] == 0
    assert valeur["cout_par_element_usd"] is None
    assert valeur["depense_usd"] == 2.5


# ---------------------------------------------------------------- V20-7


def test_v20_7_une_note_par_projet(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    notes = sorted(V.dossier_projets(tmp_path).glob("*.md"))
    for i, f in enumerate(notes):
        M.date_fichier(f, 100 - i * 10)
    src = source(M.instant(reg), "projets")
    assert src["valeur"] == V.PROJETS
    assert M.heure(src["heure"]) == heure_du_fichier(100 - (len(notes) - 1) * 10)


def test_v20_7_le_dossier_se_regle(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    ailleurs = V.projets(tmp_path, tmp_path / "ailleurs")
    (ailleurs / "c.md").write_text(
        "---\nid: proj-c\ntitre: Le projet C\n---\n", encoding="utf-8"
    )
    regle = V.reglages(
        tmp_path, {"projets": {"dossier": str(ailleurs)}}, effet=reg["effet"]
    )
    valeur = source(M.instant(regle), "projets")["valeur"]
    assert valeur["total"] == 4
    assert {"id": "proj-c", "titre": "Le projet C"} in valeur["liste"]


def test_v20_7_dossier_absent_coupee(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    regle = V.reglages(
        tmp_path,
        {"projets": {"dossier": str(tmp_path / "nulle-part")}},
        effet=reg["effet"],
    )
    inst = M.instant(regle)
    coupee(inst, "projets")
    source(inst, "routines")


def test_v20_7_titre_masque_et_coupe(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch, orion={"tableau": {"titre_max": 12}})
    secret = M.faux_secret()
    (V.dossier_projets(tmp_path) / "s.md").write_text(
        f"---\nid: proj-s\ntitre: Clé {secret} du projet\n---\n", encoding="utf-8"
    )
    inst = M.instant(reg)
    titres = {p["id"]: p["titre"] for p in source(inst, "projets")["valeur"]["liste"]}
    assert titres["proj-s"] == "Clé [masqué] du projet"[:12]
    assert secret not in json.dumps(inst)


# ---------------------------------------------------------------- V20-10


def test_v20_10_un_instantane_complet_frais_sans_ecart(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    assert M.module("comparer").comparer(M.instant(reg), reg) == []


CHANGES = [
    ("routines", ["en_echec"], "en_echec"),
    ("routines", ["par_profil", "p1", "actives"], "par_profil.p1.actives"),
    ("effet", ["parcours_verifies"], "parcours_verifies"),
    ("effet", ["cout_par_element_usd"], "cout_par_element_usd"),
    ("effet", ["burnup", 1, "verifies"], "burnup.1.verifies"),
    ("projets", ["total"], "total"),
    ("pulse", ["actives"], "actives"),
    ("tableau:default", ["quetes", 0, "cartes_ouvertes"], "quetes.0.cartes_ouvertes"),
    ("tableau:default", ["par_projet", "proj-a", "finies"], "par_projet.proj-a.finies"),
]


@pytest.mark.parametrize("nom,cles,chemin", CHANGES, ids=[c[2] for c in CHANGES])
def test_v20_10_un_chiffre_change_donne_son_ecart(
    tmp_path, monkeypatch, nom, cles, chemin
):
    reg = V.scene(tmp_path, monkeypatch)
    inst = M.instant(reg)
    cible = inst["sources"][nom]["valeur"]
    for k in cles[:-1]:
        cible = cible[k]
    vrai = cible[cles[-1]]
    cible[cles[-1]] = vrai + 7
    ecarts = M.module("comparer").comparer(inst, reg)
    assert ecarts == [
        {"source": nom, "chemin": chemin, "affiche": vrai + 7, "attendu": vrai}
    ]


# ---------------------------------------------------------------- V20-12


REFUS = [
    ({"complet": "oui"}, "orion.complet"),
    ({"complet": 1}, "orion.complet"),
    ({"peremption_s": {"routines": 0}}, "orion.peremption_s.routines"),
    ({"peremption_s": {"effet": True}}, "orion.peremption_s.effet"),
    ({"peremption_s": {"projets": "60"}}, "orion.peremption_s.projets"),
    ({"projets": {"dossier": ""}}, "orion.projets.dossier"),
    ({"projets": {"dossier": 5}}, "orion.projets.dossier"),
]


@pytest.mark.parametrize("orion,cle", REFUS, ids=[f"{c}={a}" for a, c in REFUS])
def test_v20_12_les_reglages_refuses(tmp_path, monkeypatch, orion, cle):
    V.poser_etat(monkeypatch, tmp_path)
    reg = V.reglages(tmp_path, orion)
    with pytest.raises(config.ReglagesInvalides, match=re.escape(cle)):
        M.instant(reg)


def test_v20_12_les_defauts_des_cles_neuves(tmp_path, monkeypatch):
    reg = V.scene(tmp_path, monkeypatch)
    inst = M.instant(reg)
    assert inst["format"] == 2
    for nom in V.NEUVES:
        assert source(inst, nom)["statut"] == "ok", "péremptions nulles par défaut"
    assert source(inst, "projets")["valeur"]["total"] == 3, "<chemins.empire>/Projets"
    defauts = M.module("commun").DEFAUTS
    assert defauts["complet"] is False
    assert defauts["projets"] == {"dossier": None}
    for nom in V.NEUVES:
        assert defauts["peremption_s"][nom] is None, nom
    assert defauts["demande"]["souhaits_max"] == 20

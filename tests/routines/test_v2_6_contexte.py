"""V2-6 : la mesure du contexte, la relève au seuil, le remplissage, la compaction déclarée.

Critères V26-1 à V26-6 de [source privée]
(EX-239, EX-240, P39). Le module `empire_harnais.routines.contexte` est importé à l'appel.
"""

from __future__ import annotations

import copy
import json

import pytest

from empire_harnais import carnet as CARNET
from empire_harnais.config import ReglagesInvalides
from empire_harnais.routines import etat as E

from .test_v2_6_montage import (
    PREFIXE,
    Doublure,
    actes_de,
    alertes_de,
    apres,
    appel,
    avec,
    charger,
    compactions,
    interdit,
    lus_de,
)


@pytest.fixture
def ctx():
    return charger("empire_harnais.routines.contexte")


def passer(ctx, reglages, memoire=None, executer=None, **k):
    lus = k.pop("lus", None) or lus_de(reglages)
    return ctx.agir(reglages, lus, memoire or {}, executer=executer, **k)


# ---------------------------------------------------------------- V26-1, les noms

NOMS = {
    "empire_harnais.routines.contexte": [
        "SOURCE", "SORTE_RELEVE", "SORTE_REMPLISSAGE", "Mesure", "mesurer", "agir",
        "compaction_attendue", "ecarts_compaction",
    ],
    "empire_harnais.routines.arrets": ["PILE", "tenue_par", "conflits"],
    "empire_harnais.routines.relance": ["SOURCE", "SORTES", "refus_de_porte", "agir"],
    "empire_harnais.routines.cartes_datees": [
        "SOURCE", "SORTE", "SORTE_GAREE", "entrees", "creer", "garees",
    ],
    "empire_harnais.routines.remontees": ["SORTE", "motifs", "porter"],
    "empire_harnais.routines.coordination": [
        "SORTE", "Comptes", "compter", "en_memoire", "alertes",
    ],
    "empire_harnais.carnet.compaction": ["MARQUE", "index", "rappel", "Relecture"],
    "empire_harnais.carnet.fumee": ["Fumee", "fumer"],
    "empire_harnais.carnet.recette": [
        "STATUTS", "nouveau", "controler_registre", "proposer", "valider", "rejeter",
        "accepter", "bilan", "lire_registre", "ecrire_registre",
    ],
}  # fmt: skip


@pytest.mark.parametrize("module", sorted(NOMS))
def test_v26_1_chaque_module_porte_ses_noms(module):
    m = charger(module)
    manquants = [n for n in NOMS[module] if not hasattr(m, n)]
    assert manquants == [], f"{module} : noms absents {manquants}"


def test_v26_1_les_valeurs_des_noms():
    ctx = charger("empire_harnais.routines.contexte")
    assert ctx.SOURCE == "empire_contexte"
    assert ctx.SORTE_RELEVE == "releve_contexte"
    assert ctx.SORTE_REMPLISSAGE == "remplissage"
    arr = charger("empire_harnais.routines.arrets")
    assert tuple(arr.PILE) == (
        "alerte_general",
        "enlisement_arret",
        "enlisement_reconception",
        "enlisement_releve",
        "contexte_releve",
        "relance",
    )
    rel = charger("empire_harnais.routines.relance")
    assert rel.SOURCE == "empire_relance"
    assert tuple(rel.SORTES) == ("relance", "refus_apres_relance", "relance_impossible")
    cd = charger("empire_harnais.routines.cartes_datees")
    assert (cd.SOURCE, cd.SORTE, cd.SORTE_GAREE) == (
        "empire_cartes_datees",
        "carte_datee",
        "garee",
    )
    assert charger("empire_harnais.routines.remontees").SORTE == "alerte_general"
    assert charger("empire_harnais.routines.coordination").SORTE == "coordination"
    assert charger("empire_harnais.carnet.compaction").MARQUE == "Après compaction :"
    assert tuple(charger("empire_harnais.carnet.recette").STATUTS) == (
        "en_echec",
        "propose",
        "tenu",
    )


# ---------------------------------------------------------------- V26-2, la mesure


def test_v26_2_seules_les_compactions_summarize_comptent(ctx, scene):
    compactions(scene, "t_a", 2)
    compactions(scene, "t_a", 3, sorte="prune_tool_results")
    compactions(scene, "t_a", 1, sorte="micro_summarize")
    m = ctx.mesurer(scene.reglages, {"t_a": "default"})
    assert m["t_a"].compactions == 2


def test_v26_2_les_jetons_du_dernier_appel(ctx, scene):
    appel(scene, "t_a", 1000)
    appel(scene, "t_a", 4321)
    appel(scene, "t_b", 99999)
    m = ctx.mesurer(scene.reglages, {"t_a": "default"})
    assert m["t_a"].tokens == 4321
    assert set(m) == {"t_a"}


def test_v26_2_une_ligne_d_un_autre_board_ne_compte_pas(ctx, scene):
    compactions(scene, "t_a", 2, board="autre")
    compactions(scene, "t_a", 1, board="default")
    appel(scene, "t_a", 777, board="autre")
    m = ctx.mesurer(scene.reglages, {"t_a": "default"})
    assert m["t_a"].compactions == 1 and m["t_a"].tokens is None


def test_v26_2_sans_flux_zero_et_rien(ctx, scene):
    m = ctx.mesurer(scene.reglages, {"t_a": "default", "t_b": "default"})
    assert m["t_a"] == ctx.Mesure(compactions=0, tokens=None)
    assert m["t_b"].compactions == 0 and m["t_b"].tokens is None


def test_v26_2_une_ligne_illisible_ne_leve_pas(ctx, scene):
    compactions(scene, "t_a", 1)
    fichier = sorted(scene.flux.glob("*.jsonl"))[0]
    with fichier.open("a", encoding="utf-8") as f:
        f.write("pas du json\n")
    assert ctx.mesurer(scene.reglages, {"t_a": "default"})["t_a"].compactions == 1


# ---------------------------------------------------------------- V26-3, la relève


def test_v26_3_au_seuil_la_releve_de_contexte(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne="veilleur")
    compactions(scene, "t_a", 2)
    d = Doublure()
    p = passer(ctx, scene.reglages, executer=d)
    (acte,) = actes_de(p)
    assert acte.sorte == "releve_contexte" and acte.fait is True
    assert acte.cle == "contexte-releve:default:t_a"
    assert acte.carte == "t_a" and acte.board == "default"
    assert acte.carte_neuve == "t_neuve1"
    assert d.verbes() == ["create", "block"]
    creer, bloquer = d.appels
    assert creer[:8] == [*PREFIXE, "default", "create", "Relève de t_a (contexte)"]
    assert apres(creer, "--assignee") == "veilleur" and "--triage" not in creer
    assert apres(creer, "--idempotency-key") == "contexte-releve:default:t_a"
    assert creer[-1] == "--json"
    assert bloquer[:8] == [*PREFIXE, "default", "block", "t_a"]
    assert len(bloquer) == 9 and bloquer[8].strip()


def test_v26_3_le_corps_de_la_carte_neuve(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    d = Doublure()
    passer(ctx, scene.reglages, executer=d)
    corps = apres(d.appels[0], "--body")
    assert len(corps) <= 2000
    assert corps.startswith("But :")
    assert "État :" in corps and "2 compactions" in corps
    assert "Consigne :" in corps and "prise de poste" in corps
    assert "t_a" in corps
    assert str(CARNET.chemin_carnet("t_a", scene.reglages)) in corps


def test_v26_3_l_alerte_nomme_la_carte_neuve(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    p = passer(ctx, scene.reglages, executer=Doublure())
    (alerte,) = alertes_de(p)
    assert E.alerte_valide(alerte) == alerte
    assert alerte["niveau"] == "N3" and alerte["sorte"] == "releve_contexte"
    assert alerte["source"] == "empire_contexte"
    assert alerte["carte"] == "t_a" and alerte["board"] == "default"
    assert "t_neuve1" in alerte["texte"]


def test_v26_3_sans_assigne_au_triage(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running", assigne=None)
    compactions(scene, "t_a", 2)
    d = Doublure()
    passer(ctx, scene.reglages, executer=d)
    assert "--triage" in d.appels[0] and "--assignee" not in d.appels[0]


@pytest.mark.parametrize("statut", ["blocked", "triage", "todo"])
def test_v26_3_une_carte_non_active_n_est_pas_bloquee(ctx, scene, statut):
    t = scene.tableau()
    t.carte("t_a", statut=statut)
    compactions(scene, "t_a", 2)
    d = Doublure()
    p = passer(ctx, scene.reglages, executer=d)
    assert d.verbes() == ["create"]
    assert actes_de(p)[0].fait is True


def test_v26_3_sous_le_seuil_rien(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 1)
    p = passer(ctx, scene.reglages, executer=interdit)
    assert actes_de(p) == [] and alertes_de(p) == []


def test_v26_3_le_seuil_a_deux_valeurs(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    trois = avec(scene, {"long_cours": {"contexte": {"compactions_avant_releve": 3}}})
    assert actes_de(passer(ctx, trois, executer=interdit)) == []
    compactions(scene, "t_a", 1)
    d = Doublure()
    p = passer(ctx, trois, executer=d)
    assert [a.sorte for a in actes_de(p)] == ["releve_contexte"]
    assert "3 compactions" in apres(d.appels[0], "--body")


# ---------------------------------------------------------------- V26-4, le remplissage


def test_v26_4_le_remplissage_au_seuil_alerte_une_fois(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    appel(scene, "t_a", 250000)
    p = passer(ctx, scene.reglages, executer=interdit)
    assert actes_de(p) == []
    (alerte,) = alertes_de(p)
    assert alerte["niveau"] == "N4" and alerte["sorte"] == "remplissage"
    assert alerte["source"] == "empire_contexte" and alerte["carte"] == "t_a"
    assert "250000" in alerte["texte"]
    assert E.alerte_valide(alerte) == alerte
    second = passer(ctx, scene.reglages, memoire=p.memoire, executer=interdit)
    assert alertes_de(second) == []


def test_v26_4_le_seuil_des_jetons_a_deux_valeurs_et_null(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    appel(scene, "t_a", 5000)
    assert alertes_de(passer(ctx, scene.reglages, executer=interdit)) == []
    bas = avec(scene, {"long_cours": {"contexte": {"alerte_tokens": 1000}}})
    (alerte,) = alertes_de(passer(ctx, bas, executer=interdit))
    assert "5000" in alerte["texte"]
    nul = avec(scene, {"long_cours": {"contexte": {"alerte_tokens": None}}})
    appel(scene, "t_a", 900000)
    assert alertes_de(passer(ctx, nul, executer=interdit)) == []


def test_v26_4_a_blanc_le_remplissage_alerte_encore(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    appel(scene, "t_a", 300000)
    blanc = avec(scene, {"enlisement": {"agir": False}})
    (alerte,) = alertes_de(passer(ctx, blanc, executer=interdit))
    assert alerte["sorte"] == "remplissage"


# ---------------------------------------------------------------- V26-5, les règles communes


def test_v26_5_un_acte_fait_ne_se_refait_pas(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    p = passer(ctx, scene.reglages, executer=Doublure())
    second = passer(ctx, scene.reglages, memoire=p.memoire, executer=interdit)
    assert actes_de(second) == [] and alertes_de(second) == []


def test_v26_5_deux_passages_a_memoire_vide_rendent_les_memes_commandes(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    d1, d2 = Doublure(), Doublure()
    passer(ctx, scene.reglages, executer=d1)
    passer(ctx, scene.reglages, executer=d2)
    assert d1.appels == d2.appels


def test_v26_5_la_memoire_recue_reste_et_la_rendue_est_du_json(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    recue = {"faits": [], "autre": {"x": 1}}
    gardee = copy.deepcopy(recue)
    p = passer(ctx, scene.reglages, memoire=recue, executer=Doublure())
    assert recue == gardee
    json.dumps(p.memoire)


def test_v26_5_a_blanc_puis_pour_de_bon(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    blanc = avec(scene, {"enlisement": {"agir": False}})
    p = passer(ctx, blanc, executer=interdit)
    (acte,) = actes_de(p)
    assert acte.fait is False and len(acte.commandes) == 2
    (alerte,) = alertes_de(p)
    assert alerte["texte"].startswith("À blanc")
    encore = passer(ctx, blanc, memoire=p.memoire, executer=interdit)
    assert alertes_de(encore) == []
    d = Doublure()
    vrai = passer(ctx, scene.reglages, memoire=encore.memoire, executer=d)
    assert [a.fait for a in actes_de(vrai)] == [True]
    assert d.verbes() == ["create", "block"]


def test_v26_5_un_echec_alerte_une_fois_et_se_refait(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    d = Doublure(echecs={"create": 1})
    p = passer(ctx, scene.reglages, executer=d)
    (acte,) = actes_de(p)
    assert acte.fait is False
    (alerte,) = alertes_de(p)
    assert alerte["niveau"] == "N2" and alerte["sorte"] == "acte_echoue"
    d2 = Doublure(echecs={"create": 1})
    p2 = passer(ctx, scene.reglages, memoire=p.memoire, executer=d2)
    assert d2.verbes() == ["create"] and alertes_de(p2) == []
    d3 = Doublure()
    p3 = passer(ctx, scene.reglages, memoire=p2.memoire, executer=d3)
    assert [a.fait for a in actes_de(p3)] == [True]
    assert apres(d3.appels[0], "--idempotency-key") == "contexte-releve:default:t_a"


def test_v26_5_un_create_sans_id_est_un_echec(ctx, scene):
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    d = Doublure(sortie_create="pas du json")
    p = passer(ctx, scene.reglages, executer=d)
    assert actes_de(p)[0].fait is False
    assert [a["sorte"] for a in alertes_de(p)] == ["acte_echoue"]


def test_v26_5_ni_campagne_ni_carte_close(ctx, scene):
    t = scene.tableau()
    t.carte("t_close", statut="done")
    t.carte("t_archive", statut="archived")
    compactions(scene, "t_close", 5)
    compactions(scene, "t_archive", 5)
    c = scene.tableau("chantier")
    c.carte("t_camp", statut="running")
    compactions(scene, "t_camp", 5)
    appel(scene, "t_camp", 900000)
    reg = avec(scene, {"boards": {"campagne": "chantier"}})
    lus = lus_de(reg, boards=("default", "chantier"), campagne=("chantier",))
    p = passer(ctx, reg, executer=interdit, lus=lus)
    assert actes_de(p) == [] and alertes_de(p) == []


# ---------------------------------------------------------------- V26-6, la compaction déclarée


def test_v26_6_les_feuilles_attendues_par_defaut(ctx, scene):
    assert ctx.compaction_attendue(scene.reglages) == {
        "compression.enabled": True,
        "compression.tail_mode": "lean",
    }


def test_v26_6_les_feuilles_a_deux_valeurs(ctx, scene):
    reg = avec(
        scene,
        {"hermes": {"compression": {"tail_mode": "legacy", "threshold": 0.6}}},
    )
    assert ctx.compaction_attendue(reg) == {
        "compression.enabled": True,
        "compression.tail_mode": "legacy",
        "compression.threshold": 0.6,
    }
    off = avec(scene, {"hermes": {"compression": {"enabled": False}}})
    assert ctx.compaction_attendue(off)["compression.enabled"] is False


@pytest.mark.parametrize(
    "cle,valeur",
    [
        ("enabled", "oui"),
        ("tail_mode", "court"),
        ("threshold", 0),
        ("threshold", 1.5),
        ("threshold", True),
    ],
)
def test_v26_6_une_valeur_hors_forme_est_refusee(ctx, scene, cle, valeur):
    reg = avec(scene, {"hermes": {"compression": {cle: valeur}}})
    with pytest.raises(ReglagesInvalides) as refus:
        ctx.compaction_attendue(reg)
    assert f"hermes.compression.{cle}" in str(refus.value)


def test_v26_6_les_ecarts_d_un_profil(ctx, scene):
    juste = {"compression": {"enabled": True, "tail_mode": "lean"}}
    assert ctx.ecarts_compaction(scene.reglages, juste) == []
    absent = ctx.ecarts_compaction(scene.reglages, {"compression": {"enabled": True}})
    assert len(absent) == 1 and "compression.tail_mode" in absent[0]
    autre = ctx.ecarts_compaction(
        scene.reglages, {"compression": {"enabled": True, "tail_mode": "legacy"}}
    )
    assert len(autre) == 1 and "compression.tail_mode" in autre[0]
    assert "legacy" not in autre[0] and "lean" not in autre[0]
    vide = ctx.ecarts_compaction(scene.reglages, {})
    assert len(vide) == 2

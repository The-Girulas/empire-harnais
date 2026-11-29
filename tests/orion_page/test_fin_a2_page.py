"""A2, la page rendue dans l'hôte simulé : A2-1 (le contrat du plugin), A2-3 (la lecture),
A2-4 (l'effet d'abord), A2-5 (le contenu), A2-6 (chiffre par chiffre), A2-7 (la fraîcheur),
A2-8 (le bandeau par source coupée), A2-9 (l'instantané injoignable), A2-10 (rien du registre
personnel), A2-11 (le texte reste du texte). Spécification :
[source privée]."""

from __future__ import annotations

import copy
import json
import re
from typing import Any

import pytest

from .conftest import (
    CHIFFRES_ATTENDUS,
    DEFAUTS,
    PRINCIPAL,
    SENTINELLE,
    TITRE_PIEGE,
    WIDGETS,
    age_texte,
    attr,
    avec_page,
    bandeaux,
    chiffres,
    chiffres_attendus,
    entier,
    fraicheur,
    instantane_complet,
    lancer,
    noeuds,
    rendre,
    resoudre,
    sans_erreur,
    statut_attendu,
    texte,
    widget,
    widgets,
)


def vue(sortie: dict[str, Any]) -> dict[str, Any]:
    return sortie["captures"]["vue"]


# A2-1, le contrat du plugin.


def test_a2_1_le_plugin_se_declare() -> None:
    sortie = rendre(instantane_complet(), 1440)
    assert sortie["plugin"]["id"] == "orion"
    assert sortie["plugin"]["a_register"] is True
    assert not sortie["imports_refuses"], sortie["imports_refuses"]


def test_a2_1_une_page_et_son_entree_de_barre() -> None:
    sortie = rendre(instantane_complet(), 1440)
    routes = [c for c in sortie["contributions"] if c["area"] == "routes"]
    navs = [c for c in sortie["contributions"] if c["area"] == "sidebar.nav"]
    assert any(
        c["a_render"] and (c["data"] or {}).get("path") == "/orion" for c in routes
    ), routes
    assert any(
        (c["data"] or {}).get("path") == "/orion"
        and str((c["data"] or {}).get("label") or "").strip()
        for c in navs
    ), navs


# A2-3, la lecture.


def test_a2_3_une_seule_voie_de_donnees_en_lecture() -> None:
    sortie = rendre(instantane_complet(), 1440)
    appels = sortie["appels_rest"]
    assert appels, "la page ne lit pas l'instantané"
    for a in appels:
        assert a["methode"].upper() == "GET", a
        assert a["chemin"].split("?")[0] == "/instantane", a
    assert not sortie["appels_fetch"], sortie["appels_fetch"]
    assert not sortie["appels_host"], sortie["appels_host"]


def intervalle_ok(sortie: dict[str, Any], plafond_s: int) -> bool:
    valeurs = [
        r["refetchInterval"]
        for r in sortie["requetes"]
        if isinstance(r["refetchInterval"], (int, float))
    ]
    valeurs += sortie["intervalles"]
    return any(5000 <= v <= plafond_s * 1000 for v in valeurs)


def test_a2_3_le_rafraichissement_par_defaut() -> None:
    sortie = rendre(instantane_complet(), 1440)
    assert intervalle_ok(sortie, DEFAUTS["rafraichir_s"]), (
        sortie["requetes"],
        sortie["intervalles"],
    )


def test_a2_3_le_rafraichissement_suit_le_reglage() -> None:
    sortie = rendre(avec_page({"rafraichir_s": 20}), 1440)
    assert intervalle_ok(sortie, 20), (sortie["requetes"], sortie["intervalles"])


# A2-4, l'effet d'abord.


def test_a2_4_les_huit_widgets_une_fois_chacun() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    ids = [attr(w, "data-widget") for w in widgets(v)]
    assert sorted(ids) == sorted(WIDGETS), ids


def test_a2_4_l_effet_d_abord() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    ws = widgets(v)
    assert attr(ws[0], "data-widget") == "effet", [attr(w, "data-widget") for w in ws]
    effet = ws[0]
    assert entier(attr(effet, "data-rangee")) == 0
    assert all(entier(attr(w, "data-rangee")) > 0 for w in ws[1:]), (
        "l'effet est seul sur sa rangée"
    )


def test_a2_4_le_burn_up_est_dessine() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    effet = widget(v, "effet")
    assert any(n["t"] == "svg" for n in noeuds(effet)), (
        "aucun graphique svg dans l'effet"
    )


# A2-5, le contenu.


def test_a2_5_ce_qui_attend_le_principal() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    t = texte(widget(v, "attente"))
    assert PRINCIPAL in t, t[:500]
    for e in inst["sections"]["attente"]["donnees"]["elements"]:
        assert e["titre"] in t, e["titre"]


def test_a2_5_quetes_campagnes_projets() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    t = texte(widget(v, "quetes"))
    for e in inst["sections"]["quetes"]["donnees"]["elements"]:
        assert e["titre"] in t, e["titre"]


def test_a2_5_les_cartes_et_la_porte_qui_retient_leur_cloture() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    t = texte(widget(v, "cartes"))
    for e in inst["sections"]["cartes"]["donnees"]["elements"]:
        assert e["titre"] in t, e["titre"][:60]
        if e["porte"]:
            assert e["porte"]["nom"] in t, e["porte"]["nom"]
            assert e["porte"]["manque"] in t, e["porte"]["manque"]


def test_a2_5_le_travail_par_agent() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    t = texte(widget(v, "travail"))
    for a in inst["sections"]["travail"]["donnees"]["agents"]:
        assert a["profil"] in t, a["profil"]


# A2-6, chiffre par chiffre.


def test_a2_6_chaque_chiffre_attendu_est_affiche_tel_quel() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    vus: dict[str, str] = {}
    for n in chiffres(v["arbre"]):
        chemin = str(attr(n, "data-chiffre"))
        vus[chemin] = re.sub(r"\D", "", texte(n))
    manquants = [c for c in CHIFFRES_ATTENDUS if c not in vus]
    assert not manquants, f"chiffres absents : {manquants}"
    for c in CHIFFRES_ATTENDUS:
        attendu = chiffres_attendus(resoudre(inst, c), c)
        assert vus[c] == attendu, f"{c} : affiché {vus[c]!r}, attendu {attendu!r}"


def test_a2_6_aucun_chiffre_invente() -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    for n in chiffres(v["arbre"]):
        chemin = str(attr(n, "data-chiffre"))
        try:
            valeur = resoudre(inst, chemin)
        except (KeyError, IndexError, ValueError, TypeError):
            pytest.fail(f"data-chiffre {chemin!r} ne se trouve pas dans l'instantané")
        assert isinstance(valeur, (int, float)) and not isinstance(valeur, bool), chemin
        assert re.sub(r"\D", "", texte(n)) == chiffres_attendus(valeur, chemin), chemin


def test_a2_6_le_chiffre_est_dans_son_widget() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    for w in widgets(v):
        ident = attr(w, "data-widget")
        for n in chiffres(w):
            assert str(attr(n, "data-chiffre")).split(".")[0] == ident, (
                ident,
                attr(n, "data-chiffre"),
            )


# A2-7, la fraîcheur de chaque widget.


@pytest.mark.parametrize("ident", WIDGETS)
def test_a2_7_la_fraicheur_de_chaque_widget(ident: str) -> None:
    inst = instantane_complet()
    v = vue(rendre(inst, 1440))
    f = fraicheur(widget(v, ident))
    statut, age = statut_attendu(inst, ident, DEFAUTS["perimee_apres_s"])
    assert attr(f, "data-fraicheur") == statut, (
        ident,
        attr(f, "data-fraicheur"),
        statut,
    )
    t = texte(f)
    assert age is not None
    assert any(forme in t for forme in age_texte(age)), (ident, t, age_texte(age))


def test_a2_7_le_seuil_de_peremption_suit_le_reglage() -> None:
    inst = avec_page({"perimee_apres_s": 300})
    v = vue(rendre(inst, 1440))
    assert attr(fraicheur(widget(v, "pulse")), "data-fraicheur") == "perimee"
    assert attr(fraicheur(widget(v, "effet")), "data-fraicheur") == "ok"
    v2 = vue(rendre(instantane_complet(), 1440))
    assert attr(fraicheur(widget(v2, "pulse")), "data-fraicheur") == "ok"


# A2-8, un bandeau par source coupée.


def coupe(inst: dict[str, Any], *cles: str) -> dict[str, Any]:
    inst = copy.deepcopy(inst)
    for cle in cles:
        inst["sources"][cle].update(
            {"statut": "coupee", "lu_a": None, "erreur": "lecture impossible"}
        )
        for s in inst["sections"].values():
            if s["sources"] == [cle]:
                s["donnees"] = None
    return inst


def test_a2_8_une_source_coupee_un_bandeau() -> None:
    v = vue(rendre(coupe(instantane_complet(), "tableau"), 1440))
    bs = bandeaux(v)
    assert [attr(b, "data-bandeau") for b in bs] == ["tableau"], [
        attr(b, "data-bandeau") for b in bs
    ]
    assert "Tableau" in texte(bs[0])


def test_a2_8_deux_sources_coupees_deux_bandeaux() -> None:
    v = vue(rendre(coupe(instantane_complet(), "tableau", "costtrack"), 1440))
    assert sorted(attr(b, "data-bandeau") for b in bandeaux(v)) == [
        "costtrack",
        "tableau",
    ]


def test_a2_8_les_bandeaux_en_tete_et_les_widgets_restent() -> None:
    v = vue(rendre(coupe(instantane_complet(), "tableau"), 1440))
    ordre = [
        n
        for n in noeuds(v["arbre"])
        if attr(n, "data-bandeau") is not None or attr(n, "data-widget") is not None
    ]
    premier_widget = next(
        i for i, n in enumerate(ordre) if attr(n, "data-widget") is not None
    )
    assert all(attr(n, "data-bandeau") is None for n in ordre[premier_widget:]), (
        "un bandeau après un widget"
    )
    ids = sorted(attr(w, "data-widget") for w in widgets(v))
    assert ids == sorted(WIDGETS), "une source coupée ne masque aucun widget"
    for ident in ("attente", "quetes", "cartes"):
        w = widget(v, ident)
        assert attr(fraicheur(w), "data-fraicheur") == "coupee", ident
        assert not chiffres(w), f"{ident} montre un chiffre d'une source coupée"


def test_a2_8_le_travail_signale_la_moitie_coupee() -> None:
    v = vue(rendre(coupe(instantane_complet(), "costtrack"), 1440))
    assert attr(fraicheur(widget(v, "travail")), "data-fraicheur") == "coupee"
    assert attr(fraicheur(widget(v, "effet")), "data-fraicheur") == "ok"


def test_a2_8_aucun_bandeau_quand_tout_va() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    assert not bandeaux(v), [attr(b, "data-bandeau") for b in bandeaux(v)]


# A2-9, l'instantané injoignable.


def test_a2_9_injoignable_un_bandeau_et_aucun_chiffre() -> None:
    sortie = rendre(None, 1440, echec_rest=True)
    v = vue(sortie)
    assert [attr(b, "data-bandeau") for b in bandeaux(v)] == ["instantane"]
    assert sorted(attr(w, "data-widget") for w in widgets(v)) == sorted(WIDGETS)
    for w in widgets(v):
        assert attr(fraicheur(w), "data-fraicheur") == "coupee", attr(w, "data-widget")
    assert not chiffres(v["arbre"]), (
        "des chiffres sans instantané : données de démonstration"
    )
    for w in widgets(v):
        hors_fraicheur = re.sub(r"\D", "", texte(w))
        de_fraicheur = re.sub(r"\D", "", texte(fraicheur(w)))
        assert len(hors_fraicheur) == len(de_fraicheur), (
            f"{attr(w, 'data-widget')} montre des chiffres sans instantané : {texte(w)[:300]}"
        )


# A2-10, rien du registre personnel.


def test_a2_10_le_personnel_n_est_qu_un_compteur() -> None:
    inst = instantane_complet()
    sortie = rendre(inst, 1440)
    brut = json.dumps(sortie["captures"], ensure_ascii=False)
    assert SENTINELLE not in brut, "un contenu du registre personnel est rendu"
    w = widget(vue(sortie), "personnel")
    assert [attr(n, "data-chiffre") for n in chiffres(w)] == ["personnel.compte"]


def test_a2_10_sans_compte_aucun_chiffre() -> None:
    inst = instantane_complet()
    inst["sections"]["personnel"]["donnees"].pop("compte")
    sortie = rendre(inst, 1440)
    assert SENTINELLE not in json.dumps(sortie["captures"], ensure_ascii=False)
    assert not chiffres(widget(vue(sortie), "personnel"))


# A2-11, le texte reste du texte.


def test_a2_11_un_titre_piege_reste_du_texte() -> None:
    v = vue(rendre(instantane_complet(), 1440))
    assert not any(
        n["t"] in ("img", "script", "iframe", "object", "embed")
        for n in noeuds(v["arbre"])
    )
    for n in noeuds(v["arbre"]):
        assert "dangerouslySetInnerHTML" not in n.get("p", {}), n["t"]
        assert not any(k.lower().startswith("onerror") for k in n.get("p", {})), n["t"]
    assert TITRE_PIEGE in texte(widget(v, "quetes"))


def test_a2_11_le_document_n_est_pas_touche() -> None:
    sortie = rendre(instantane_complet(), 1440)
    sans_erreur(sortie)
    d = sortie["document"]
    assert d["inner_html"] == 0, d
    assert d["ajouts_head"] == 0 and d["ajouts_body"] == 0, d


def test_a2_11_sans_erreur_aux_quatre_largeurs() -> None:
    sortie = lancer(
        instantane_complet(),
        [{"faire": "monter", "largeur": 1440}]
        + [{"faire": "largeur", "valeur": L} for L in (1280, 1024, 390)],
    )
    sans_erreur(sortie)

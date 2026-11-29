"""Paquet L2 de la fin : le budget de carte, l'avertissement et la clôture au plafond (R81 ;
EX-241).

Critères : [source privée] du dépôt de la campagne, L2-8 à L2-11 et L2-13 pour
l'avertissement. Les réglages passent par un dictionnaire, jamais par `charger()` ; les flux sont
synthétiques, sous `tmp_path`. Le module s'importe dans chaque test : son absence rend chaque test
rouge.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import valider as valider_flux


def lc():
    return importlib.import_module("empire_harnais.portes.longcours")


def reglages(tmp_path: Path, *, fenetre: int = 4000, **budget) -> dict:
    base = {
        "avertissement": 0.9,
        "au_plafond": "rapport_partiel",
        "campagne": None,
        "facteur_exception": 2.0,
    }
    return {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "flux": str(tmp_path / "flux"),
        },
        "budget": {**base, **budget},
        "long_cours": {"socle_instabilite_max": 0.01, "socle_niveau_min": "operation"},
        "hermes": {"constats": {"juge_fenetre_caracteres": fenetre}},
    }


def ligne_appel(carte: str, cout) -> dict:
    ligne = {
        "ts": "2026-11-18T10:00:00.000+01:00",
        "profil": "juriste",
        "type": "appel_modele",
        "carte": carte,
        "source": "post_api_request",
    }
    if cout is not None:
        ligne["cout_usd"] = cout
    return ligne


def ecrire_flux(dossier: Path, nom: str, lignes: list) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / nom
    fichier.write_text(
        "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lignes),
        encoding="utf-8",
    )
    return fichier


def partiel(
    lacunes=("la clause 7 non relue", "la jurisprudence de 2025"), *, tete=None, **meta
) -> dict:
    marque = lc().MARQUE_PARTIEL
    texte = (
        tete
        if tete is not None
        else f"{marque}\nLacunes :\n" + "\n".join(f"- {x}" for x in lacunes)
    )
    metadata = {"rapport_partiel": True, "lacunes": list(lacunes), **meta}
    return {"summary": texte, "metadata": metadata}


# ------------------------------------------------------------------ L2-8


def test_l2_8_le_budget_se_lit_en_tete_de_la_carte():
    corps = (
        "---\n"
        "patron: {etape: 7, niveau: operation}\n"
        "budget: {plafond_usd: 2.5, estimation_usd: 1.0}\n"
        "---\n"
        "Le travail.\n"
    )
    budget = lc().budget_de_carte(corps)
    assert budget["plafond_usd"] == pytest.approx(2.5)
    assert budget["estimation_usd"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    "corps",
    [
        None,
        "",
        "Le travail, sans en-tête.\n",
        "---\npatron: {etape: 7, niveau: operation}\n---\nTexte\n",
    ],
)
def test_l2_8_sans_cle_budget_rien_n_est_pose(corps):
    assert lc().budget_de_carte(corps) == {"plafond_usd": None, "estimation_usd": None}


@pytest.mark.parametrize(
    ("budget", "nomme"),
    [
        ("{plafond_usd: -1}", "plafond_usd"),
        ("{plafond_usd: beaucoup}", "plafond_usd"),
        ("{estimation_usd: -3}", "estimation_usd"),
    ],
)
def test_l2_8_un_montant_refuse_leve_et_nomme_sa_cle(budget, nomme):
    corps = (
        f"---\npatron: {{etape: 7, niveau: operation}}\nbudget: {budget}\n---\nTexte\n"
    )
    with pytest.raises(ValueError, match=nomme):
        lc().budget_de_carte(corps)


# ------------------------------------------------------------------ L2-9


def test_l2_9_la_depense_d_une_carte_se_lit_au_flux(tmp_path):
    reg = reglages(tmp_path)
    flux = tmp_path / "flux"
    ecrire_flux(
        flux, "2026-11-17.jsonl", [ligne_appel("t_a", 0.5), ligne_appel("t_b", 9.0)]
    )
    ecrire_flux(
        flux,
        "2026-11-18.jsonl",
        [
            ligne_appel("t_a", 0.25),
            {"type": "session", "carte": "t_a", "cout_usd": 50.0, "source": "x"},
        ],
    )
    (flux / "notes.txt").write_text("{pas du json", encoding="utf-8")
    assert lc().depense_de_carte("t_a", reg) == pytest.approx(0.75)
    assert lc().depense_de_carte("t_b", reg) == pytest.approx(9.0)
    assert lc().depense_de_carte("t_z", reg) == pytest.approx(0)


def test_l2_9_sans_chemins_flux_le_dossier_est_sous_l_empire(tmp_path):
    reg = reglages(tmp_path)
    reg["chemins"]["flux"] = None
    ecrire_flux(
        tmp_path / "empire" / "Flux", "2026-11-18.jsonl", [ligne_appel("t_a", 1.5)]
    )
    assert lc().depense_de_carte("t_a", reg) == pytest.approx(1.5)


def test_l2_9_un_flux_absent_rend_zero(tmp_path):
    assert lc().depense_de_carte("t_a", reglages(tmp_path)) == 0


def test_l2_9_une_ligne_illisible_leve_et_nomme_son_fichier(tmp_path):
    reg = reglages(tmp_path)
    ecrire_flux(
        tmp_path / "flux", "2026-11-18.jsonl", [ligne_appel("t_a", 1.0), "{pas du json"]
    )
    with pytest.raises(ValueError, match="2026-11-18.jsonl"):
        lc().depense_de_carte("t_a", reg)


# ------------------------------------------------------------------ L2-10


def test_l2_10_sous_le_seuil_aucun_avertissement(tmp_path):
    assert (
        lc().avertissement_budget(
            depense=1.79, plafond=2.0, reglages=reglages(tmp_path)
        )
        is None
    )


def test_l2_10_au_seuil_le_texte_dit_tout_en_tete(tmp_path):
    texte = lc().avertissement_budget(
        depense=1.8, plafond=2.0, reglages=reglages(tmp_path)
    )
    assert isinstance(texte, str)
    assert texte.startswith(lc().MARQUE_AVERTISSEMENT)
    assert len(texte) <= 2000
    assert "90 %" in texte
    assert "1.80 USD" in texte
    assert "2.00 USD" in texte
    assert "rapport partiel" in texte.lower()


def test_l2_10_un_seul_avertissement_par_carte(tmp_path):
    reg = reglages(tmp_path)
    premier = lc().avertissement_budget(depense=1.8, plafond=2.0, reglages=reg)
    assert premier
    autres = ["Un commentaire du Contrôleur.", premier]
    assert (
        lc().avertissement_budget(
            depense=1.95, plafond=2.0, reglages=reg, commentaires=autres
        )
        is None
    )
    sans = ["Un commentaire du Contrôleur.", "Rien sur le budget."]
    assert lc().avertissement_budget(
        depense=1.95, plafond=2.0, reglages=reg, commentaires=sans
    )


def test_l2_10_sans_plafond_ni_campagne_jamais_d_avertissement(tmp_path):
    assert (
        lc().avertissement_budget(
            depense=1000.0, plafond=None, reglages=reglages(tmp_path)
        )
        is None
    )


@pytest.mark.parametrize(
    ("seuil", "pourcent", "averti"), [(0.9, "90 %", False), (0.5, "50 %", True)]
)
def test_l2_10_essai_a_deux_valeurs_de_budget_avertissement(
    tmp_path, seuil, pourcent, averti
):
    reg = reglages(tmp_path, avertissement=seuil)
    texte = lc().avertissement_budget(depense=1.2, plafond=2.0, reglages=reg)
    assert (texte is not None) is averti
    au_plafond = lc().avertissement_budget(depense=2.0, plafond=2.0, reglages=reg)
    assert pourcent in au_plafond


@pytest.mark.parametrize(("campagne", "averti"), [(None, False), (1.0, True)])
def test_l2_10_essai_a_deux_valeurs_de_budget_campagne(tmp_path, campagne, averti):
    reg = reglages(tmp_path, campagne=campagne)
    texte = lc().avertissement_budget(depense=0.95, plafond=None, reglages=reg)
    assert (texte is not None) is averti


# ------------------------------------------------------------------ L2-11


def juger(
    tmp_path, arguments, *, outil="kanban_complete", depense=2.0, plafond=2.0, **reg
):
    return lc().juger_budget(
        outil=outil,
        arguments=arguments,
        depense=depense,
        plafond=plafond,
        reglages=reglages(tmp_path, **reg),
    )


def test_l2_11_sous_le_plafond_une_cloture_finie_passe(tmp_path):
    assert juger(tmp_path, {"summary": "Fait et vérifié."}, depense=1.99) == []


def test_l2_11_au_plafond_une_cloture_finie_est_refusee_et_dit_quoi_rendre(tmp_path):
    manques = juger(tmp_path, {"summary": "Fait et vérifié."}, depense=2.4)
    texte = "\n".join(manques).lower()
    assert manques
    assert "budget" in texte
    assert "2.40" in texte and "2.00" in texte
    assert "rapport partiel" in texte
    assert "lacunes" in texte


def test_l2_11_au_plafond_un_rapport_partiel_lacunes_marquees_passe(tmp_path):
    assert juger(tmp_path, partiel()) == []
    assert juger(tmp_path, partiel(), outil="kanban_request_review") == []


def test_l2_11_la_marque_se_lit_sans_egard_a_la_casse(tmp_path):
    lacunes = ["la clause 7 non relue"]
    tete = f"{lc().MARQUE_PARTIEL.swapcase()} : la clause 7 non relue"
    assert juger(tmp_path, partiel(lacunes, tete=tete)) == []


@pytest.mark.parametrize(
    "arguments",
    [
        {
            "summary": "RAPPORT PARTIEL",
            "metadata": {"rapport_partiel": True, "lacunes": []},
        },
        {
            "summary": "RAPPORT PARTIEL x",
            "metadata": {"rapport_partiel": True, "lacunes": ["  "]},
        },
        {
            "summary": "RAPPORT PARTIEL x",
            "metadata": {"rapport_partiel": "oui", "lacunes": ["x"]},
        },
        {"summary": "RAPPORT PARTIEL x", "metadata": {"lacunes": ["x"]}},
        {
            "summary": "RAPPORT PARTIEL x",
            "metadata": {"rapport_partiel": True, "lacunes": "x"},
        },
        {"summary": "RAPPORT PARTIEL x"},
    ],
)
def test_l2_11_au_plafond_un_rapport_sans_lacunes_marquees_est_refuse(
    tmp_path, arguments
):
    arguments = {
        **arguments,
        "summary": arguments["summary"].replace("RAPPORT PARTIEL", lc().MARQUE_PARTIEL),
    }
    assert juger(tmp_path, arguments)


def test_l2_11_une_lacune_absente_du_texte_juge_est_refusee(tmp_path):
    tete = f"{lc().MARQUE_PARTIEL}\nLacunes :\n- la clause 7 non relue"
    arguments = partiel(
        ["la clause 7 non relue", "la jurisprudence de 2025"], tete=tete
    )
    manques = juger(tmp_path, arguments)
    assert "la jurisprudence de 2025" in "\n".join(manques)


def test_l2_11_sans_marque_en_tete_le_rapport_est_refuse(tmp_path):
    lacunes = ["la clause 7 non relue"]
    assert juger(tmp_path, partiel(lacunes, tete="Lacunes : la clause 7 non relue"))


def test_l2_11_le_texte_juge_est_celui_de_hermes(tmp_path):
    marque = lc().MARQUE_PARTIEL
    lacunes = ["la clause 7 non relue"]
    meta = {"rapport_partiel": True, "lacunes": lacunes}
    bon = f"{marque} : la clause 7 non relue"
    # kanban_complete : le résumé s'il est donné, sinon le résultat.
    assert juger(tmp_path, {"result": bon, "metadata": meta}) == []
    assert juger(tmp_path, {"summary": "Fini.", "result": bon, "metadata": meta})
    # kanban_request_review : le résumé seul.
    assert juger(
        tmp_path, {"result": bon, "metadata": meta}, outil="kanban_request_review"
    )


@pytest.mark.parametrize(("fenetre", "passe"), [(4000, True), (100, False)])
def test_l2_11_essai_a_deux_valeurs_de_la_fenetre_du_juge(tmp_path, fenetre, passe):
    lacunes = ["la clause 7 non relue"]
    tete = (
        f"{lc().MARQUE_PARTIEL}\n"
        + "Contexte. " * 30
        + "\nLacunes : la clause 7 non relue"
    )
    assert len(tete) > 200
    assert (
        juger(tmp_path, partiel(lacunes, tete=tete), fenetre=fenetre) == []
    ) is passe


@pytest.mark.parametrize("outil", ["kanban_comment", "kanban_block", "terminal"])
def test_l2_11_hors_des_clotures_rien_n_est_juge(tmp_path, outil):
    assert juger(tmp_path, {"summary": "Fait."}, outil=outil, depense=5.0) == []


def test_l2_11_sans_plafond_la_campagne_fait_plafond(tmp_path):
    assert juger(tmp_path, {"summary": "Fait."}, plafond=None, depense=5.0) == []
    assert juger(
        tmp_path, {"summary": "Fait."}, plafond=None, depense=5.0, campagne=3.0
    )


def test_l2_11_une_valeur_refusee_de_budget_leve_l_erreur_de_budget_py(tmp_path):
    with pytest.raises(ValueError, match="budget.au_plafond"):
        juger(tmp_path, {"summary": "Fait."}, au_plafond="finie")


# ------------------------------------------------------------------ L2-13 (avertissement)


def test_l2_13_l_evenement_d_avertissement_passe_le_flux_et_ne_porte_que_des_noms(
    tmp_path,
):
    evenement = lc().evenement_avertissement("t_a1b2")
    assert evenement == {
        "type": "budget_avertissement",
        "statut": "avertissement",
        "carte": "t_a1b2",
        "source": "longcours",
    }
    assert valider_flux(evenement, reglages(tmp_path)) == []

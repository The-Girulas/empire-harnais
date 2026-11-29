"""J2, A4-8 : le coût de chaque appel entre au flux.

Critères : `[source privée]` du dépôt de la campagne, A4-8, lu avec l'arbitrage
d'A4 (`arbitrages.md`) : la table des prix ne passe par aucune clé ; elle vit dans un fichier de
données du module, lu par défaut, qu'une option `--prix <fichier>` remplace ; elle porte au moins
`meta/muse-ember` à 0,10 $ par million de jetons en entrée et 0,50 $ en sortie.

La formule est celle de Hermes (agent/usage_pricing.py:716-734 du Hermes installé) :
(entrée × prix d'entrée + cache lu × prix du cache lu + cache écrit × prix du cache écrit + sortie
× prix de sortie) / 1 000 000, en décimal, rendue à 8 décimales ; `reasoning_tokens` ne compte pas
à part ; une catégorie non nulle sans prix, ou un modèle absent : aucun coût, jamais zéro.

L'interface tirée des critères : `evaluateur.charger_table(chemin=None)` (None : la table du
module), `evaluateur.cout_appel(usage=, modele=, table=)`, et `Observateur(reglages, prix=<chemin>)`
(sans `prix` : la table du module).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
import yaml
from flux import charges_appels as ca
from flux.conftest import lignes_du_flux, reglages_pour

from empire_harnais import evaluateur
from empire_harnais.flux.crochets import Observateur

MODELE = "z-ai/glm-5.3-flash"
PRIX_FIGES = {MODELE: {"entree": 0.10, "cache_lu": 0.01, "sortie": 0.50}}
COUT_FIGE = 0.000298  # (1200 × 0,10 + 800 × 0,01 + 0 + 340 × 0,50) / 1 000 000
LUS = ("model", "provider", "usage", "api_duration")


def table(dossier: Path, prix: dict, **autres) -> Path:
    """Une table des prix synthétique : sous `prix`, chaque modèle et ses prix en dollars par
    million de jetons ; les autres clés sont ignorées."""
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "prix.yaml"
    fichier.write_text(
        yaml.safe_dump({**autres, "prix": prix}, allow_unicode=True), encoding="utf-8"
    )
    return fichier


def cout(usage: dict, modele: str, fichier: Path | None):
    return evaluateur.cout_appel(
        usage=usage, modele=modele, table=evaluateur.charger_table(fichier)
    )


# --------------------------------------------------------------------- la fonction


def test_a4_8_la_formule_de_hermes_sur_la_charge_figee(tmp_path):
    """A4-8 : entrée 1200, cache lu 800, cache écrit 0, sortie 340 ; 0,10 $, 0,01 $, 0,50 $ :
    0.000298, rendu à 8 décimales."""
    valeur = cout(ca.usage(), MODELE, table(tmp_path, PRIX_FIGES))
    assert float(valeur) == COUT_FIGE
    assert round(float(valeur), 8) == float(valeur)


def test_a4_8_les_jetons_de_raisonnement_ne_comptent_pas_a_part(tmp_path):
    """A4-8 : `reasoning_tokens` ne compte pas à part."""
    fichier = table(tmp_path, PRIX_FIGES)
    assert float(cout(ca.usage(raisonnement=90_000), MODELE, fichier)) == COUT_FIGE


def test_a4_8_le_cout_est_rendu_a_8_decimales(tmp_path):
    """A4-8 : calculé en décimal, rendu à 8 décimales (1 jeton à 0,123456789 $ le million)."""
    fichier = table(tmp_path, {"essai/a": {"entree": 0.123456789, "sortie": 1.0}})
    usage = ca.usage(entree=1, sortie=0, cache_lu=0, cache_ecrit=0)
    assert float(cout(usage, "essai/a", fichier)) == 0.00000012


def test_a4_8_un_modele_absent_n_a_aucun_cout(tmp_path):
    """A4-8 : un modèle absent de la table : aucun coût, jamais zéro."""
    fichier = table(tmp_path, {"autre/modele": {"entree": 1.0, "sortie": 1.0}})
    assert cout(ca.usage(), MODELE, fichier) is None


@pytest.mark.parametrize(
    "prix, usage",
    [
        pytest.param(
            {"entree": 0.10, "sortie": 0.50},
            ca.usage(cache_lu=800, cache_ecrit=0),
            id="cache-lu-sans-prix",
        ),
        pytest.param(
            {"entree": 0.10, "sortie": 0.50, "cache_lu": 0.01},
            ca.usage(cache_lu=0, cache_ecrit=500),
            id="cache-ecrit-sans-prix",
        ),
        pytest.param(
            {"sortie": 0.50, "cache_lu": 0.01},
            ca.usage(cache_lu=0),
            id="entree-sans-prix",
        ),
    ],
)
def test_a4_8_une_categorie_non_nulle_sans_prix_n_a_aucun_cout(tmp_path, prix, usage):
    """A4-8 : une catégorie de jetons non nulle sans prix : aucun coût, jamais zéro."""
    assert cout(usage, MODELE, table(tmp_path, {MODELE: prix})) is None


def test_a4_8_une_categorie_nulle_n_a_pas_besoin_de_prix(tmp_path):
    """A4-8 : une catégorie nulle n'exige pas de prix (ici, le cache écrit)."""
    assert (
        float(cout(ca.usage(cache_ecrit=0), MODELE, table(tmp_path, PRIX_FIGES)))
        == COUT_FIGE
    )


def test_a4_8_les_autres_cles_de_la_table_sont_ignorees(tmp_path):
    """A4-8 : les autres clés du fichier sont ignorées."""
    fichier = table(
        tmp_path,
        PRIX_FIGES,
        source="artificial_analysis",
        pondere_par_usage=True,
        fichier=None,
    )
    assert float(cout(ca.usage(), MODELE, fichier)) == COUT_FIGE


def test_a4_8_la_table_du_module_prix_muse_ember():
    """Arbitrage A4 : la table du module, lue par défaut, porte `meta/muse-ember` à 0,10 $ en
    entrée et 0,50 $ en sortie, par million de jetons."""
    usage = ca.usage(entree=1_000_000, sortie=1_000_000, cache_lu=0, cache_ecrit=0)
    assert float(cout(usage, "meta/muse-ember", None)) == 0.6


# --------------------------------------------------------------------- l'observateur


@pytest.fixture
def reglages(tmp_path) -> dict:
    return reglages_pour(tmp_path)


@pytest.fixture
def foyer(reglages, monkeypatch) -> None:
    home = Path(reglages["chemins"]["hermes"]) / "profiles" / "juriste"
    home.mkdir(parents=True)
    for nom in (
        "HERMES_KANBAN_TASK",
        "HERMES_KANBAN_BOARD",
        "HERMES_PROFILE",
        "HERMES_PROFILE_NAME",
    ):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setenv("HERMES_HOME", str(home))


def test_a4_8_la_ligne_appel_modele_recoit_son_cout(tmp_path, reglages, foyer):
    """A4-8 : la ligne `appel_modele` de `post_api_request` reçoit `cout_usd` ; `tokens_entree`
    et `tokens_sortie` ne changent pas."""
    observateur = Observateur(reglages, prix=table(tmp_path / "t", PRIX_FIGES))
    observateur.post_api_request(**ca.post_api_request())
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["cout_usd"] == COUT_FIGE
    assert (ligne["tokens_entree"], ligne["tokens_sortie"]) == (2000, 340)
    assert ligne["type"] == "appel_modele"


def test_a4_8_un_appel_de_cron_a_son_cout_comme_les_autres(tmp_path, reglages, foyer):
    """A4-8 : la même charge avec `platform` à `cron` : le même coût."""
    observateur = Observateur(reglages, prix=table(tmp_path / "t", PRIX_FIGES))
    charge = ca.post_api_request()
    charge["platform"] = "cron"
    observateur.post_api_request(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["cout_usd"] == COUT_FIGE


def test_a4_8_aucun_autre_champ_de_la_charge_n_est_lu(tmp_path, reglages, foyer):
    """A4-8 : aucun autre champ de la charge n'est lu que le modèle, le fournisseur, l'usage et
    la durée : chaque autre champ lève à la moindre lecture."""
    observateur = Observateur(reglages, prix=table(tmp_path / "t", PRIX_FIGES))
    charge = ca.post_api_request()
    for champ in [c for c in charge if c not in LUS]:
        charge[champ] = ca.Poison()
    observateur.post_api_request(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["cout_usd"] == COUT_FIGE


def test_a4_8_la_table_du_module_sert_par_defaut(reglages, foyer):
    """Arbitrage A4 : sans `prix`, l'observateur lit la table du module ; `meta/muse-ember`,
    1000 jetons en entrée et 100 en sortie, sans cache : 0.00015."""
    charge = ca.post_api_request(modele="meta/muse-ember")
    charge["usage"] = ca.usage(entree=1000, sortie=100, cache_lu=0, cache_ecrit=0)
    Observateur(reglages).post_api_request(**charge)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["cout_usd"] == 0.00015


@pytest.mark.parametrize(
    "prix",
    [
        pytest.param(
            {"autre/modele": {"entree": 1.0, "sortie": 1.0}}, id="modele-absent"
        ),
        pytest.param(
            {MODELE: {"entree": 0.10, "sortie": 0.50}}, id="cache-lu-sans-prix"
        ),
    ],
)
def test_a4_8_sans_prix_la_ligne_n_a_aucun_cout(tmp_path, reglages, foyer, prix):
    """A4-8 : modèle absent, ou 800 jetons de cache lu sans prix de cache lu : aucun `cout_usd`,
    et la ligne garde ses jetons."""
    Observateur(reglages, prix=table(tmp_path / "t", prix)).post_api_request(
        **ca.post_api_request()
    )
    (ligne,) = lignes_du_flux(reglages)
    assert "cout_usd" not in ligne
    assert (ligne["tokens_entree"], ligne["tokens_sortie"]) == (2000, 340)


def test_a4_8_une_table_illisible_ne_donne_aucun_cout_et_le_dit_une_fois(
    tmp_path, reglages, foyer, caplog
):
    """A4-8 : une table illisible : aucun coût, et le journal le dit une fois
    (flux/crochets.py:221-239), sur deux appels ; les lignes gardent leurs jetons."""
    illisible = tmp_path / "illisible.yaml"
    illisible.write_text("prix: {meta/muse-ember: [\n", encoding="utf-8")
    caplog.set_level(logging.WARNING)
    observateur = Observateur(reglages, prix=illisible)
    observateur.post_api_request(**ca.post_api_request())
    observateur.post_api_request(**ca.post_api_request())
    lignes = lignes_du_flux(reglages)
    assert len(lignes) == 2
    for ligne in lignes:
        assert "cout_usd" not in ligne
        assert (ligne["tokens_entree"], ligne["tokens_sortie"]) == (2000, 340)
    assert len([r for r in caplog.records if r.levelno >= logging.WARNING]) == 1

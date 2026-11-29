"""A3-1 · L'intensité d'une carte : un test par alinéa.

Interface : `lire_fiche(corps) -> dict` rend la table `controle:` de l'en-tête YAML du corps ;
`intensite(fiche, reglages, *, releve=True) -> int` rend l'intensité de 0 à 3. Un refus lève
`ValueError` (ou une sous-classe), dont le message nomme ce qui est refusé.
"""

from __future__ import annotations

import pytest

from .aides import corps, fiche, routine_passage


# ---------------------------------------------------------------- A3-1, alinéa 1 : la fiche


def test_a3_1_la_fiche_se_lit_sous_controle_a_cote_de_patron(controle):
    """A3-1 : la fiche se lit dans l'en-tête YAML du corps, sous `controle:`, à côté de `patron:`."""
    attendue = fiche("livrable", genre="code", intensite=2)
    texte = corps(attendue, patron={"etape": 7, "niveau": "Quete"})
    assert controle.lire_fiche(texte) == attendue


def test_a3_1_la_fiche_porte_ses_champs(controle):
    """A3-1 : categorie, intensite, phase, zone_dangereuse, genre et criteres se relisent."""
    attendue = fiche(
        "routine", phase="passage", zone_dangereuse=True, genre="livrable_client"
    )
    lue = controle.lire_fiche(corps(attendue))
    for champ in ("categorie", "phase", "zone_dangereuse", "genre", "criteres"):
        assert lue[champ] == attendue[champ]


@pytest.mark.parametrize(
    "texte",
    [
        "# Une carte sans en-tête\n",
        "---\npatron: {etape: 2, niveau: Eclair}\n---\n# sans controle\n",
        "---\ncontrole: [illisible\n---\n",
    ],
    ids=["sans-entete", "sans-controle", "yaml-illisible"],
)
def test_a3_1_une_fiche_absente_ou_illisible_est_refusee(controle, texte):
    """A3-1 : sans table `controle:` lisible dans l'en-tête, la fiche est refusée."""
    with pytest.raises(ValueError):
        controle.lire_fiche(texte)


# ---------------------------------------------------------------- A3-1, alinéa 2 : la table


def test_a3_1_sans_intensite_la_categorie_prend_la_table(controle, reglages):
    """A3-1 : sans `intensite`, la catégorie prend `controle.intensite_defaut.<categorie>`."""
    for categorie, attendue in reglages["controle"]["intensite_defaut"].items():
        if categorie == "routine":
            continue
        assert controle.intensite(fiche(categorie), reglages) == attendue, categorie


def test_a3_1_une_routine_prend_creation_ou_passage_selon_sa_phase(controle, reglages):
    """A3-1 (EX-154) : `routine` prend `controle.routine.creation` ou `.passage` selon `phase`."""
    assert controle.intensite(fiche("routine", phase="creation"), reglages) == 2
    assert controle.intensite(fiche("routine", phase="passage"), reglages) == 1


def test_a3_1_une_categorie_absente_de_la_table_est_refusee_nommee(controle, reglages):
    """A3-1 : une catégorie absente de la table est refusée, nommée."""
    with pytest.raises(ValueError, match="categorie_inconnue"):
        controle.intensite(fiche("categorie_inconnue"), reglages)


# ---------------------------------------------------------------- A3-1, alinéa 3 : le classement


def test_a3_1_l_intensite_fixee_au_classement_prime_sur_la_table(controle, reglages):
    """A3-1 : une `intensite` fixée au classement prime sur la table."""
    assert controle.intensite(fiche("livrable", intensite=0), reglages) == 0
    assert controle.intensite(fiche("eclair_reversible", intensite=3), reglages) == 3
    assert controle.intensite(routine_passage(intensite=2), reglages) == 2


@pytest.mark.parametrize("hors", [4, -1, 7])
def test_a3_1_une_intensite_hors_de_0_a_3_est_refusee(controle, reglages, hors):
    """A3-1 : une `intensite` hors de 0 à 3 est refusée."""
    with pytest.raises(ValueError):
        controle.intensite(fiche("livrable", intensite=hors), reglages)


# ---------------------------------------------------------------- A3-1, alinéa 4 : les critères


@pytest.mark.parametrize("texte", [None, "", "   "], ids=["absent", "vide", "blanc"])
def test_a3_1_un_critere_sans_texte_rend_intensite_non_justifiee(
    controle, reglages, texte
):
    """A3-1 : un critère de `controle.criteres_intensite` sans texte non vide rend la fiche
    « intensité non justifiée », avec le nom du critère."""
    f = fiche("livrable")
    if texte is None:
        del f["criteres"]["nouveaute"]
    else:
        f["criteres"]["nouveaute"] = texte
    with pytest.raises(ValueError, match="intensité non justifiée") as refus:
        controle.intensite(f, reglages)
    assert "nouveaute" in str(refus.value)


def test_a3_1_une_fiche_complete_est_justifiee(controle, reglages):
    """A3-1 : chaque critère a son texte, la fiche est acceptée."""
    assert controle.intensite(fiche("livrable"), reglages) == 2


# ---------------------------------------------------------------- A3-1, alinéa 5 : non relevé


def test_a3_1_un_profil_non_releve_ne_recoit_pas_plus_que_le_plafond(
    controle, reglages
):
    """A3-1 (EX-138) : pour un profil non relevé, une intensité au-dessus de
    `controle.intensite_max_bot_non_releve` est refusée, avec sa raison."""
    with pytest.raises(ValueError, match="(?i)relev") as refus:
        controle.intensite(fiche("livrable"), reglages, releve=False)
    assert str(refus.value).strip()


def test_a3_1_un_profil_non_releve_garde_l_intensite_sous_le_plafond(
    controle, reglages
):
    """A3-1 : sous le plafond, la carte d'un profil non relevé garde son intensité."""
    assert controle.intensite(routine_passage(), reglages, releve=False) == 1
    assert controle.intensite(fiche("eclair_reversible"), reglages, releve=False) == 0


def test_a3_1_un_profil_releve_n_a_pas_ce_plafond(controle, reglages):
    """A3-1 : le plafond ne vise que le profil que l'appelant dit non relevé."""
    assert controle.intensite(fiche("irreversible"), reglages, releve=True) == 3

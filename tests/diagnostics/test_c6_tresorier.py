"""C6-10 : le Trésorier, l'équilibre du grand livre, sur un sous-ensemble du journal hledger.

Spécification : `[source privée]`. Les règles d'équilibre sont
celles de `hledger help journal` (hledger 1.52.3), sections « Postings », « Costs » et
« Transaction balancing ».
"""

from __future__ import annotations

import pytest

from .montage import avis, codes, numero

ENTETE_SAIN = "2026-01-15 * Loyer de janvier"
SAIN = f"""; journal d'essai
account actifs:banque

{ENTETE_SAIN}
    charges:loyer          800,00 EUR
    actifs:banque         -800,00 EUR
"""


def juger(tmp_path, texte, nom="compta.journal"):
    return avis("tresorier", tmp_path / nom, texte)


def test_c6_10_une_ecriture_equilibree_est_muette(tmp_path):
    assert juger(tmp_path, SAIN) == []


def test_c6_10_une_ecriture_desequilibree_est_signalee(tmp_path):
    entete = "2026-01-20 Courses"
    texte = (
        SAIN
        + f"\n{entete}\n    charges:alimentation    42.50 €\n    actifs:banque          -40.00 €\n"
    )
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["ligne"], a["objet"]) for a in trouve] == [
        ("ecriture_desequilibree", numero(texte, entete), entete)
    ]
    assert "€" in trouve[0]["message"]
    assert "2.5" in trouve[0]["message"].replace(",", ".")


@pytest.mark.parametrize("separateur", ["2026/03/10", "2026.03.10", "2026-3-1"])
def test_c6_10_les_formes_de_la_date_d_en_tete(tmp_path, separateur):
    texte = (
        f"{separateur} Achat\n    charges:frais   12 EUR\n    actifs:banque  -10 EUR\n"
    )
    assert codes(juger(tmp_path, texte)) == ["ecriture_desequilibree"]


def test_c6_10_statut_code_et_date_secondaire_dans_l_en_tete(tmp_path):
    entete = "2026-03-09=2026-03-11 ! (42) Facture"
    texte = f"{entete}\n    charges:frais   12 EUR\n    actifs:banque  -10 EUR\n"
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["objet"]) for a in trouve] == [
        ("ecriture_desequilibree", entete)
    ]


def test_c6_10_un_seul_poste_sans_montant_equilibre(tmp_path):
    texte = "2026-03-03 Un poste calculé\n    charges:frais     12 EUR\n    charges:taxes      2.40 USD\n    actifs:banque\n"
    assert juger(tmp_path, texte) == []


def test_c6_10_deux_postes_sans_montant(tmp_path):
    entete = "2026-03-04 Deux postes vides"
    texte = f"{entete}\n    charges:frais     12 EUR\n    actifs:banque\n    actifs:caisse\n"
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["ligne"], a["objet"]) for a in trouve] == [
        ("montants_manquants", 1, entete)
    ]


def test_c6_10_deux_devises_sans_cout_ne_s_equilibrent_pas(tmp_path):
    texte = "2026-02-02 Change implicite\n    actifs:dollars        100 USD\n    actifs:banque         -90 EUR\n"
    trouve = juger(tmp_path, texte)
    assert codes(trouve) == ["ecriture_desequilibree"]
    assert "USD" in trouve[0]["message"] and "EUR" in trouve[0]["message"]


@pytest.mark.parametrize(
    "postes",
    [
        "    actifs:dollars        100 USD @ 0.90 EUR\n    actifs:banque        -90.00 EUR\n",
        "    actifs:dollars       -100 USD @@ 90 EUR\n    actifs:banque          90 EUR\n",
        "    actifs:dollars        100 USD @@ 90 EUR\n    actifs:banque         -90 EUR\n",
        "    actifs:euros        a100 @ $1.23\n    actifs:dollars     $-123\n",
    ],
)
def test_c6_10_un_cout_entre_dans_l_equilibre(tmp_path, postes):
    assert juger(tmp_path, f"2026-02-01 Change\n{postes}") == []


def test_c6_10_un_cout_faux_desequilibre(tmp_path):
    texte = "2026-02-01 Change\n    actifs:dollars        100 USD @ 0.90 EUR\n    actifs:banque        -91.00 EUR\n"
    assert codes(juger(tmp_path, texte)) == ["ecriture_desequilibree"]


def test_c6_10_la_precision_est_la_plus_haute_decimale_de_l_ecriture(tmp_path):
    fausse = "2026-03-01 Arrondi\n    charges:frais     10.005 EUR\n    actifs:banque    -10.00 EUR\n"
    juste = "2026-03-02 Même valeur\n    charges:frais     1.5 EUR\n    actifs:banque    -1.50 EUR\n"
    assert codes(juger(tmp_path, fausse)) == ["ecriture_desequilibree"]
    assert juger(tmp_path, juste) == []


@pytest.mark.parametrize(
    "a, b",
    [
        ("800,00 EUR", "-800.00 EUR"),
        ("€12", "-€12"),
        ("€12", "€-12"),
        ("EUR 12", "EUR -12"),
        ("12€", "-12 €"),
        ("+12 EUR", "-12 EUR"),
        ("$5", "$-5"),
    ],
)
def test_c6_10_les_formes_d_un_montant(tmp_path, a, b):
    texte = f"2026-03-12 Formes\n    charges:frais  {a}\n    actifs:banque  {b}\n"
    assert juger(tmp_path, texte) == []


def test_c6_10_la_tabulation_separe_le_compte_du_montant(tmp_path):
    texte = (
        "2026-03-13 Tabulations\n\tcharges:frais\t12 EUR\n\tactifs:banque\t-10 EUR\n"
    )
    assert codes(juger(tmp_path, texte)) == ["ecriture_desequilibree"]


def test_c6_10_un_compte_a_espaces_simples(tmp_path):
    texte = "2026-03-14 Espaces\n    charges:frais de dossier   12 EUR\n    actifs:compte courant     -12 EUR\n"
    assert juger(tmp_path, texte) == []


def test_c6_10_un_poste_virtuel_entre_parentheses_est_hors_du_calcul(tmp_path):
    texte = "2026-03-05 Budget\n    charges:frais     12 EUR\n    actifs:banque    -12 EUR\n    (budget:frais)   -12 EUR\n"
    assert juger(tmp_path, texte) == []


def test_c6_10_les_postes_entre_crochets_s_equilibrent_entre_eux(tmp_path):
    juste = (
        "2026-03-06 Réserve\n    charges:frais     12 EUR\n    actifs:banque    -12 EUR\n"
        "    [reserve:travaux]   50 EUR\n    [actifs:banque]    -50 EUR\n"
    )
    faux = juste.replace("-50 EUR", "-40 EUR")
    assert juger(tmp_path, juste) == []
    assert codes(juger(tmp_path, faux)) == ["ecriture_desequilibree"]


def test_c6_10_les_crochets_ne_compensent_pas_les_postes_reels(tmp_path):
    texte = "2026-03-06 Mélange\n    charges:frais     12 EUR\n    [actifs:banque]  -12 EUR\n"
    assert codes(juger(tmp_path, texte)) == ["ecriture_desequilibree"]


def test_c6_10_commentaires_et_assertion_n_entrent_pas_dans_l_equilibre(tmp_path):
    texte = (
        "2026-03-07 * Virement ; commentaire d'écriture\n"
        "    ; un commentaire de poste\n"
        "    actifs:epargne      100 EUR = 1100 EUR ; solde vérifié\n"
        "    actifs:banque      -100 EUR == 400 EUR\n"
        "    ; une dernière note\n"
    )
    assert juger(tmp_path, texte) == []


def test_c6_10_un_montant_hors_du_sous_ensemble_est_illisible(tmp_path):
    poste = "actifs:banque     1 000,00 EUR"
    texte = f"2026-03-08 Milliers\n    {poste}\n    revenus:salaire  -1000,00 EUR\n"
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["ligne"], a["objet"]) for a in trouve] == [
        ("montant_illisible", 2, poste)
    ]


def test_c6_10_les_lignes_qui_n_ouvrent_pas_d_ecriture_sont_ignorees(tmp_path):
    texte = (
        "; un commentaire\n# un autre\n* encore un\n"
        "commodity 1 000,00 EUR\n"
        "P 2026-01-01 USD 0.90 EUR\n"
        "~ monthly  Loyer prévu\n    charges:loyer     800 EUR\n    actifs:banque    -700 EUR\n\n"
        "= charges:loyer\n    (budget:loyer)   *-1\n    budget:reste     12 EUR\n\n"
        "include autre.journal\n"
    )
    assert juger(tmp_path, texte) == []


def test_c6_10_une_ligne_vide_clot_l_ecriture(tmp_path):
    texte = "2026-03-15 Close\n    charges:frais   12 EUR\n    actifs:banque  -12 EUR\n\n    charges:orphelin   5 EUR\n"
    assert juger(tmp_path, texte) == []


def test_c6_10_une_date_d_en_tete_impossible(tmp_path):
    texte = "2026-02-30 Impossible\n    charges:frais   12 EUR\n    actifs:banque  -12 EUR\n"
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["ligne"], a["objet"]) for a in trouve] == [
        ("date_impossible", 1, "2026-02-30")
    ]


def test_c6_10_chaque_ecriture_se_juge_seule(tmp_path):
    texte = (
        "2026-04-01 Première\n    charges:a   10 EUR\n    actifs:b   -5 EUR\n"
        "2026-04-02 Seconde\n    charges:a   -5 EUR\n    actifs:b   10 EUR\n"
    )
    trouve = juger(tmp_path, texte)
    assert [(a["code"], a["ligne"]) for a in trouve] == [
        ("ecriture_desequilibree", 1),
        ("ecriture_desequilibree", 4),
    ]


def test_c6_10_une_ecriture_a_deux_devises_en_cause_n_a_qu_un_avis(tmp_path):
    texte = "2026-04-03 Deux devises\n    charges:a   10 EUR\n    charges:b   3 USD\n    actifs:c   -5 EUR\n"
    trouve = juger(tmp_path, texte)
    assert codes(trouve) == ["ecriture_desequilibree"]
    assert "EUR" in trouve[0]["message"] and "USD" in trouve[0]["message"]


@pytest.mark.parametrize("nom", ["compta.hledger", "compta.ledger"])
def test_c6_10_les_trois_extensions(tmp_path, nom):
    texte = "2026-04-04 Extension\n    charges:a   10 EUR\n    actifs:b   -5 EUR\n"
    assert codes(juger(tmp_path, texte, nom)) == ["ecriture_desequilibree"]

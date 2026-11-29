"""controle-etape : les règles du contrat, les outils obligatoires, la boucle, une ligne, la carte (EX-059)."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES, carte_valide, copie, ecrire_md


def _verifier(
    n: int, sortie: dict, dossier: Path, reglages: dict | None = None
) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages or {}, base=dossier)


def test_refus_reference_dans_le_vide(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["besoins"][0]["couverture"] = "tableur"
    assert _verifier(3, sortie, dossier) == [
        "référence dans le vide : besoins[0].couverture = « tableur » "
        "(attendu : un de ressources[].nom, ou manque)"
    ]


def test_refus_choix_hors_options(sorties, dossier):
    sortie = copie(sorties[6])
    sortie["choix"] = "Z"
    assert _verifier(6, sortie, dossier) == [
        "référence dans le vide : choix = « Z » (attendu : un de options[].nom)"
    ]


def test_refus_doublon(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["cartes"][1]["id"] = "c1"
    sortie["cartes"][1]["depend_de"] = []
    assert _verifier(7, sortie, dossier) == ["doublon : cartes[].id = « c1 »"]


def test_refus_lot_sans_carte(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["lots"].append(
        {"id": "L3", "proprietaire": "pilote", "tolerances": "un jour"}
    )
    assert _verifier(7, sortie, dossier) == [
        "cible non servie : lots[].id = « L3 » n'a aucun cartes[].lot"
    ]


def test_refus_dependance_de_carte_dans_le_vide(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["cartes"][1]["depend_de"] = ["c9"]
    assert _verifier(7, sortie, dossier) == [
        "référence dans le vide : cartes[1].depend_de[0] = « c9 » (attendu : un de cartes[].id)"
    ]


def test_refus_cycle_de_cartes(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["cartes"][0]["depend_de"] = ["c2"]
    assert _verifier(7, sortie, dossier) == ["cycle : c1 → c2 → c1 (cartes)"]


def test_refus_contrat_d_interface_vers_un_lot_absent(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["contrats_interface"][0]["entre"] = ["L1", "L9"]
    assert _verifier(7, sortie, dossier) == [
        "référence dans le vide : contrats_interface[0].entre[1] = « L9 » (attendu : un de lots[].id)"
    ]


def test_refus_nature_non_couverte(sorties, dossier):
    sortie = copie(sorties[8])
    sortie["lignes"] = [
        ligne for ligne in sortie["lignes"] if ligne["nature"] != "acces"
    ]
    assert _verifier(8, sortie, dossier) == [
        "non couvert : aucune lignes[].nature = « acces »"
    ]


def test_refus_ligne_non_cochee(sorties, dossier):
    sortie = copie(sorties[8])
    sortie["lignes"][2]["statut"] = "a_faire"
    assert _verifier(8, sortie, dossier) == [
        "valeur non permise : lignes[2].statut = « a_faire » (permis : coche)"
    ]


def test_refus_auteur_verificateur(sorties, dossier):
    sortie = copie(sorties[10])
    sortie["verificateur"] = "Pilote"
    assert _verifier(10, sortie, dossier) == [
        "même valeur : auteur et verificateur (« Pilote »)"
    ]


def test_refus_intensite_insuffisante(sorties, dossier):
    sortie = copie(sorties[10])
    sortie["intensite_appliquee"] = 1
    assert _verifier(10, sortie, dossier) == [
        "trop bas : intensite_appliquee = 1, au moins intensite_controle = 2"
    ]


def test_refus_verdict_accepte_avec_constat_bloquant(sorties, dossier):
    sortie = copie(sorties[10])
    sortie["constats"][0]["gravite"] = "bloquant"
    assert _verifier(10, sortie, dossier) == [
        "interdit : constats[0].gravite = « bloquant » quand verdict = accepte"
    ]


def test_refus_trop_peu_d_options_au_palier(sorties, dossier):
    sortie = copie(sorties[6])
    sortie["options"] = sortie["options"][:2]
    assert _verifier(6, sortie, dossier) == [
        "trop peu : options a 2 éléments, 3 exigés au palier D1"
    ]


def test_refus_moins_de_deux_options(sorties, dossier):
    sortie = copie(sorties[6])
    sortie["palier"] = "D0"
    sortie["options"] = sortie["options"][:1]
    sortie["choix"] = "A"
    assert "trop peu : options a 1 élément, 2 au moins" in _verifier(6, sortie, dossier)


def test_refus_confiance_basse_sans_arbitrage(sorties, dossier):
    sortie = copie(sorties[1])
    del sortie["tranche_par"]
    sortie["confiance"] = 0.5
    reglages = {"patron": {"classement": {"seuil_confiance": 0.8}}}
    assert _verifier(1, sortie, dossier, reglages) == [
        "arbitrage absent : confiance = 0.5 sous le seuil 0.8, tranche_par exigé"
    ]
    sortie["tranche_par"] = "orchestrateur"
    assert _verifier(1, sortie, dossier, reglages) == []


def test_refus_seuil_non_mesure_amadeus_tranche(sorties, dossier):
    """EX-043, [source privée] : sans seuil mesuré (réglage null), aucune fiche ne part seule."""
    sortie = copie(sorties[1])
    del sortie["tranche_par"]
    sortie["confiance"] = 0.05
    assert _verifier(1, sortie, dossier) == [
        (
            "arbitrage absent : confiance = 0.05, seuil non mesuré "
            "(patron.classement.seuil_confiance), tranche_par exigé"
        )
    ]
    sortie["confiance"] = 0.99
    assert len(_verifier(1, sortie, dossier)) == 1
    sortie["tranche_par"] = "orchestrateur"
    assert _verifier(1, sortie, dossier) == []


def test_seuil_mesure_laisse_partir_la_fiche(sorties, dossier):
    sortie = copie(sorties[1])
    del sortie["tranche_par"]
    reglages = {"patron": {"classement": {"seuil_confiance": 0.8}}}
    assert _verifier(1, sortie, dossier, reglages) == []


def test_refus_acceptation_par_un_autre_que_le_monarque(sorties, dossier):
    sortie = copie(sorties[11])
    sortie["acceptation"]["par"] = "pilote"
    assert _verifier(11, sortie, dossier, {"monarque": "Monarque"}) == [
        "porte mal tenue : acceptation.par = « pilote », attendu « Monarque » (réglage monarque)"
    ]


@pytest.mark.parametrize(
    "reglages", [{}, {"monarque": ""}, {"monarque": None}, {"monarque": "  "}]
)
def test_refus_p8_sans_reglage_monarque(sorties, dossier, reglages):
    """P8 ne s'ouvre pas quand `monarque` n'est pas réglé : la porte ne se vérifie pas."""
    sortie = copie(sorties[11])
    sortie["acceptation"]["par"] = "x"
    assert verifier_sortie(11, sortie, reglages, base=dossier) == [
        "porte non tenue : réglage monarque absent, acceptation.par ne se vérifie pas"
    ]


def test_refus_aucune_lecon_sans_raison(sorties, dossier):
    sortie = copie(sorties[12])
    sortie["lecons"] = []
    assert _verifier(12, sortie, dossier) == [
        "champ exigé : sans_lecon (lecons est vide)"
    ]
    sortie["sans_lecon"] = "tout s'est passé comme prévu"
    assert _verifier(12, sortie, dossier) == []


def test_refus_outil_obligatoire_absent(sorties, dossier):
    sortie = copie(sorties[6])
    del sortie["outils"]["premortem"]
    assert _verifier(6, sortie, dossier) == [
        "outil obligatoire absent : premortem (seuil : operation ou D2)"
    ]


def test_refus_outil_trace_vide(sorties, dossier):
    sortie = copie(sorties[2])
    sortie["outils"]["backbrief"] = ""
    assert _verifier(2, sortie, dossier) == [
        "outil obligatoire absent : backbrief (seuil : quete)"
    ]


def test_refus_outil_inconnu(sorties, dossier):
    sortie = copie(sorties[2])
    sortie["outils"]["boule_de_cristal"] = "consultée"
    assert _verifier(2, sortie, dossier) == ["outil inconnu : boule_de_cristal"]


def test_outils_du_palier_d2(sorties, dossier):
    sortie = copie(sorties[6])
    sortie["palier"] = "D2"
    sortie["options"] = [
        {"nom": n, "description": n, "risques": ["r"]} for n in "ABCDE"
    ]
    manques = _verifier(6, sortie, dossier)
    for outil in (
        "ideal_d_abord",
        "echanges_equivalents",
        "scenarios_moindre_regret",
        "dissidence",
        "audit_douze_biais",
    ):
        assert any(
            m.startswith(f"outil obligatoire absent : {outil} ") for m in manques
        ), outil


def test_refus_mention_interdite(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["cartes"][0]["criteres"] = ["À préciser plus tard"]
    assert _verifier(7, sortie, dossier) == [
        "mention interdite : « à préciser » (cartes[0].criteres[0])"
    ]


def test_refus_boucle_au_dela_de_la_borne(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["tour"] = 4
    assert _verifier(7, sortie, dossier) == [
        "boucle bornée : tour 4 au-delà de 3, remonter à l'orchestrateur"
    ]
    sortie["tour"] = 3
    assert _verifier(7, sortie, dossier) == []


def test_une_ligne_permise_au_niveau(sorties, dossier):
    sortie = {
        "etape": 12,
        "niveau": "eclair",
        "sources": ["carte t_1"],
        "une_ligne": "trié, rien à signaler, aucune leçon",
    }
    assert _verifier(12, sortie, dossier) == []


def test_refus_une_ligne_non_permise(dossier):
    sortie = {
        "etape": 7,
        "niveau": "quete",
        "sources": ["carte t_1"],
        "une_ligne": "plan en tête",
    }
    assert _verifier(7, sortie, dossier) == [
        "une ligne non permise : étape 7 au niveau quete"
    ]


def test_refus_une_ligne_vide(dossier):
    sortie = {"etape": 3, "niveau": "quete", "sources": ["carte t_1"], "une_ligne": ""}
    assert _verifier(3, sortie, dossier) == ["champ vide : une_ligne"]


def test_refus_carte_du_brouillard_absente_a_la_porte(sorties, dossier):
    sortie = copie(sorties[5])
    del sortie["carte_brouillard"]
    assert _verifier(5, sortie, dossier) == [
        "champ absent : carte_brouillard (porte P2, controle-carte)"
    ]


def test_refus_carte_du_brouillard_introuvable(sorties, dossier):
    sortie = copie(sorties[4])
    sortie["carte_brouillard"] = "absente.md"
    assert _verifier(4, sortie, dossier) == [
        f"chemin introuvable : carte_brouillard = {dossier / 'absente.md'}"
    ]


def test_refus_carte_du_brouillard_incomplete(sorties, dossier):
    carte = copie(carte_valide())
    del carte["facettes"]["ciel"]
    ecrire_md(dossier / "map-incomplete.md", carte)
    sortie = copie(sorties[4])
    sortie["carte_brouillard"] = "map-incomplete.md"
    assert _verifier(4, sortie, dossier) == [
        "carte du brouillard : facette non couverte : ciel"
    ]


def test_plusieurs_manques_tous_nommes(sorties, dossier):
    sortie = copie(sorties[2])
    del sortie["destination"]
    sortie["appetit"] = ""
    sortie["backbrief"]["ecart"] = "restant"
    manques = _verifier(2, sortie, dossier)
    assert manques == [
        "champ absent : destination",
        "champ vide : appetit",
        "valeur non permise : backbrief.ecart = « restant » (permis : aucun, corrige)",
    ]


def test_liste_aux_elements_vides_compte_vide(sorties, dossier):
    """Une liste laissée telle que dans le gabarit compte vide : la raison de « pas de leçon » est exigée."""
    sortie = copie(sorties[12])
    sortie["lecons"] = [{"lecon": "", "fichier": "", "commit": ""}]
    assert _verifier(12, sortie, dossier) == [
        "champ exigé : sans_lecon (lecons est vide)"
    ]


def test_objet_facultatif_vide_compte_absent(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["assemblage"] = {
        "scenario": "",
        "tests_integration": "",
        "relecture_croisee": "",
    }
    assert _verifier(9, sortie, dossier) == []
    sortie["carte_assemblage"] = True
    assert _verifier(9, sortie, dossier) == [
        "champ exigé : assemblage (carte_assemblage = True)"
    ]


# EX-058 : sans `tour`, la borne ne s'appliquerait jamais. Il est exigé quand le niveau
# exige la porte de l'étape ; le compteur tenu hors de l'exécutant vient en vague 2.
ETAPES_A_PORTE = [n for n in range(1, 13) if contrats.etape(n)["porte"]]


@pytest.mark.parametrize("n", ETAPES_A_PORTE)
def test_refus_tour_absent_a_une_porte_exigee(n, sorties, dossier):
    sortie = copie(sorties[n])
    del sortie["tour"]
    porte = contrats.etape(n)["porte"]
    assert verifier_sortie(n, sortie, REGLAGES, base=dossier) == [
        f"champ absent : tour (porte {porte} exigée au niveau operation)"
    ]


def test_refus_tour_vide_a_une_porte_exigee(sorties, dossier):
    sortie = copie(sorties[7])
    sortie["tour"] = None
    assert _verifier(7, sortie, dossier) == [
        "champ absent : tour (porte P4 exigée au niveau operation)"
    ]


def test_tour_facultatif_sans_porte(sorties, dossier):
    assert contrats.etape(3)["porte"] is None and "tour" not in sorties[3]
    assert _verifier(3, sorties[3], dossier) == []


def test_tour_facultatif_quand_le_niveau_n_exige_pas_la_porte(sorties, dossier):
    """En éclair, seule P6 est exigée : la sortie de l'étape 10 (P7) n'a pas à compter ses tours."""
    sortie = copie(sorties[10])
    sortie["niveau"] = "eclair"
    del sortie["tour"]
    assert _verifier(10, sortie, dossier) == []

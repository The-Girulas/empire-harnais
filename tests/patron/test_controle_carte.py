"""controle-carte : un test par cas de refus (EX-060, EX-061), chacun avec son échec nommé."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.patron.controle_carte import controler_fichier, verifier_carte

from .exemples import carte_valide, copie, ecrire_md


def _noeud(carte: dict, ident: str) -> dict:
    return next(n for n in carte["noeuds"] if n["id"] == ident)


def test_carte_valide_acceptee():
    assert verifier_carte(carte_valide(), reglages={}) == []


def test_refus_question_ouverte_sans_proprietaire():
    carte = copie(carte_valide())
    del _noeud(carte, "Q3")["proprietaire"]
    assert verifier_carte(carte, reglages={}) == [
        "question ouverte sans propriétaire : Q3"
    ]


def test_refus_dependance_dans_le_vide():
    carte = copie(carte_valide())
    _noeud(carte, "Q3")["depend_de"] = ["Q2", "Q9"]
    assert verifier_carte(carte, reglages={}) == [
        "dépendance dans le vide : Q3 dépend de Q9"
    ]


def test_refus_cycle():
    carte = copie(carte_valide())
    _noeud(carte, "Q1")["depend_de"] = ["Q3"]
    assert verifier_carte(carte, reglages={}) == ["cycle : Q1 → Q3 → Q2 → Q1"]


def test_refus_facette_imposee_absente():
    carte = copie(carte_valide())
    del carte["facettes"]["ciel"]
    assert verifier_carte(carte, reglages={}) == ["facette non couverte : ciel"]


def test_refus_facette_sans_ticket_ni_raison():
    carte = copie(carte_valide())
    carte["facettes"]["voie"] = {"tickets": []}
    assert verifier_carte(carte, reglages={}) == ["facette non couverte : voie"]


def test_refus_facette_rien_a_voir_sans_raison():
    carte = copie(carte_valide())
    carte["facettes"]["terre"] = {"rien_a_voir": "  "}
    assert verifier_carte(carte, reglages={}) == [
        "facette sans raison : terre (« rien à voir ici » demande sa raison)"
    ]


def test_refus_facette_couverte_par_un_noeud_absent():
    carte = copie(carte_valide())
    carte["facettes"]["voie"] = {"tickets": ["Q7"]}
    assert verifier_carte(carte, reglages={}) == [
        "facette couverte par un nœud absent : voie → Q7"
    ]


def test_refus_facette_de_la_fiche_d_arme():
    carte = copie(carte_valide())
    carte["facettes_arme"] = ["sources"]
    assert verifier_carte(carte, reglages={}) == ["facette non couverte : sources"]


def test_refus_facette_demandee_par_la_commande():
    manques = verifier_carte(carte_valide(), reglages={}, facettes_sup=["calendrier"])
    assert manques == ["facette non couverte : calendrier"]


def test_refus_brouillard_ni_vide_ni_accepte():
    carte = copie(carte_valide())
    carte["brouillard"] = {"elements": ["le coût réel", "la durée"], "accepte_par": ""}
    assert verifier_carte(carte, reglages={}) == [
        "brouillard ni vide ni accepté : 2 éléments sans acceptation"
    ]


def test_brouillard_accepte_passe():
    carte = copie(carte_valide())
    carte["brouillard"] = {"elements": ["la durée"], "accepte_par": "Monarque"}
    assert verifier_carte(carte, reglages={}) == []


def test_refus_brouillard_non_declare():
    carte = copie(carte_valide())
    del carte["brouillard"]
    assert verifier_carte(carte, reglages={}) == ["champ absent : brouillard"]


def test_refus_etat_non_nomme():
    carte = copie(carte_valide())
    _noeud(carte, "Q2")["etat"] = "en_cours"
    assert verifier_carte(carte, reglages={}) == [
        "état non nommé : Q2 = « en_cours » (permis : ouvert, resolu_source, decide, "
        "risque_accepte, hors_perimetre)"
    ]


def test_refus_type_de_noeud_non_permis():
    carte = copie(carte_valide())
    _noeud(carte, "Q1")["type"] = "idee"
    assert verifier_carte(carte, reglages={}) == [
        "type de nœud non permis : Q1 = « idee » (permis : decision, recherche, tache, prototype)"
    ]


def test_refus_noeud_resolu_sans_source():
    carte = copie(carte_valide())
    del _noeud(carte, "Q1")["source"]
    assert verifier_carte(carte, reglages={}) == ["nœud résolu sans source : Q1"]


def test_refus_risque_accepte_sans_nom():
    carte = copie(carte_valide())
    _noeud(carte, "Q4")["accepte_par"] = ""
    assert verifier_carte(carte, reglages={}) == ["risque accepté sans nom : Q4"]


def test_refus_noeud_ferme_sans_questions_nouvelles():
    carte = copie(carte_valide())
    del _noeud(carte, "Q2")["questions_nouvelles"]
    assert verifier_carte(carte, reglages={}) == [
        "question « quelles questions nouvelles ? » sans réponse : Q2"
    ]


def test_refus_noeud_sans_identifiant():
    carte = copie(carte_valide())
    del carte["noeuds"][3]["id"]
    assert verifier_carte(carte, reglages={}) == ["nœud sans identifiant : noeuds[3]"]


def test_refus_noeud_en_double():
    carte = copie(carte_valide())
    carte["noeuds"][3]["id"] = "Q3"
    assert "nœud en double : Q3" in verifier_carte(carte, reglages={})


def test_refus_arret_non_prouve():
    carte = copie(carte_valide())
    carte["passes"][-1]["questions_nouvelles"] = 2
    assert verifier_carte(carte, reglages={}) == [
        "arrêt non prouvé : les 2 dernières passes doivent être stériles"
    ]


def test_refus_passes_non_tenues():
    carte = copie(carte_valide())
    del carte["passes"]
    assert verifier_carte(carte, reglages={}) == [
        "passes non tenues : l'arrêt après 2 passes stériles ne se prouve pas"
    ]


def test_refus_destination_absente():
    carte = copie(carte_valide())
    carte["destination"] = ""
    assert verifier_carte(carte, reglages={}) == ["champ vide : destination"]


def test_refus_sans_noeuds():
    carte = copie(carte_valide())
    del carte["noeuds"]
    assert "champ absent : noeuds" in verifier_carte(carte, reglages={})


def test_refus_carte_illisible():
    assert verifier_carte(["pas", "un", "dictionnaire"], reglages={}) == [
        "carte illisible : un dictionnaire YAML est attendu"
    ]


def test_reglage_passes_steriles_change_le_comportement():
    carte = copie(carte_valide())
    carte["passes"] = [{"questions_nouvelles": 2}, {"questions_nouvelles": 0}]
    assert verifier_carte(carte, reglages={}) != []
    reglages = {"patron": {"exploration": {"passes_steriles_arret": 1}}}
    assert verifier_carte(carte, reglages=reglages) == []


def test_reglage_facettes_change_le_comportement():
    carte = copie(carte_valide())
    del carte["facettes"]["discipline"]
    reglages = {
        "patron": {
            "exploration": {"facettes": ["voie", "ciel", "terre", "commandement"]}
        }
    }
    assert verifier_carte(carte, reglages=reglages) == []


def test_fichier_markdown_a_frontmatter(tmp_path: Path):
    chemin = ecrire_md(tmp_path / "map.md", carte_valide())
    assert controler_fichier(chemin, reglages={}) == []


def test_tickets_dans_un_dossier(tmp_path: Path):
    carte = copie(carte_valide())
    noeuds = carte.pop("noeuds")
    carte["tickets_dossier"] = "issues"
    (tmp_path / "issues").mkdir()
    for n in noeuds:
        ecrire_md(tmp_path / "issues" / f"{n['id']}.md", n)
    chemin = ecrire_md(tmp_path / "map.md", carte)
    assert controler_fichier(chemin, reglages={}) == []
    (tmp_path / "issues" / "Q2.md").unlink()
    assert "facette couverte par un nœud absent : ciel → Q2" in controler_fichier(
        chemin, reglages={}
    )


def test_plusieurs_manques_tous_nommes():
    carte = copie(carte_valide())
    del _noeud(carte, "Q3")["proprietaire"]
    del carte["facettes"]["ciel"]
    manques = verifier_carte(carte, reglages={})
    assert "question ouverte sans propriétaire : Q3" in manques
    assert "facette non couverte : ciel" in manques
    assert len(manques) == 2


@pytest.mark.parametrize(
    "etat", ["resolu_source", "decide", "risque_accepte", "hors_perimetre"]
)
def test_chaque_etat_nomme_est_permis(etat: str):
    carte = copie(carte_valide())
    noeud = _noeud(carte, "Q3")
    noeud.update(etat=etat, questions_nouvelles=[], source="s", accepte_par="Monarque")
    assert verifier_carte(carte, reglages={}) == []


# Un test au message exact pour chaque refus restant (EX-059 : une omission, un échec nommé).


def test_refus_destination_cle_absente():
    carte = copie(carte_valide())
    del carte["destination"]
    assert verifier_carte(carte, reglages={}) == ["champ absent : destination"]


def test_refus_noeuds_pas_une_liste():
    carte = copie(carte_valide())
    carte["noeuds"] = "Q1"
    assert verifier_carte(carte, reglages={}) == [
        "type attendu liste : noeuds = « Q1 »",
        "facette couverte par un nœud absent : voie → Q1",
        "facette couverte par un nœud absent : ciel → Q2",
        "facette couverte par un nœud absent : commandement → Q3",
    ]


@pytest.mark.parametrize("valeur", ["voie", "ciel,terre", 3, {"voie": 1}])
def test_refus_facettes_arme_hors_liste(valeur):
    """Une chaîne ne se découpe pas lettre à lettre en facettes : le type est refusé, nommé."""
    carte = copie(carte_valide())
    carte["facettes_arme"] = valeur
    assert verifier_carte(carte, reglages={}) == [
        f"type attendu liste : facettes_arme = « {valeur} »"
    ]


def test_refus_reglage_des_facettes_hors_liste():
    reglages = {"patron": {"exploration": {"facettes": "voie"}}}
    assert verifier_carte(carte_valide(), reglages=reglages) == [
        "type attendu liste : réglage patron.exploration.facettes = « voie »"
    ]


def test_facette_imposee_en_chaine_reste_entiere():
    """`facettes_sup` en chaîne est une facette, pas cinq lettres."""
    assert verifier_carte(carte_valide(), reglages={}, facettes_sup="mesure") == [
        "facette non couverte : mesure"
    ]


def test_facettes_arme_en_liste_exigees():
    carte = copie(carte_valide())
    carte["facettes_arme"] = ["mesure"]
    assert verifier_carte(carte, reglages={}) == ["facette non couverte : mesure"]


def test_tickets_sans_egard_a_la_casse(tmp_path: Path):
    """Un ticket en `.MD` est lu : sa question ouverte sans propriétaire ne passe pas inaperçue."""
    carte = copie(carte_valide())
    noeuds = carte.pop("noeuds")
    carte["tickets_dossier"] = "issues"
    (tmp_path / "issues").mkdir()
    for n in noeuds:
        ecrire_md(tmp_path / "issues" / f"{n['id']}.md", n)
    q5 = {"type": "tache", "question": "Qui relit ?", "etat": "ouvert"}
    ecrire_md(tmp_path / "issues" / "Q5.MD", q5)
    chemin = ecrire_md(tmp_path / "map.md", carte)
    assert controler_fichier(chemin, reglages={}) == [
        "question ouverte sans propriétaire : Q5"
    ]


def test_refus_tickets_dossier_introuvable(tmp_path: Path):
    carte = copie(carte_valide())
    carte["tickets_dossier"] = "absent"
    assert verifier_carte(carte, reglages={}, base=tmp_path) == [
        f"chemin introuvable : tickets_dossier = {tmp_path / 'absent'}"
    ]


def test_refus_ticket_sans_frontmatter(tmp_path: Path):
    carte = copie(carte_valide())
    carte["tickets_dossier"] = "issues"
    (tmp_path / "issues").mkdir()
    (tmp_path / "issues" / "Q5.md").write_text("pas d'en-tête\n", encoding="utf-8")
    chemin = ecrire_md(tmp_path / "map.md", carte)
    assert controler_fichier(chemin, reglages={}) == [
        "ticket illisible : Q5.md (aucun frontmatter YAML en tête de Q5.md)"
    ]


def test_refus_noeud_pas_un_dictionnaire():
    carte = copie(carte_valide())
    carte["noeuds"].append("Q5")
    assert verifier_carte(carte, reglages={}) == ["nœud illisible : noeuds[4]"]


def test_refus_noeud_sans_etat():
    carte = copie(carte_valide())
    del _noeud(carte, "Q2")["etat"]
    assert verifier_carte(carte, reglages={}) == [
        (
            "état non nommé : Q2 sans état (permis : ouvert, resolu_source, decide, "
            "risque_accepte, hors_perimetre)"
        )
    ]


def test_refus_brouillard_pas_un_objet():
    carte = copie(carte_valide())
    carte["brouillard"] = "rien"
    assert verifier_carte(carte, reglages={}) == [
        "type attendu objet : brouillard = « rien »"
    ]


def test_refus_arret_non_prouve_une_passe():
    carte = copie(carte_valide())
    carte["passes"][-1]["questions_nouvelles"] = 1
    reglages = {"patron": {"exploration": {"passes_steriles_arret": 1}}}
    assert verifier_carte(carte, reglages=reglages) == [
        "arrêt non prouvé : la dernière passe doit être stérile"
    ]

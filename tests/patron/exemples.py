"""Exemples d'essai du patron : une sortie valide par étape, une carte du brouillard valide.

Contenus neutres, sans mot de domaine. Les essais partent d'une copie valide et en
retirent ou faussent un seul élément.
"""

from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

import yaml

from empire_harnais.patron import contrats

ECHEANCE = date(2026, 11, 30)

# Les réglages d'essai d'une sortie valide : le Monarque est nommé, sinon P8 reste fermée.
REGLAGES = {"monarque": "Monarque"}


def contrat_fin() -> dict:
    """V2-1 (V21-1) : le contrat de fin d'une carte, cinq rubriques."""
    return {
        "resultat": "le livrable de la carte est écrit",
        "verification": ["le fichier existe"],
        "contraintes": [],
        "perimetre": "la carte seule",
        "arret": "dès que le critère tient",
    }


def passation(fichiers: list[str] | None = None) -> dict:
    """V2-1 (V21-2) : la passation d'une carte terminée."""
    return {
        "etat": "termine",
        "resume": "le livrable est écrit et vérifié",
        "fichiers_changes": list(fichiers or []),
        "verification": "test -f rythme.md, vu rouge puis vert",
        "dependances": [],
        "notes_reprise": "relire le livrable, puis le journal",
        "risque_residuel": "aucun risque ouvert",
    }


def carte_valide() -> dict:
    """Une carte du brouillard complète : facettes couvertes, nœuds fermés ou tenus, arrêt prouvé."""
    return {
        "destination": "Retenir un rythme de travail pour le trimestre",
        "facettes": {
            "voie": {"tickets": ["Q1"]},
            "ciel": {"tickets": ["Q2"]},
            "terre": {"rien_a_voir": "aucune contrainte de lieu"},
            "commandement": {"tickets": ["Q3"]},
            "discipline": {"rien_a_voir": "les règles en place suffisent"},
        },
        "noeuds": [
            {
                "id": "Q1",
                "type": "recherche",
                "question": "Quels essais existent déjà ?",
                "proprietaire": "eclaireur",
                "depend_de": [],
                "etat": "resolu_source",
                "source": "notes/essais.md",
                "questions_nouvelles": ["Q2"],
            },
            {
                "id": "Q2",
                "type": "decision",
                "question": "Quel rythme retenir ?",
                "proprietaire": "pilote",
                "depend_de": ["Q1"],
                "etat": "decide",
                "questions_nouvelles": [],
            },
            {
                "id": "Q3",
                "type": "tache",
                "question": "Qui tient le registre ?",
                "proprietaire": "pilote",
                "depend_de": ["Q2"],
                "etat": "ouvert",
            },
            {
                "id": "Q4",
                "type": "prototype",
                "question": "Le rythme tient-il une semaine ?",
                "proprietaire": "pilote",
                "depend_de": ["Q2"],
                "etat": "risque_accepte",
                "accepte_par": "Monarque",
                "questions_nouvelles": [],
            },
        ],
        "brouillard": {"elements": [], "accepte_par": ""},
        "passes": [
            {"questions_nouvelles": 3},
            {"questions_nouvelles": 0},
            {"questions_nouvelles": 0},
        ],
    }


def _commun(etape: int, **outils: str) -> dict:
    sortie = {"etape": etape, "niveau": "operation", "sources": ["carte de la demande"]}
    if contrats.etape(etape)["porte"]:
        sortie["tour"] = 1  # premier passage à la porte de l'étape (EX-058)
    if outils:
        sortie["outils"] = dict(outils)
    return sortie


def sortie_1() -> dict:
    return {
        **_commun(
            1, classement="les huit questions suivies", cynefin="terrain compliqué"
        ),
        "titre": "Revoir le rythme du trimestre",
        "urgence": False,
        "playbook": "aucun",
        "terrain": "complique",
        "proprietaire": "pilote",
        "contributeurs": [],
        "irreversibles": ["l'engagement signé"],
        "tolerances": {
            "delai": "une semaine",
            "appetit": "deux jours d'agents",
            "perimetre": "le trimestre",
            "qualite": "chaque affirmation sourcée",
        },
        "intensite_controle": 2,
        "echeance": ECHEANCE,
        "confiance": 0.9,
        "tranche_par": "orchestrateur",
        # V2-1 (V21-7) : la forme du classement.
        "forme": "sequentielle",
        "moteur": "expert",
        "portes": [f"P{i}" for i in range(10)],
        "roles_decision": {
            "recommande": "pilote",
            "consent": [],
            "decide": "orchestrateur",
        },
    }


def sortie_2() -> dict:
    return {
        **_commun(
            2,
            interrogatoire="frontière vidée en deux tours",
            backbrief="redit le 28",
            intention="trois lignes en tête",
        ),
        "enonce": "Obtenir un rythme tenable d'ici fin novembre, pour l'équipe",
        "intention": {
            "but": "un rythme tenable",
            "etat_final": "le rythme écrit et suivi",
            "exclusions": "on ne change pas les rôles",
        },
        "destination": "un rythme écrit, essayé une semaine",
        "criteres_reussite": [
            {
                "critere": "le rythme est écrit",
                "verifie_par": "piece",
                "verification": "le fichier rythme.md existe",
            }
        ],
        "contraintes": ["deux heures par jour au plus"],
        "appetit": "deux jours d'agents",
        "hors_perimetre": ["les rôles"],
        "echeance": ECHEANCE,
        "backbrief": {"redit_par": "pilote", "ecart": "aucun"},
    }


def sortie_3() -> dict:
    return {
        **_commun(3, etat_ressources="inventaire fait"),
        "ressources": [
            {"nom": "agenda partagé", "categorie": "outils", "etat": "à jour"}
        ],
        "besoins": [
            {"besoin": "voir les créneaux libres", "couverture": "agenda partagé"},
            {"besoin": "un avis extérieur", "couverture": "manque"},
        ],
    }


def sortie_4(chemin_carte: str = "map.md") -> dict:
    return {
        **_commun(
            4,
            wayfinder="carte tenue",
            facettes="cinq facteurs couverts",
            inconnu_inconnu="trois questions ajoutées par le second avis",
        ),
        "carte_brouillard": chemin_carte,
        "fiches": ["fiches/essais.md"],
        # V2-1 (V21-11) : les questions qui manquent, demandées par le Contrôleur avant P2.
        "questions_manquantes": {"par": "controleur", "reponses": []},
    }


def sortie_5(chemin_carte: str = "map.md") -> dict:
    return {
        **_commun(
            5, valeur_information="deux manques écartés", registre_manques="tenu"
        ),
        "carte_brouillard": chemin_carte,
        "manques": [
            {
                "manque": "un avis extérieur",
                "sort": "demande",
                "a_qui": "pilote",
                "date": ECHEANCE,
            },
            {"manque": "un créneau commun", "sort": "obtenu", "preuve": "agenda du 28"},
            {
                "manque": "la météo du mois",
                "sort": "risque_accepte",
                "accepte_par": "orchestrateur",
            },
        ],
    }


def sortie_6() -> dict:
    outils = dict(
        regle_descente="version réversible cherchée",
        vue_de_dehors="taux de base relevé",
        couverture="deux passes stériles",
        archetypes="huit archétypes passés",
        table_consequences="table jointe",
        test_ruine="aucune issue inacceptable",
        premortem="trois soldats",
        fiche_decision="écrite avant le résultat",
    )
    # J2, A6-7 et A6-9 : les champs neufs de la fiche de décision. Les options A et B portent un
    # archétype, les six autres sont écartés avec leur raison : retirer l'option C n'en découvre
    # aucun (tests/patron/test_controle_etape_regles.py, trop peu d'options au palier).
    options = [
        {"nom": "A", "description": "option A", "risques": ["fatigue"], "archetype": "statu_quo"},
        {"nom": "B", "description": "option B", "risques": ["fatigue"], "archetype": "essai"},
        {"nom": "C", "description": "option C", "risques": ["fatigue"]},
    ]  # fmt: skip
    ecartes = [
        {"archetype": a, "raison": f"écarté pour ce choix : {a}"}
        for a in (
            "attendre",
            "a_et_b",
            "se_couvrir",
            "abandonner",
            "deleguer",
            "inverse",
        )
    ]
    return {
        **_commun(6, **outils),
        "palier": "D1",
        "decideur": "orchestrateur",
        "echeance": ECHEANCE,
        "options": options,
        "choix": "B",
        "raison": "la plus réversible",
        "conditions_bascule": ["deux semaines sans tenue"],
        "registre": "decisions.md, ligne 4",
        "generateurs": [{"nom": "orchestrateur", "famille": "famille-a"}],
        "archetypes_ecartes": ecartes,
        "ponderation": {"methode": "echanges_equivalents"},
        "premortem": {"soldats": ["soldat 1", "soldat 2", "soldat 3"]},
        # V2-1 (V21-9, V21-10) : la version réversible cherchée, la règle d'arrêt nommée.
        "version_reversible": {"cherchee": "un essai d'une semaine", "retenue": False},
        "arret": {"regle": "saturation", "constat": "deux passes sans option neuve"},
    }


def sortie_7(chemin_carte: str = "map.md") -> dict:
    cartes = [
        {
            "id": "c1",
            "lot": "L1",
            "titre": "écrire le rythme",
            "proprietaire": "pilote",
            "criteres": ["le fichier existe"],
            "verification": "test -f rythme.md",
            "depend_de": [],
            "contrat_fin": contrat_fin(),
        },
        {
            "id": "c2",
            "lot": "L2",
            "titre": "essayer une semaine",
            "proprietaire": "soldat",
            "criteres": ["sept jours notés"],
            "verification": "wc -l journal.md",
            "depend_de": ["c1"],
            "contrat_fin": contrat_fin(),
        },
    ]
    return {
        **_commun(
            7,
            regle_100="chaque lot couvert",
            contrats_interface="un contrat",
            registre_risques="tenu",
            registre_recette="chaque exigence en échec",
        ),
        "matrice_decisions": [
            {
                "decision": "prolonger l'essai",
                "decideur": "Monarque",
                "indicateur": "deux jours vides",
                "heure_limite": "2026-11-28",
                "options": ["prolonger", "arreter"],
                "defaut": "arreter",
            }
        ],
        "carte_brouillard": chemin_carte,
        "lots": [
            {"id": "L1", "proprietaire": "pilote", "tolerances": "deux jours"},
            {"id": "L2", "proprietaire": "soldat", "tolerances": "une semaine"},
        ],
        "cartes": cartes,
        "jalons": ["rythme écrit le 5"],
        "contrats_interface": [
            {
                "entre": ["L1", "L2"],
                "fourni": "le rythme",
                "forme": "un fichier",
                "garanties": "relu",
            }
        ],
        "risques": [
            {
                "risque": "abandon",
                "signal": "deux jours vides",
                "parade": "réduire",
                "test": "lecture du journal",
            }
        ],
    }


def sortie_8() -> dict:
    lignes = [
        {
            "nature": n,
            "controle": f"contrôle {n}",
            "statut": "coche",
            "preuve": f"preuve {n}",
        }
        for n in ("ressources", "acces", "tests", "repetition")
    ]
    return {
        **_commun(
            8,
            go_no_go="liste jointe",
            tests_avant="vus rouges le 28",
            classes_action="table jointe",
            gel_critere="critères gelés le 28",
        ),
        "lignes": lignes,
        "point_restauration": "copie du 28",
        "decision": "go",
    }


def sortie_9(chemin_livrable: str) -> dict:
    return {
        **_commun(
            9,
            tests_avant="vus rouges",
            carnet_de_marche="tenu",
            enlisement_budgets_releve="budget suivi",
            assemblage="carte d'assemblage",
            gel_critere="critères gelés",
            socle_vert="suite verte avant clôture",
        ),
        "livrables": [{"nom": "rythme", "chemin": chemin_livrable}],
        "preuves": [
            {
                "nature": "commande",
                "reference": "test -f rythme.md",
                "vue_rouge": "sortie 1 avant",
                "vue_verte": "sortie 0 après",
            }
        ],
        "estimation_courante": "fini",
        # V2-1 (V21-2, V21-12) : la passation et l'estimation lisible par machine.
        "estimation": {
            "conclusions": ["le livrable est prêt"],
            "recommandations": ["le livrer"],
            "faits": [{"enonce": "le fichier existe", "preuve": "test -f rythme.md"}],
            "hypotheses": [],
            "etat_reference": {
                "reference": "le plan",
                "ecart": "conforme",
                "detail": "aucun écart",
            },
            "risques": [],
            "mise_a_jour": {"le": "2026-11-29", "motif": "porte"},
        },
        "passation": passation([chemin_livrable]),
        "changements_perimetre": [],
    }


def sortie_10() -> dict:
    return {
        **_commun(
            10,
            intensites_zone_dangereuse="intensité 2",
            couches_epreuve="couches 1 à 2",
            grille_constats="grille jointe",
        ),
        "auteur": "pilote",
        "verificateur": "controleur",
        "verdict": "accepte",
        "intensite_controle": 2,
        "intensite_appliquee": 2,
        "preuves_rejouees": ["test -f"],
        "rejeux": [{"commande": "test -f", "code": 0, "sortie": "rien à redire"}],
        "cas_limites": ["semaine incomplète"],
        "bonne_question": "le rythme répond au but",
        "constats": [
            {"constat": "titre flou", "gravite": "mineur", "preuve": "ligne 3"}
        ],
    }


def sortie_11() -> dict:
    return {
        **_commun(11, registre_recette="accepté contre le registre"),
        "remise": "rythme remis le 29",
        "acceptation": {
            "par": "Monarque",
            "date": ECHEANCE,
            "contre": "critères de réussite",
        },
        "mise_en_service": "rythme suivi dès lundi",
        "responsable_entretien": "pilote",
        "problemes_transferes": [],
    }


def sortie_12() -> dict:
    return {
        **_commun(
            12,
            debrief="quatre questions",
            regle_marechale="première fois, pas de playbook",
        ),
        "demobilisation": {
            "acces_revoques": True,
            "cartes_closes": True,
            "archive": "archives/",
        },
        "debrief": {
            "prevu": "un rythme",
            "constate": "un rythme",
            "ecart": "aucun",
            "autrement": "commencer plus tôt",
        },
        "lecons": [
            {
                "lecon": "essayer une semaine",
                "fichier": "playbooks/rythme.yaml",
                "commit": "abc1234",
            }
        ],
        "playbook": "aucun, première fois",
        "problemes_transferes": [],
        "passation": passation(["playbooks/rythme.yaml"]),
    }


def ecrire_md(chemin: Path, donnees: dict, corps: str = "Corps libre.\n") -> Path:
    """Écrit un fichier Markdown à frontmatter YAML."""
    entete = yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False)
    chemin.write_text(f"---\n{entete}---\n\n{corps}", encoding="utf-8")
    return chemin


def copie(donnees: dict) -> dict:
    return copy.deepcopy(donnees)

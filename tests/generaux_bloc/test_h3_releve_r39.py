"""H3-10 (AP55) : le relevé des clés d'empire.yaml lues par le code, chacune avec son essai.

Tests d'acceptation de l'auteur neuf du paquet H3, écrits avant le code
([source privée], H3-10). Le critère H3-10c,
amendé par la correction H4 (H4-1, [source privée]), revient à sa forme stricte
par le paquet R39, part de J5 ([source privée]) :
l'auteur neuf de ce paquet a récrit ce qui touche H3-10c et H3-10d, et seulement cela. Le soldat
ne récrit pas ce fichier.

Le relevé est un fichier du harnais, `tests/config/donnees/releve_r39.yaml`, une table
`clé: {statut, essai, lecteur, raison}`, sans autre champ. Les clés sont celles du schéma :
chaque propriété de second rang (`section.cle`), une section sans propriété en propre
(`monarque`), et, pour `generaux`, chaque champ d'un général (`generaux.*.champ`).

Une clé est lue quand son nom pointé entier est une chaîne littérale du code de
`src/empire_harnais/` ou de `plugins/`, docstrings exclues, ou le début d'une telle chaîne suivi
d'un point ; sinon le relevé nomme son `lecteur`, `<chemin>:<ligne>`, une ligne du code de
`src/empire_harnais/`, de `plugins/` ou de `profils/` qui porte le dernier segment de la clé
(H4-1 : un script de profil, tel `profils/tresorier/scripts/banque/releve.py`, est du code du
harnais).

H3-10c strict. Une clé lue a son lecteur et son essai ; aucune entrée ne porte de `reste`.
L'essai d'une clé lue est l'un de ces trois :
(a) une fonction `test_r39_<section>__<clé>` (ou `test_r39_<section>` pour une section sans
    propriété) déjà présente au commit d55d3f4, jugée à J1 comme l'essai de cette clé
    (`ESSAIS_J1`, relevé de `git show d55d3f4:<chemin>`) ;
(b) une fonction de test qui pose deux valeurs distinctes de la clé dans le même cas et juge deux
    sorties différentes du harnais, lue une à une par l'auteur de H4 : la liste fermée
    `ESSAIS_DEUX_VALEURS` ;
(c) pour une clé de `CLES_J5` et pour elle seule (les 178 clés que le relevé portait avec
    `reste: "R39, part de J5"` au commit 8b083fb) : `tests/<dossier>/test_r39_j5.py::
    test_r39_<section>__<clé>`, le `*` des généraux retiré, une fonction de premier rang qu'aucune
    marque ne saute, dont le corps nomme le dernier segment de la clé, dans un dossier du lot de
    sa section (`LOTS`). Qu'elle pose deux valeurs distinctes de la clé dans le même cas et juge
    deux sorties différentes de ce que rend le harnais, jamais la seule valeur relue par
    l'accesseur, le Contrôleur le juge.
« Le même cas » : la même scène, seule la valeur de la clé change entre les deux passages
comparés. « Deux sorties du harnais » : une sortie de fonction, un fichier écrit, un refus, un
texte rendu, un événement écrit, un chemin choisi, une décision.

H3-10d amendé. Une clé `sans_lecteur` porte sa raison, trois mots au moins, ni essai ni
lecteur. Si un littéral du code la lit, ou si elle est de `CLES_J5`, la raison nomme aussi le
lecteur, `<chemin>:<ligne>` (sous `src/empire_harnais/`, `plugins/` ou `profils/`), une ligne qui
porte le dernier segment de la clé : une clé que seule l'API lit, sans effet sur ce que rend le
harnais, n'est pas comptée lue (R39, [source privée]).

`fusionner` et `fautes_du_lot` servent au soldat de chaque lot et à la fusion (spec du paquet,
« Le fragment » et « La fusion ») : un fragment se juge comme s'il était fusionné au relevé.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
SCHEMA = DEPOT / "src" / "empire_harnais" / "schema" / "empire.schema.json"
RELEVE = DEPOT / "tests" / "config" / "donnees" / "releve_r39.yaml"
CODE = (DEPOT / "src" / "empire_harnais", DEPOT / "plugins")
RACINES_DU_LECTEUR = ("src/empire_harnais/", "plugins/", "profils/")
STATUTS = {"lue", "sans_lecteur"}
MOTS_DE_RAISON = 3
COMMIT_J1 = "d55d3f4"
FICHIER_DU_SOLDAT = "tests/config/test_r39_cles_lues.py"
# H3-10a : les seuls champs d'une entrée du relevé ; `reste` n'en est plus (H3-10c strict).
CHAMPS = ("statut", "essai", "lecteur", "raison")
# Les champs d'une entrée d'un fragment de lot (spec du paquet R39, « Le fragment »).
CHAMPS_DU_FRAGMENT = frozenset({"statut", "essai", "raison"})
FICHIER_J5 = "test_r39_j5.py"
MARQUES_QUI_SAUTENT = frozenset({"skip", "skipif", "xfail"})
LIEU = re.compile(r"((?:src/empire_harnais|plugins|profils)/[\w./-]+\.py):(\d+)")
# Les dossiers de tests lancés en entier hors du bac ([source privée]) :
# `chemins` n'est le dossier d'aucun lot ; `observateur`, seul lecteur de ses clés, est celui du
# lot L3, et son fichier J5 se juge dans la part hors du bac (spec du paquet R39).
DOSSIERS_HORS_DU_BAC = frozenset({"chemins", "observateur"})
DOSSIERS_HORS_DU_BAC_ADMIS = frozenset({"observateur"})

# (a) Les 117 fonctions test_r39_* du commit d55d3f4, relevées le 19/11 par
# `git grep -l "def test_r39_" d55d3f4 -- tests` puis `git show d55d3f4:<chemin>` (AST).
ESSAIS_J1 = frozenset(
    {
        "tests/banc/test_j2_rejeu.py::test_r39_amelioration__cibles",
        "tests/banc/test_j2_rejeu.py::test_r39_amelioration__epsilon",
        "tests/banc/test_j2_rejeu.py::test_r39_amelioration__patience",
        "tests/banc/test_j2_rejeu.py::test_r39_amelioration__plancher",
        "tests/banc/test_j2_rejeu.py::test_r39_amelioration__taille_outil_lignes",
        "tests/controle/test_r39_cles.py::test_r39_controle__adverse",
        "tests/controle/test_r39_cles.py::test_r39_controle__couches_actives",
        "tests/controle/test_r39_cles.py::test_r39_controle__criteres_intensite",
        "tests/controle/test_r39_cles.py::test_r39_controle__echantillon",
        "tests/controle/test_r39_cles.py::test_r39_controle__intensite_defaut",
        "tests/controle/test_r39_cles.py::test_r39_controle__intensite_initiale_general",
        "tests/controle/test_r39_cles.py::test_r39_controle__intensite_max_bot_non_releve",
        "tests/controle/test_r39_cles.py::test_r39_controle__passage",
        "tests/controle/test_r39_cles.py::test_r39_controle__routine",
        "tests/controle/test_r39_cles.py::test_r39_controle__selection_aveugle",
        "tests/controle/test_r39_cles.py::test_r39_controle__zone_dangereuse",
        "tests/controle/test_r39_cles.py::test_r39_modeles__controleur",
        "tests/controle/test_r39_cles.py::test_r39_modeles__executants",
        "tests/controle/test_r39_cles.py::test_r39_modeles__juge_goal",
        "tests/controle/test_r39_cles.py::test_r39_profils__controleur",
        "tests/controle/test_r39_cles.py::test_r39_profils__controleur_skills",
        "tests/controle/test_r39_cles.py::test_r39_revue__relecteurs_code",
        "tests/controle/test_r39_cles.py::test_r39_revue__relecteurs_livrables_clients",
        "tests/controle/test_r39_cles.py::test_r39_revue__severites",
        "tests/controle/test_r39_cles.py::test_r39_revue__statuts",
        "tests/controle/test_r39_cles.py::test_r39_revue__verdict_global",
        "tests/decision/test_r39_decision.py::test_r39_decision__audit_questions",
        "tests/decision/test_r39_decision.py::test_r39_decision__delphi_tours",
        "tests/decision/test_r39_decision.py::test_r39_decision__diversite_finalistes_min",
        "tests/decision/test_r39_decision.py::test_r39_decision__finalistes",
        "tests/decision/test_r39_decision.py::test_r39_decision__grille",
        "tests/decision/test_r39_decision.py::test_r39_decision__objectifs",
        "tests/decision/test_r39_decision.py::test_r39_decision__options_en_parallele",
        "tests/decision/test_r39_decision.py::test_r39_decision__p3_controles",
        "tests/decision/test_r39_decision.py::test_r39_decision__paliers",
        "tests/decision/test_r39_decision.py::test_r39_decision__raisons_contraires",
        "tests/decision/test_r39_decision.py::test_r39_decision__refroidissement_d3",
        "tests/decision/test_r39_decision.py::test_r39_decision__revue_echantillon",
        "tests/decision/test_r39_decision.py::test_r39_decision__saturation_passes",
        "tests/decision/test_r39_decision.py::test_r39_decision__scenarios",
        "tests/decision/test_r39_decision.py::test_r39_decision__scoring",
        "tests/decision/test_r39_decision.py::test_r39_decision__second_ordre",
        "tests/decision/test_r39_decision.py::test_r39_decision__signal_alerte",
        "tests/decision/test_r39_decision.py::test_r39_decision__temps",
        "tests/evaluateur/test_budget.py::test_r39_budget__au_plafond",
        "tests/evaluateur/test_budget.py::test_r39_budget__avertissement",
        "tests/evaluateur/test_budget.py::test_r39_budget__campagne",
        "tests/evaluateur/test_budget.py::test_r39_budget__facteur_exception",
        "tests/lecons/test_r39.py::test_r39_lecons__max_par_mission",
        "tests/lecons/test_r39.py::test_r39_lecons__verdicts",
        "tests/marechale/test_r39_marechale.py::test_r39_boards__campagne",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__contexte_soul_pages",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__marechale_seuil",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__outils_noyau",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__outils_permanents_max",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__resume_soldat_tokens",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__salons",
        "tests/marechale/test_r39_marechale.py::test_r39_organisation__sorties_synthese",
        "tests/patron/test_j2_r39_patron.py::test_r39_decision__archetypes",
        "tests/patron/test_j2_r39_patron.py::test_r39_decision__options_min",
        "tests/patron/test_j2_r39_patron.py::test_r39_modeles__generateurs_familles",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__activites_continues",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__barreau_minimal",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__bloc_intention_lignes",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__classement",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__debrief_questions",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__etapes",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__gardiens",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__mouvements",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__portes",
        "tests/patron/test_j2_r39_patron.py::test_r39_patron__premortem_soldats",
        "tests/patron/test_r39_monarque.py::test_r39_monarque",
        "tests/patron/test_r39_monarque.py::test_r39_monarque_est_un_reglage_lu_par_le_patron",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__actif",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__chaleur_comparaison",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__chaleur_seuil",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__complaisance",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__importance",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__raisons_a_redire",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__refroidissement",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__regret_horizons",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__revues",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__rumination_tours",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__sure",
        "tests/personnel/test_r39_personnel.py::test_r39_personnel__temoins",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__agent",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__cartes",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__checkpoints",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__constats",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__delegation",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__environnement",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__goals",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__kanban",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__orchestrateur",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__plugins",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__terminal",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__tool_loop_guardrails",
        "tests/releve/test_j2_cles_hermes.py::test_r39_hermes__version_verifiee",
        "tests/releve/test_j2_cles_hermes.py::test_r39_organisation__plafond_agents",
        "tests/routines/test_r39.py::test_r39_alertes__briefing",
        "tests/routines/test_r39.py::test_r39_alertes__discord",
        "tests/routines/test_r39.py::test_r39_alertes__niveaux",
        "tests/routines/test_r39.py::test_r39_alertes__registre",
        "tests/routines/test_r39.py::test_r39_alertes__seuil_incident",
        "tests/routines/test_r39.py::test_r39_briefings__heures",
        "tests/routines/test_r39.py::test_r39_briefings__moments",
        "tests/routines/test_r39.py::test_r39_canaux__bots_discord",
        "tests/routines/test_r39.py::test_r39_canaux__quotidien",
        "tests/routines/test_r39.py::test_r39_canaux__telegram",
        "tests/routines/test_r39.py::test_r39_canaux__urgent",
        "tests/routines/test_r39.py::test_r39_enlisement__corrections_avant_reconception",
        "tests/routines/test_r39.py::test_r39_enlisement__echecs_avant_releve",
        "tests/routines/test_r39.py::test_r39_enlisement__pilote",
        "tests/routines/test_r39.py::test_r39_enlisement__refus",
        "tests/routines/test_r39.py::test_r39_enlisement__repetitions",
        "tests/routines/test_r39.py::test_r39_suivi__intervalle",
        "tests/routines/test_r39.py::test_r39_tolerances__ecart_delai_exception",
    }
)

ESSAIS_DEUX_VALEURS = {
    "adverse.motifs": "tests/adverse/test_fin_r_cli.py::test_r_9_essai_a_deux_valeurs_des_motifs_par_le_fichier",
    "orion.catalogues": "tests/generaux_bloc/test_h2_routines.py::test_h2_18_les_catalogues_vers_orion_catalogues",
    "orion.peremption_s": "tests/orion/test_fin_a1_sources.py::test_a1_2_peremption_du_flux_a_deux_valeurs",
    "orion.prix": "tests/orion/test_fin_a1_sources.py::test_a1_3_la_table_des_prix_a_deux_valeurs",
    "commandes.hermes": "tests/playbooks/test_instancier.py::test_le_profil_et_la_commande_hermes_sont_des_reglages",
    "controle.audit": "tests/controle/test_v2_4_audit.py::test_v24_2_commandes_test_a_deux_valeurs",
    "crise.adjoint_au_dela": "tests/crise/test_fin_k_reglages.py::test_k_13_adjoint_au_dela",
    "crise.cycle": "tests/crise/test_fin_k_reglages.py::test_k_13_cycle",
    "crise.cycle_temps": "tests/crise/test_fin_k_reglages.py::test_k_13_cycle_temps",
    "crise.declencheurs": "tests/crise/test_fin_k_reglages.py::test_k_13_declencheurs",
    "crise.horloges": "tests/crise/test_fin_k_ecrits.py::test_k_13_liste_lit_les_horloges",
    "crise.jesip": "tests/crise/test_fin_k_reglages.py::test_k_13_options_min_et_jesip",
    "crise.logistique": "tests/crise/test_v2_5_reglages.py::test_v25_10_logistique_repas",
    "crise.mode2_analyse": "tests/crise/test_fin_k_reglages.py::test_k_13_mode2_analyse",
    "crise.modes": "tests/crise/test_correction_b_approbation.py::test_11_deux_valeurs_de_crise_modes_le_rang_0_suit_la_cle",
    "crise.options_min": "tests/crise/test_fin_k_reglages.py::test_k_13_options_min_et_jesip",
    "crise.periode": "tests/crise/test_fin_k_reglages.py::test_k_13_periode",
    "crise.retex": "tests/crise/test_fin_k_reglages.py::test_k_13_retex",
    "crise.seuils_outils": "tests/routines/test_correction_b_branchements.py::test_12_deux_valeurs_du_seuil_le_briefing_suit_la_cle",
    "crise.suites": "tests/crise/test_v2_5_reglages.py::test_v25_10_suites_issues_min",
    "effet.brassage": "tests/routines/test_fin_p2_reglages.py::test_fin_p2_r39_effet__brassage__activite_min",
    "effet.burnup_points": "tests/routines/test_fin_p2_reglages.py::test_fin_p2_r39_effet__burnup_points",
    "effet.fiches": "tests/routines/test_fin_p2_reglages.py::test_fin_p2_r39_effet__fiches",
    "effet.statuts_verifies": "tests/routines/test_fin_p2_reglages.py::test_fin_p2_r39_effet__statuts_verifies",
    "enlisement.agir": "tests/routines/test_fin_l3_enlisement.py::test_l3_9_a_blanc_rien_ne_part_puis_l_acte_se_fait",
    "evaluateur.rapports": "tests/evaluateur/test_fin_e_usage.py::test_e7_le_rapport_ecrit_relu_jamais_ecrase",
    "evaluateur.recommandation": "tests/evaluateur/test_fin_e_selection.py::test_e15_prix_d_abord_et_sa_marge",
    "flux.outils_approbation": "tests/config/test_r39_cles_lues.py::test_r39_flux__outils_approbation",
    "flux.statuts_approbation": "tests/config/test_r39_cles_lues.py::test_r39_flux__statuts_approbation",
    "flux.statuts_sous_agent": "tests/config/test_r39_cles_lues.py::test_r39_flux__statuts_sous_agent",
    "flux.types_approbation": "tests/config/test_r39_cles_lues.py::test_r39_flux__types_approbation",
    "gardes.blocage": "tests/gardes/test_v2_2_cartes.py::test_v22_5_natures_a_deux_valeurs",
    "gardes.carte_finie": "tests/gardes/test_v2_2_cartes.py::test_v22_3_etats_a_deux_valeurs",
    "gardes.carte_neuve": "tests/gardes/test_v2_2_ecriture.py::test_v22_9_intention_a_deux_valeurs",
    "gardes.enumerations": "tests/gardes/test_v2_2_outils.py::test_v22_8_enumerations_a_deux_valeurs",
    "gardes.fin_sans_action": "tests/gardes/test_v2_2_cartes.py::test_v22_2_hors_actions_vide_un_commentaire_compte",
    "gardes.flux": "tests/gardes/test_v2_2_robustesse.py::test_v22_13_flux_a_deux_valeurs",
    "gardes_forge.flux": "tests/gardes_forge/test_v2_10_robustesse.py::test_v210_8_essai_flux_vrai_puis_faux",
    "gardes_forge.outils": "tests/gardes_forge/test_v2_10_rappel.py::test_v210_1_reglages_appelables_relus_a_chaque_appel",
    "generaux.*.alerte_delai_fatal": "tests/config/test_integ_v2_cles.py::test_v2_alerte_delai_fatal_deux_valeurs_deux_rendus",
    "generaux.*.alerte_echeance": "tests/poste/test_c13_releve.py::test_c13_6_le_delai_d_alerte_est_dans_le_reveil",
    "generaux.*.appel": "tests/playbooks/test_v2_8_roles_jetons.py::test_v28_13_planifier_rend_l_appel_de_l_assignee",
    "generaux.*.expediteurs": "tests/poste/test_c13_releve.py::test_c13_4_essai_un_motif_puis_aucun",
    "generaux.*.plafond_passage": "tests/poste/test_c13_releve.py::test_c13_5_le_plafond_par_dossier_et_par_passage",
    "generaux.*.rattrapage": "tests/poste/test_c13_releve.py::test_c13_5_le_rattrapage_borne_la_premiere_lecture",
    "generaux.*.reveils_max": "tests/poste/test_c13_releve.py::test_c13_7_reveils_max_abandonne_sans_silence",
    "generaux.*.seuil_alerte": "tests/marechale/test_v2_7_rendu.py::test_v27_10_essai_seuil_alerte_500_et_800",
    "generaux.*.texte_entier_max": "tests/poste/test_c13_releve.py::test_c13_4_texte_entier_max_dans_la_carte",
    "generaux.*.veille_horaire": "tests/config/test_integ_v2_cles.py::test_v2_veille_horaire_deux_valeurs_deux_rendus",
    "hermes.compression": "tests/config/test_integ_v2_cles.py::test_v2_6_hermes_compression_poussee_deux_valeurs",
    "hermes.skills": "tests/config/test_integ_v2_cles.py::test_v2_7_hermes_skills_poussees_deux_valeurs",
    "irreversible.outils_ecriture": "tests/config/test_r39_cles_lues.py::test_r39_irreversible__outils_ecriture",
    "irreversible.zone_ecriture": "tests/irreversible/test_c2_ecriture.py::test_c2_22_la_cle_de_la_zone",
    "lecons.motifs_dossier": "tests/lecons/test_v2_4_lecons.py::test_v24_9_une_situation_ne_nomme_pas_un_dossier",
    "modeles.soldats": "tests/generaux_bloc/test_h6_delegation.py::test_h6_2_deux_valeurs_de_modeles_soldats",
    "organisation.envergure_max": "tests/organisation/test_v2_7_organisation.py::test_v27_2_essai_envergure_max_huit_sous_sept_et_sous_huit",
    "organisation.ledger_fenetre": "tests/organisation/test_v2_7_skills_ledger_taille.py::test_v27_8_essai_ledger_fenetre_une_semaine_et_un_jour",
    "organisation.outils_noyau_correspondance": "tests/controle/test_fin_i_outils.py::test_i_9_deux_valeurs_de_la_correspondance",
    "organisation.taille": "tests/organisation/test_v2_7_skills_ledger_taille.py::test_v27_9_essai_fichier_lignes_400_et_500",
    "patron.matrice_portes": "tests/patron/test_fin_p1_matrice.py::test_p1_7_cle_a_deux_valeurs",
    "playbooks.source": "tests/playbooks/test_v2_8_index_installer.py::test_v28_15_source_et_destination_par_reglage",
    "principal.nom": "tests/marechale/test_fin_i_instance.py::test_i_1_deux_noms_deux_textes",
    "principal.titre": "tests/marechale/test_fin_i_instance.py::test_i_1_deux_titres_deux_textes",
    "pulse.explications": "tests/config/test_r39_cles_lues.py::test_r39_pulse__explications",
    "pulse.hermes_defauts": "tests/pulse/test_chiffrage_cli.py::test_c4_11_le_seuil_du_double_vient_des_reglages",
    "pulse.profils_scripts": "tests/pulse/test_recenser.py::test_l_annotation_des_profils_se_regle_dans_empire_yaml",
    "tracabilite.boards": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_boards",
    "tracabilite.recette": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_recette",
    "tracabilite.rejeu": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_rejeu_tenu",
    "tracabilite.revue": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_revue_archive",
    "tracabilite.statuts_ignores": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_statuts_ignores",
    "tracabilite.tests": "tests/tracabilite/test_fin_p3_reglages.py::test_fin_p3_r39_tracabilite_tests",
}

# (c) Les 178 clés lues que le relevé portait avec `essai: null` et `reste: "R39, part de J5"` au
# commit 8b083fb, tirées du relevé par script le 19/11 (spec du paquet R39, « Les lots »).
CLES_J5 = frozenset(
    {
        "adverse.tours",
        "orion.boards",
        "orion.complet",
        "orion.couts",
        "orion.demande",
        "orion.flux",
        "orion.page",
        "orion.projets",
        "orion.tableau",
        "banc.armes",
        "banc.fichier_pieges",
        "banc.marqueurs",
        "banc.motifs",
        "banc.orchestrateur",
        "banc.taille_max_octets",
        "bases.attente_verrou_ms",
        "bases.copie",
        "boards.production",
        "carnet.dossier",
        "carnet.flux",
        "carnet.fumee_delai_s",
        "carnet.marque_hypothese",
        "carnet.origines",
        "carnet.rappel_max",
        "carnet.tete_max",
        "chemins.banc_cache",
        "chemins.empire",
        "chemins.flux",
        "chemins.hermes",
        "chemins.personnel",
        "chemins.services_demarrage",
        "citations.registres",
        "controle.observation",
        "crise.allume",
        "crise.classement",
        "crise.documents",
        "crise.dossier",
        "crise.exercice",
        "crise.fatigue",
        "crise.personnelle",
        "crise.previens",
        "crise.redescente",
        "crise.reflexion",
        "crise.releve_chef",
        "crise.scenarios",
        "crise.silence",
        "crise.sortie",
        "crise.suppleant",
        "dependances.catalogue",
        "dependances.essai",
        "dependances.fournisseurs",
        "dependances.plugins",
        "dependances.sources",
        "dependances.strict",
        "depot.branche",
        "depot.delai_s",
        "depot.exclus",
        "depot.git_dir",
        "depot.gitleaks",
        "depot.mode",
        "depot.permis",
        "depot.releve",
        "depot.sensibles",
        "effet.campagne",
        "effet.recette",
        "enlisement.delai_commande_s",
        "evaluateur.index",
        "evaluateur.usage",
        "extensions.armurerie",
        "flux.appels_modele",
        "flux.enrichir_sessions",
        "flux.kanban",
        "flux.prefixes_refus",
        "flux.statuts_outil",
        "flux.tic",
        "garde.crontab_chemins",
        "garde.dossier_alias",
        "garde.dossier_autorisations",
        "garde.etat",
        "garde.journal",
        "garde.profils_en_service",
        "garde.proteger_autorisations",
        "gardes.avant_p5",
        "gardes.delai_s",
        "gardes.skill_manage",
        "gardes_forge.catastrophiques",
        "gardes_forge.delai_s",
        "gardes_forge.exceptions",
        "gardes_forge.general",
        "gardes_forge.profils",
        "gardes_forge.sous_commandes",
        "generaux.*.actions_sans_porte",
        "generaux.*.banque",
        "generaux.*.boites",
        "generaux.*.chef",
        "generaux.*.compte_rendu",
        "generaux.*.intervalle_releve",
        "generaux.*.max_turns",
        "generaux.*.outils_permanents_max",
        "generaux.*.plafonds_jour",
        "generaux.*.terminal",
        "irreversible.autorisation_hors_agents",
        "irreversible.classes",
        "irreversible.classes_instance",
        "irreversible.genres_du_monarque",
        "irreversible.lanceurs",
        "irreversible.marqueur_go",
        "irreversible.outils_surs",
        "irreversible.validite_go",
        "irreversible.verrou_plafonds",
        "lecons.listes",
        "lecons.remplacement_seul",
        "long_cours.contexte",
        "long_cours.retours_conversion_notification",
        "long_cours.socle_instabilite_max",
        "long_cours.socle_niveau_min",
        "long_cours.socle_rapports",
        "modeles.selection",
        "observateur.delai_commande_s",
        "observateur.etat",
        "observateur.fille",
        "observateur.redacteur",
        "observateur.registre_problemes",
        "observateur.stale_max",
        "patron.boucle_max_tours",
        "patron.controle_carte_portes",
        "patron.exploration",
        "patron.fin",
        "patron.journal",
        "patron.mentions_interdites",
        "patron.niveaux",
        "patron.outils_obligatoires_des",
        "patron.p4_tours_max",
        "patron.questions_manquantes_portes",
        "patron.sortie_lignes_max",
        "playbooks.auteur",
        "playbooks.cle_idempotence",
        "playbooks.delai_commande_s",
        "playbooks.dossier",
        "playbooks.dossier_verrous",
        "playbooks.etapes_irreversibles",
        "playbooks.portes_par_etape",
        "playbooks.prefixe_cle",
        "playbooks.profils",
        "playbooks.skill_index",
        "portes.assignation",
        "portes.carte",
        "portes.cloture",
        "portes.commandes",
        "portes.fichiers",
        "portes.lectures",
        "portes.navigateur",
        "portes.tableau",
        "profils.orchestrateur",
        "profils.suffixe_essai",
        "pulse.cout",
        "pulse.hermes_code",
        "pulse.launchd",
        "pulse.motifs_chaines",
        "pulse.motifs_modele",
        "pulse.profils",
        "pulse.regles",
        "pulse.retours",
        "pulse.sources",
        "registres.ecriture_ancree",
        "registres.probleme",
        "registres.relectures",
        "registres.verrou_attente_s",
        "releve.delai_commande_s",
        "releve.dossier",
        "releve.reecrits_par_hermes",
        "releve.secrets_non_lus",
        "releve.suivis",
        "releve.verrou_routines_s",
        "secrets.motifs",
        "suivi.cartes_datees",
        "suivi.coordination_min",
        "tracabilite.explications",
    }
)

# Les trois lots du paquet R39 : des sections entières, et les dossiers de tests où chaque lot,
# et lui seul, écrit son fichier `test_r39_j5.py` (spec du paquet R39, « Les lots »).
LOTS = {
    "L1": {
        "sections": (
            "boards",
            "bases",
            "citations",
            "controle",
            "crise",
            "garde",
            "generaux",
            "irreversible",
            "lecons",
            "patron",
        ),
        "dossiers": (
            "cartes",
            "citations",
            "controle",
            "creation",
            "crise",
            "garde",
            "generaux_bloc",
            "irreversible",
            "lanceurs",
            "lecons",
            "organisation",
            "patron",
            "poste",
        ),
    },
    "L2": {
        "sections": (
            "adverse",
            "chemins",
            "depot",
            "effet",
            "enlisement",
            "flux",
            "gardes",
            "long_cours",
            "portes",
            "pulse",
            "releve",
            "suivi",
            "tracabilite",
        ),
        "dossiers": (
            "adverse",
            "depot",
            "flux",
            "gardes",
            "portes",
            "pulse",
            "releve",
            "routines",
            "tracabilite",
        ),
    },
    "L3": {
        "sections": (
            "orion",
            "banc",
            "carnet",
            "dependances",
            "evaluateur",
            "extensions",
            "gardes_forge",
            "modeles",
            "observateur",
            "playbooks",
            "profils",
            "registres",
            "secrets",
        ),
        "dossiers": (
            "orion",
            "armurerie",
            "banc",
            "carnet",
            "dependances",
            "evaluateur",
            "gardes_forge",
            "observateur",
            "playbooks",
            "registres",
        ),
    },
}


def _resoudre(noeud: dict, defs: dict) -> dict:
    while isinstance(noeud, dict) and "$ref" in noeud:
        noeud = defs[noeud["$ref"].rsplit("/", 1)[-1]]
    return noeud


@lru_cache(maxsize=1)
def cles_du_schema() -> tuple[str, ...]:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    defs = schema.get("$defs", {})
    cles: list[str] = []
    for section, brut in schema["properties"].items():
        noeud = _resoudre(brut, defs)
        proprietes = noeud.get("properties")
        ouvertes = noeud.get("additionalProperties")
        if not proprietes and isinstance(ouvertes, dict):
            champs = _resoudre(ouvertes, defs).get("properties") or {}
            cles += [f"{section}.*.{champ}" for champ in champs]
        elif proprietes:
            cles += [f"{section}.{cle}" for cle in proprietes]
        else:
            cles.append(section)
    return tuple(cles)


def _docstrings(arbre: ast.AST) -> set[int]:
    vus = set()
    for n in ast.walk(arbre):
        corps = getattr(n, "body", None)
        if (
            isinstance(
                n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and corps
            and isinstance(corps[0], ast.Expr)
            and isinstance(corps[0].value, ast.Constant)
        ):
            vus.add(id(corps[0].value))
    return vus


@lru_cache(maxsize=1)
def litteraux_du_code() -> frozenset[str]:
    textes: set[str] = set()
    for racine in CODE:
        for fichier in racine.rglob("*.py"):
            if "__pycache__" in fichier.parts:
                continue
            arbre = ast.parse(fichier.read_text(encoding="utf-8"))
            docs = _docstrings(arbre)
            for n in ast.walk(arbre):
                if (
                    isinstance(n, ast.Constant)
                    and isinstance(n.value, str)
                    and id(n) not in docs
                ):
                    textes.add(n.value)
    return frozenset(textes)


def lue_par_un_litteral(cle: str) -> bool:
    if "*" in cle:
        return False
    return any(t == cle or t.startswith(cle + ".") for t in litteraux_du_code())


def _releve() -> dict:
    assert RELEVE.is_file(), f"{RELEVE} absent : le relevé n'est pas écrit"
    donnees = yaml.safe_load(RELEVE.read_text(encoding="utf-8"))
    assert isinstance(donnees, dict), "le relevé : une table clé vers entrée"
    return donnees


def _fonctions(chemin: Path) -> set[str]:
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    noms = set()
    for n in arbre.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            noms.add(n.name)
        elif isinstance(n, ast.ClassDef):
            noms |= {
                f"{n.name}::{f.name}"
                for f in n.body
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
    return noms


def nom_j1(cle: str) -> str:
    """Le nom de l'essai de J1 d'une clé : `test_r39_<section>__<clé>`, le `*` des généraux
    retiré ; `test_r39_<section>` pour une section sans propriété."""
    if "." not in cle:
        return f"test_r39_{cle}"
    section, _, reste = cle.partition(".")
    return f"test_r39_{section}__{reste.removeprefix('*.')}"


# Le nom de l'essai (c) de chaque clé de CLES_J5, vers sa clé.
NOMS_J5 = {nom_j1(cle): cle for cle in CLES_J5}


def lot_de(cle: str) -> str | None:
    """Le lot de la section de la clé, ou None."""
    section = cle.partition(".")[0]
    return next((lot for lot, v in LOTS.items() if section in v["sections"]), None)


def essais_admis(cle: str) -> set[str]:
    """Les essais (a) ou (b) que le relevé peut nommer pour une clé lue hors de CLES_J5."""
    nom = nom_j1(cle)
    admis = {
        e
        for e in ESSAIS_J1
        if e.split("::")[-1] == nom
        or ("." not in cle and e.split("::")[-1].startswith(nom + "_"))
    }
    if cle in ESSAIS_DEUX_VALEURS:
        admis.add(ESSAIS_DEUX_VALEURS[cle])
    return admis


def _essai_manque(cle: str, essai) -> str | None:
    if not isinstance(essai, str) or "::" not in essai:
        return (
            f"{cle} : essai {essai!r}, la forme tests/<chemin>.py::<fonction> attendue"
        )
    chemin, _, fonction = essai.partition("::")
    fichier = DEPOT / chemin
    if not chemin.startswith("tests/") or not fichier.is_file():
        return f"{cle} : essai {essai!r}, fichier introuvable sous tests/"
    if not fonction.split("::")[-1].startswith("test") or fonction not in _fonctions(
        fichier
    ):
        return f"{cle} : essai {essai!r}, fonction de test introuvable"
    if cle.rsplit(".", 1)[-1] not in fichier.read_text(encoding="utf-8"):
        return f"{cle} : essai {essai!r}, le module ne nomme pas la clé"
    return None


def _premier_rang(
    texte: str, nom: str
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    for n in ast.parse(texte).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nom:
            return n
    return None


def _marques(fonction: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    noms = set()
    for d in fonction.decorator_list:
        cible = d.func if isinstance(d, ast.Call) else d
        if isinstance(cible, ast.Attribute):
            noms.add(cible.attr)
        elif isinstance(cible, ast.Name):
            noms.add(cible.id)
    return noms


def _corps(texte: str, fonction: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Le texte des décorateurs et du corps, sans la ligne `def` ni la docstring."""
    corps = fonction.body
    if (
        corps
        and isinstance(corps[0], ast.Expr)
        and isinstance(corps[0].value, ast.Constant)
        and isinstance(corps[0].value.value, str)
    ):
        corps = corps[1:]
    morceaux = [*fonction.decorator_list, *corps]
    return "\n".join(ast.get_source_segment(texte, m) or "" for m in morceaux)


def _essai_j5_manque(cle: str, essai) -> str | None:
    """(c) : l'essai d'une clé de CLES_J5, dans un fichier J5 d'un dossier de son lot."""
    lot = lot_de(cle)
    nom = nom_j1(cle)
    if lot is None:
        return f"{cle} : section hors des lots"
    dossiers = LOTS[lot]["dossiers"]
    if not isinstance(essai, str) or essai.count("::") != 1:
        return f"{cle} : essai {essai!r}, tests/<dossier>/{FICHIER_J5}::{nom} attendu"
    chemin, _, fonction = essai.partition("::")
    dossier, _, fichier = chemin.removeprefix("tests/").rpartition("/")
    if (
        not chemin.startswith("tests/")
        or fichier != FICHIER_J5
        or dossier not in dossiers
    ):
        return (
            f"{cle} : essai {essai!r}, un fichier {FICHIER_J5} d'un dossier du lot {lot} "
            f"attendu ({', '.join(dossiers)})"
        )
    if fonction != nom:
        return f"{cle} : essai {essai!r}, la fonction {nom} attendue"
    source = DEPOT / chemin
    if not source.is_file():
        return f"{cle} : essai {essai!r}, fichier introuvable"
    texte = source.read_text(encoding="utf-8")
    noeud = _premier_rang(texte, fonction)
    if noeud is None:
        return f"{cle} : essai {essai!r}, fonction de premier rang introuvable"
    if _marques(noeud) & MARQUES_QUI_SAUTENT:
        return f"{cle} : essai {essai!r}, une marque le saute"
    if cle.rsplit(".", 1)[-1] not in _corps(texte, noeud):
        return f"{cle} : essai {essai!r}, son corps ne nomme pas la clé"
    return None


def _essai_de_la_cle_manque(cle: str, essai) -> str | None:
    """H3-10c strict : une clé lue nomme son essai, (c) pour CLES_J5, (a) ou (b) sinon."""
    if essai is None:
        return f"{cle} : lue sans essai"
    if cle in CLES_J5:
        return _essai_j5_manque(cle, essai)
    admis = essais_admis(cle)
    if essai not in admis:
        return f"{cle} : essai {essai!r}, attendu l'un de {sorted(admis)}"
    return _essai_manque(cle, essai)


def _lecteur_manque(cle: str, lecteur) -> str | None:
    if lecteur is None:
        if lue_par_un_litteral(cle):
            return None
        return (
            f"{cle} : aucun littéral ne la lit, et le relevé ne nomme pas son lecteur"
        )
    chemin, _, ligne = str(lecteur).rpartition(":")
    fichier = DEPOT / chemin
    if (
        not chemin.startswith(RACINES_DU_LECTEUR)
        or not fichier.is_file()
        or not ligne.isdigit()
    ):
        return (
            f"{cle} : lecteur {lecteur!r}, la forme <chemin du code>:<ligne> attendue"
        )
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    n = int(ligne)
    if not 1 <= n <= len(lignes) or cle.rsplit(".", 1)[-1] not in lignes[n - 1]:
        return f"{cle} : lecteur {lecteur!r}, la ligne ne porte pas la clé"
    return None


def _raison_nomme_son_lecteur(cle: str, raison: str) -> bool:
    segment = cle.rsplit(".", 1)[-1]
    for chemin, ligne in LIEU.findall(raison):
        fichier = DEPOT / chemin
        if not fichier.is_file():
            continue
        lignes = fichier.read_text(encoding="utf-8").splitlines()
        if 1 <= int(ligne) <= len(lignes) and segment in lignes[int(ligne) - 1]:
            return True
    return False


def _sans_lecteur_manque(cle: str, entree: dict) -> list[str]:
    """H3-10d amendé : la raison, trois mots au moins ; ni essai ni lecteur ; le lecteur nommé
    dans la raison quand un littéral lit la clé ou qu'elle est de CLES_J5."""
    fautes = []
    raison = entree.get("raison")
    if not isinstance(raison, str) or len(raison.split()) < MOTS_DE_RAISON:
        fautes.append(f"{cle} : gardée sans sa raison écrite")
    elif (cle in CLES_J5 or lue_par_un_litteral(cle)) and not (
        _raison_nomme_son_lecteur(cle, raison)
    ):
        fautes.append(
            f"{cle} : la raison ne nomme pas son lecteur, <chemin du code>:<ligne> "
            f"qui porte « {cle.rsplit('.', 1)[-1]} »"
        )
    if entree.get("essai") is not None:
        fautes.append(f"{cle} : sans lecteur, et un essai nommé")
    if entree.get("lecteur") is not None:
        fautes.append(f"{cle} : sans lecteur, et un lecteur nommé")
    return fautes


def fautes_de_l_entree(cle: str, entree) -> list[str]:
    """Toutes les règles de ce fichier sur une entrée du relevé."""
    if not isinstance(entree, dict) or entree.get("statut") not in STATUTS:
        return [f"{cle} : statut inconnu"]
    fautes = [
        f"{cle} : champ {c!r} hors de la table"
        for c in sorted(set(entree) - set(CHAMPS))
    ]
    if entree["statut"] == "lue":
        fautes += [
            m
            for m in (
                _lecteur_manque(cle, entree.get("lecteur")),
                _essai_de_la_cle_manque(cle, entree.get("essai")),
            )
            if m
        ]
    else:
        fautes += _sans_lecteur_manque(cle, entree)
    return fautes


def fusionner(releve: dict, fragment: dict) -> dict:
    """Une table neuve : le relevé où chaque clé du fragment prend son entrée. Une clé lue garde
    le lecteur du relevé ; une clé sans lecteur n'a ni essai ni lecteur ; aucune entrée
    fusionnée ne garde de reste. Le relevé passé ne change pas."""
    neuf = dict(releve)
    for cle, entree in fragment.items():
        ancien = releve.get(cle) if isinstance(releve.get(cle), dict) else {}
        lue = entree.get("statut") == "lue"
        neuf[cle] = {
            "statut": entree.get("statut"),
            "essai": entree.get("essai") if lue else None,
            "lecteur": ancien.get("lecteur") if lue else None,
            "raison": None if lue else entree.get("raison"),
        }
    return neuf


def fautes_du_lot(fragment, lot: str, releve: dict | None = None) -> list[str]:
    """Le jugement d'un fragment de lot : ses clés sont celles de CLES_J5 du lot, chacune avec
    les seuls champs du fragment, et chaque entrée, fusionnée au relevé, passe les règles."""
    if lot not in LOTS:
        return [f"lot {lot!r} inconnu"]
    if not isinstance(fragment, dict):
        return ["le fragment : une table clé vers entrée"]
    attendues = {c for c in CLES_J5 if lot_de(c) == lot}
    fautes = [
        f"{c} : absente du fragment {lot}" for c in sorted(attendues - set(fragment))
    ]
    fautes += [f"{c} : hors du lot {lot}" for c in sorted(set(fragment) - attendues)]
    gardees = {}
    for cle in sorted(attendues & set(fragment)):
        entree = fragment[cle]
        if not isinstance(entree, dict):
            fautes.append(f"{cle} : entrée {entree!r}, une table attendue")
            continue
        fautes += [
            f"{cle} : champ {c!r} hors du fragment"
            for c in sorted(set(entree) - CHAMPS_DU_FRAGMENT)
        ]
        if entree.get("statut") == "lue" and entree.get("raison") is not None:
            fautes.append(f"{cle} : lue, et une raison")
        if entree.get("statut") == "sans_lecteur" and entree.get("essai") is not None:
            fautes.append(f"{cle} : sans lecteur, et un essai")
        gardees[cle] = entree
    fusion = fusionner(_releve() if releve is None else releve, gardees)
    for cle in sorted(gardees):
        fautes += fautes_de_l_entree(cle, fusion[cle])
    return fautes


def _lues(releve: dict) -> list[tuple[str, dict]]:
    return [
        (cle, entree)
        for cle, entree in sorted(releve.items())
        if isinstance(entree, dict) and entree.get("statut") == "lue"
    ]


def _fichiers_j5() -> list[Path]:
    return sorted((DEPOT / "tests").rglob(FICHIER_J5))


# ------------------------------------------------------------------ H3-10a, b (inchangés)


def test_h3_10_le_releve_couvre_chaque_cle_du_schema():
    releve = _releve()
    cles = set(cles_du_schema())
    assert sorted(set(releve) - cles) == [], "clés du relevé hors du schéma"
    assert sorted(cles - set(releve)) == [], "clés du schéma absentes du relevé"


def test_h3_10_chaque_entree_a_un_statut_connu():
    releve = _releve()
    fautes = [
        f"{cle} : statut {entree.get('statut') if isinstance(entree, dict) else entree!r}"
        for cle, entree in sorted(releve.items())
        if not isinstance(entree, dict) or entree.get("statut") not in STATUTS
    ]
    assert fautes == []


@pytest.mark.parametrize(
    ("cle", "attendu"),
    [("adverse.tours", True), ("crise.cle_inexistante_h3", False)],
)
def test_h3_10_la_regle_de_lecture_juge_juste(cle, attendu):
    """Le témoin de la règle : une clé que le module adverse lit, une clé que rien ne lit."""
    assert lue_par_un_litteral(cle) is attendu


# ------------------------------------------------------------------ H3-10d, amendé (R39, J5)


def test_h3_10d_chaque_cle_sans_lecteur_a_sa_raison():
    """H3-10d amendé : la raison, ni essai ni lecteur, et le lecteur dans la raison quand un
    littéral lit la clé ou qu'elle est de CLES_J5."""
    fautes = []
    for cle, entree in sorted(_releve().items()):
        if isinstance(entree, dict) and entree.get("statut") == "sans_lecteur":
            fautes += _sans_lecteur_manque(cle, entree)
    assert fautes == [], fautes


# ------------------------------------------------------------------ H3-10c, strict (R39, J5)


def test_h3_10c_aucune_entree_ne_porte_de_reste():
    """H3-10c strict : une entrée n'a que les champs de la table ; aucun `reste`."""
    fautes = [
        f"{cle} : champ {c!r} hors de la table"
        for cle, entree in sorted(_releve().items())
        if isinstance(entree, dict)
        for c in sorted(set(entree) - set(CHAMPS))
    ]
    assert fautes == [], f"{len(fautes)} écarts, dont : {fautes[:25]}"


def test_h3_10c_chaque_cle_lue_a_son_lecteur():
    """H3-10c : un littéral la lit, ou `lecteur` nomme une ligne du code (src, plugins ou
    profils) qui porte le dernier segment de la clé."""
    fautes = [
        m
        for cle, entree in _lues(_releve())
        if (m := _lecteur_manque(cle, entree.get("lecteur")))
    ]
    assert fautes == [], f"{len(fautes)} manques, dont : {fautes[:20]}"


def test_h3_10c_chaque_cle_lue_nomme_son_essai():
    """H3-10c strict : aucune clé lue ne porte `essai: null`."""
    fautes = [
        f"{cle} : lue sans essai"
        for cle, entree in _lues(_releve())
        if entree.get("essai") is None
    ]
    assert fautes == [], f"{len(fautes)} écarts, dont : {fautes[:25]}"


@pytest.mark.skip(reason="reads test files of the author's instance, not published")
def test_h3_10c_l_essai_de_chaque_cle_lue_est_celui_de_la_regle():
    """H3-10c strict : l'essai nommé est (c) pour une clé de CLES_J5, (a) ou (b) sinon."""
    fautes = [
        m
        for cle, entree in _lues(_releve())
        if entree.get("essai") is not None
        and (m := _essai_de_la_cle_manque(cle, entree.get("essai")))
    ]
    assert fautes == [], f"{len(fautes)} écarts, dont : {fautes[:25]}"


def test_h3_10c_les_essais_du_soldat_sans_deux_valeurs_sortent_du_code():
    """H3-10c amendé : dans le fichier d'essais du soldat de H3, seules restent les fonctions de
    test que la liste de l'auteur garde."""
    gardes = {
        e.split("::", 1)[1]
        for e in ESSAIS_DEUX_VALEURS.values()
        if e.startswith(FICHIER_DU_SOLDAT + "::")
    }
    fichier = DEPOT / FICHIER_DU_SOLDAT
    presents = (
        {f for f in _fonctions(fichier) if f.split("::")[-1].startswith("test")}
        if fichier.is_file()
        else set()
    )
    assert sorted(presents - gardes) == [], "essais du soldat à une seule valeur"
    assert sorted(gardes - presents) == [], "essais gardés par l'auteur, retirés"


@pytest.mark.skip(reason="reads test files of the author's instance, not published")
def test_h3_10c_la_liste_de_l_auteur_nomme_des_essais_qui_existent():
    """La liste fermée (b) : chaque clé est du schéma, chaque essai existe et son module nomme le
    dernier segment de la clé. Vert au 19/11 : un témoin de la liste, pas du relevé."""
    cles = set(cles_du_schema())
    fautes = [
        f"{cle} : hors du schéma" for cle in ESSAIS_DEUX_VALEURS if cle not in cles
    ]
    fautes += [
        m
        for cle, essai in ESSAIS_DEUX_VALEURS.items()
        if (m := _essai_manque(cle, essai))
    ]
    fautes += [f"{e} : essai de J1 absent de l'arbre" for e in sorted(ESSAIS_J1) if
               e.partition("::")[2] not in _fonctions(DEPOT / e.partition("::")[0])]  # fmt: skip
    assert fautes == [], fautes


@pytest.mark.skip(reason="reads a commit of the author's private history, not published")
def test_h3_10c_la_liste_j1_est_celle_du_commit_d55d3f4():
    """`ESSAIS_J1` égale les fonctions test_r39_* du commit d55d3f4, relues par git. Hors d'un
    dépôt git (l'export figé), sauté : la liste figée fait foi."""
    if not (DEPOT / ".git").exists():
        pytest.skip("hors d'un dépôt git : la liste figée fait foi")
    grep = subprocess.run(
        [
            "git",
            "-C",
            str(DEPOT),
            "grep",
            "-l",
            "def test_r39_",
            COMMIT_J1,
            "--",
            "tests",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if grep.returncode != 0:
        pytest.skip(f"git illisible ici : {grep.stderr.strip()[:200]}")
    trouves = set()
    for ligne in grep.stdout.split():
        chemin = ligne.split(":", 1)[1]
        source = subprocess.run(
            ["git", "-C", str(DEPOT), "show", f"{COMMIT_J1}:{chemin}"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for n in ast.parse(source).body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if n.name.startswith("test_r39_"):
                    trouves.add(f"{chemin}::{n.name}")
            elif isinstance(n, ast.ClassDef):
                trouves |= {
                    f"{chemin}::{n.name}::{f.name}"
                    for f in n.body
                    if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and f.name.startswith("test_r39_")
                }
    assert trouves == set(ESSAIS_J1)


# ------------------------------------------------------------------ R39, part de J5 : les lots


def test_r39_j5_les_lots_partagent_les_cles_sans_recouvrement():
    """Le témoin des lots : 178 clés du schéma, chaque section dans un seul lot, chaque section
    d'un lot avec au moins une clé, des dossiers disjoints qui existent, aucun dossier lancé en
    entier hors du bac hors `observateur`, des noms d'essai distincts. Vert au 19/11."""
    fautes = [f"{c} : hors du schéma" for c in sorted(CLES_J5 - set(cles_du_schema()))]
    fautes += [] if len(CLES_J5) == 178 else [f"{len(CLES_J5)} clés, 178 attendues"]
    fautes += [] if len(NOMS_J5) == len(CLES_J5) else ["deux clés, un même nom d'essai"]
    sections = [s for v in LOTS.values() for s in v["sections"]]
    dossiers = [d for v in LOTS.values() for d in v["dossiers"]]
    fautes += [
        f"section {s} dans deux lots"
        for s in sorted(set(sections))
        if sections.count(s) > 1
    ]
    fautes += [
        f"dossier {d} dans deux lots"
        for d in sorted(set(dossiers))
        if dossiers.count(d) > 1
    ]
    fautes += [
        f"{c} : section hors des lots" for c in sorted(CLES_J5) if lot_de(c) is None
    ]
    avec_cle = {c.partition(".")[0] for c in CLES_J5}
    fautes += [
        f"section {s} sans clé de CLES_J5" for s in sorted(set(sections) - avec_cle)
    ]
    fautes += [
        f"tests/{d} absent"
        for d in sorted(set(dossiers))
        if not (DEPOT / "tests" / d).is_dir()
    ]
    fautes += [f"tests/{d} : lancé hors du bac" for d in sorted(set(dossiers) & (DOSSIERS_HORS_DU_BAC - DOSSIERS_HORS_DU_BAC_ADMIS))]  # fmt: skip
    assert fautes == [], fautes


def test_r39_j5_un_fichier_j5_ne_porte_que_les_essais_de_son_lot():
    """Un fichier `test_r39_j5.py` vit dans un dossier d'un lot, et ses fonctions de test sont
    les essais (c) des clés de ce lot, de premier rang, aucune dans une classe."""
    dossier_du_lot = {d: lot for lot, v in LOTS.items() for d in v["dossiers"]}
    fautes = []
    for fichier in _fichiers_j5():
        rel = fichier.relative_to(DEPOT).as_posix()
        lot = dossier_du_lot.get(fichier.parent.relative_to(DEPOT / "tests").as_posix())
        if lot is None:
            fautes.append(f"{rel} : dossier d'aucun lot")
            continue
        for n in ast.parse(fichier.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.ClassDef):
                fautes.append(f"{rel}::{n.name} : une classe ; des fonctions attendues")
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                n.name.startswith("test")
            ):
                cle = NOMS_J5.get(n.name)
                if cle is None or lot_de(cle) != lot:
                    fautes.append(
                        f"{rel}::{n.name} : pas l'essai d'une clé du lot {lot}"
                    )
    assert fautes == [], fautes


def test_r39_j5_chaque_essai_j5_est_nomme_par_le_releve():
    """Chaque fonction de test d'un fichier J5 est l'essai que le relevé nomme pour sa clé."""
    releve = _releve()
    fautes = []
    for fichier in _fichiers_j5():
        rel = fichier.relative_to(DEPOT).as_posix()
        for nom in sorted(_fonctions(fichier)):
            if not nom.split("::")[-1].startswith("test"):
                continue
            entree = releve.get(NOMS_J5.get(nom, ""))
            if not isinstance(entree, dict) or entree.get("essai") != f"{rel}::{nom}":
                fautes.append(f"{rel}::{nom} : le relevé ne le nomme pas")
    assert fautes == [], fautes

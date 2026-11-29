# La boîte à outils

Chaque outil a son étape, son seuil d'obligation et son lieu de détail (section de l'architecture). Le seuil est un réglage : `patron.outils_obligatoires_des` dans empire.yaml. Les seuils ci-dessous sont les valeurs par défaut.

Un seuil se lit contre le contexte de la sortie : `niveau`, `palier`, `regimes`, `declencheurs`, `mode_crise`, `intensite_controle`. Les seuils `au_besoin`, `par_domaine` et `operation_si_tranche` demandent un jugement : aucun script ne les exige.

| Outil | Nom | Étapes | Obligatoire dès | Où |
| --- | --- | --- | --- | --- |
| `classement` | La procédure de classement en huit questions | 1 | eclair | III |
| `cynefin` | Cynefin : le terrain choisit le moteur | 1 | eclair | III |
| `paliers_decision` | Les paliers D0 à D3 : enjeu et réversibilité | 1 | toute_decision | VII |
| `regle_descente` | La règle de descente : la version réversible d'abord | 1, 6 | toute_decision | VII |
| `interrogatoire` | L'interrogatoire : la frontière de questions, chacune avec sa recommandation | 2 | quete | V |
| `backbrief` | Le rétro-briefing : la mission redite | 2 | quete | V |
| `intention` | L'intention en trois lignes : but, état final, ce qu'on ne fait pas | 2 | quete | XVIII |
| `objectifs_cinq_passes` | Les objectifs en cinq passes | 2 | D1 | VII |
| `heilmeier` | Les huit questions de Heilmeier | 2 | recherche | VI |
| `rendez_vous_c0` | Le rendez-vous C0 | 2 | long_cours | XVIII |
| `etat_ressources` | L'état des ressources | 3 | quete | III |
| `prise_de_poste` | La prise de poste : lire avant d'agir | 3, 9 | toute_reprise | XVII |
| `wayfinder` | Wayfinder et son harnais : carte du brouillard, états de fermeture, controle-carte | 4 | operation | IV |
| `facettes` | Les facettes imposées : les cinq facteurs et la liste de la fiche d'arme | 4 | operation | IV |
| `inconnu_inconnu` | La chasse à l'inconnu inconnu : quelles questions manquent ? | 4 | operation | IV |
| `vue_de_dehors` | La vue de dehors : taux de base, cas comparables | 4, 6 | D1 | VII |
| `valeur_information` | La valeur de l'information : une réponse pourrait-elle changer le choix ? | 5 | eclair | VII |
| `registre_manques` | Le registre des manques : un sort par manque | 5 | quete | III |
| `couverture` | Le protocole de couverture, jusqu'à saturation | 6 | D1 | VII |
| `ideal_d_abord` | L'idéal d'abord | 6 | D2 | VII |
| `archetypes` | Les archétypes d'options : statu quo, attendre, essai, A et B, se couvrir, abandonner, déléguer, l'inverse | 6 | D1 | VII |
| `table_consequences` | La table des conséquences, échelles fixées avant de noter | 6 | D1 | VII |
| `echanges_equivalents` | Les échanges équivalents | 6 | D2 | VII |
| `test_ruine` | Le test de ruine : le pire cas | 6 | toujours | VII |
| `scenarios_moindre_regret` | Les scénarios et le moindre regret, sans probabilités crédibles | 6 | D2 | VII |
| `premortem` | Le pré-mortem | 6 | operation ou D2 | V ; VII |
| `dissidence` | Le mémoire de dissidence, d'une autre famille de modèles | 6 | D2 | VII |
| `audit_douze_biais` | L'audit des douze biais | 6 | D2 | VII |
| `fiche_decision` | La fiche de décision, écrite avant le résultat | 6 | D1 | VII |
| `regle_100` | La règle des 100 % | 7 | operation | III ; IV |
| `contrats_interface` | Les contrats d'interface | 7 | operation | II |
| `registre_risques` | Le registre des risques et les « si… alors… » | 7 | operation | V ; VII |
| `registre_recette` | Le registre de recette : chaque exigence part « en échec » | 7, 11 | long_cours ou operation | XVIII |
| `go_no_go` | La liste de lancement et la répétition à blanc | 8 | operation | V |
| `tests_avant` | Les tests écrits avant, vus échouer | 8, 9 | quete | V |
| `gel_critere` | Le gel du critère et la réponse « impossible, voici pourquoi » | 8, 9 | operation | XVII |
| `classes_action` | Les classes d'action : lire, réversible, irréversible, externe | 8 | operation | XVII |
| `carnet_de_marche` | Le carnet de marche | 9 | au_dela_eclair | XVII |
| `diagnostic_ecriture` | Le diagnostic à chaque écriture | 9 | par_domaine | XVII |
| `ecriture_ancree` | L'écriture ancrée : toute modification cite sa version | 9 | livrables_versionnes | XVII |
| `enlisement_budgets_releve` | Le détecteur d'enlisement, les budgets, la relève | 9 | operation | XVII |
| `socle_vert` | Le socle vert, revérifié à chaque jalon et avant toute clôture | 9 | operation | XVIII |
| `assemblage` | La carte d'assemblage | 9 | operation | II |
| `registre_dette` | Le registre de dette | 9 | long_cours | XVIII |
| `intensites_zone_dangereuse` | Les intensités 0 à 3 et la zone dangereuse | 10 | eclair | XIII |
| `couches_epreuve` | Les cinq couches d'épreuve | 10 | selon_intensite | XIII |
| `grille_constats` | La grille de constats | 10 | toute_revue | XVII |
| `contre_expertise` | La contre-expertise par une instance neuve | 10 | au_besoin | XIII |
| `revue_intention_froid` | La revue d'intention à froid | 10 | chaque_jalon | XVIII |
| `script_recette_c4` | Le script de recette guidé, C4 | 11 | long_cours | XVIII |
| `debrief` | Le débrief en quatre questions | 12 | quete | V |
| `revue_decision` | La revue de décision : processus et résultat séparés | 12 | D1 | VII |
| `regle_marechale` | La règle de la Maréchale | 12 | toujours | IX |
| `post_mortem` | Le post-mortem sans blâme et la fiche de problème | continu | declencheur | XVI |
| `banc` | Le banc d'épreuves et le banc d'essai du harnais | continu | tout_changement_doctrine | XIII ; XVII |
| `modes_crise` | Les modes 0 à 4 ; déclarer tôt | 1 | tout_incident | VIII |
| `documents_crise` | La main courante, le tableau de situation, le journal des décisions, le suivi des actions | 9 | mode_2 | VIII |
| `cycle_huit_temps` | Le cycle de période en huit temps | 9 | mode_3 | VIII |
| `cellule_reflexion` | La cellule de réflexion et ses quatre questions | 6 | mode_3 | VIII |
| `dix_secondes` | Dix secondes pour dix minutes ; les gestes protégeants réversibles | 9 | tout_incident | VIII |
| `liste_urgence` | La liste d'urgence préparée à froid | 8 | par_panne_connue | VIII |
| `retex_exercice` | Le retour d'expérience sous 72 heures et 30 jours ; l'exercice trimestriel | 12 | toute_crise | VIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | 6, 7, 8, 9, 10 | variante_recherche | VI |
| `distance_temoins` | La distance, les témoins, la défocalisation, le tri des émotions | 4, 6 | decision_personnelle | VII |
| `chaleur_sure` | La règle de chaleur et le test SURE | 1, 6 | decision_personnelle | VII |
| `revues_personnelles` | Les revues à deux semaines, deux mois et six mois | 12 | decision_personnelle | VII |
| `anti_complaisance` | Les règles anti-complaisance pour une IA conseillère | continu | toujours | VII |

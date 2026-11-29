# Configuration reference

Every key of `empire.yaml`, generated from the JSON schema that ships with the harness. Each row is one leaf of the schema: a key with no nested keys of its own. Nested keys are written as a dotted path, so `patron.etapes` is the `etapes` key under `patron`.

The columns give the key, its type (a `$ref` shows the name of the definition it points to), its default when the schema has one, its bounds (allowed values, minimum, maximum, minimum item count, or a pattern), and what the key means.

Settings are merged in this order: the base, then the defaults shipped by each module, then your file, which wins. Three rules apply when loading:

1. A module defaults file sets only its own root key.
2. Every key must be in the schema: an unknown key is refused, with its path, value and origin.
3. When no file exists at the default locations, the defaults are returned. A file named explicitly that does not exist is an error.

Run `empire config verifier empire.yaml` to check a file. It returns `0` when the file is valid.

| Key | Type | Default | Bounds | Description |
| --- | --- | --- | --- | --- |
| `monarque` | `string` | |  | The name of the instance's principal, the person the Empire serves. |
| `principal.nom` | `string`, `null` | `null` | | The name of the person the Empire serves, rendered in place of `{{nom}}`. When null, any text that uses `{{nom}}` is refused. |
| `principal.titre` | `string`, `null` | `null` | | The title by which the generals address the principal, rendered in place of `{{appel}}` when the general's own form of address is null. When null, a `{{appel}}` with no general-level value is refused. |
| `langue.defaut` | `string` | | `"fr"`, `"en"` | The default language of the instance. |
| `langue.essai.cas` | `integer` | | `1` | The number of cases in a language trial. |
| `langue.essai.gain_min_cas` | `integer`, `null` | | `1` | The minimum gain in cases that a language trial must show, or null for no minimum. |
| `profils.orchestrateur` | `nom_hermes` | |  | The orchestrator profile. Playbook instantiation creates its cards under this profile, and the pattern names it as guardian. |
| `profils.controleur` | `nom_hermes` | |  | The profile of the Controller, which receives the reviews. |
| `profils.suffixe_essai` | `string` | | `^[_-][a-z0-9_-]{1,30}$` | The suffix of a trial profile: the guard recognises a trial profile by this suffix, and the handover names its clone with it. It starts with a hyphen or an underscore, followed by the characters allowed in a profile name. |
| `profils.controleur_skills` | `array` | |  | The verification skills of each weapon and the grid of each general. |
| `generaux` | `object` | |  | Settings specific to one general, keyed by the name of its profile. |
| `chemins.empire` | `string` | |  | The Empire folder of the vault: a separate git repository, synchronised without its git directory. |
| `chemins.personnel` | `string` | |  | The personal registry, kept outside every synchronised folder and outside git. |
| `chemins.banc_cache` | `string` | |  | The hidden part of the test bench, kept outside every synchronised folder and outside git. |
| `chemins.flux` | `string`, `null` | |  | The flux folder, with one dated JSONL file per day. When null, the default is a `Flux` folder inside the Empire folder. |
| `chemins.hermes` | `string` | |  | The root of the Hermes installation, read-only for every module. |
| `chemins.services_demarrage` | `array` | |  | The folders of the macOS launchd services: the guard refuses any write there, and the scheduler inventories their plists. |
| `boards.production` | `array` | |  | The production boards: the guard refuses any card there that goes to a trial or parked profile, and playbook instantiation requires the production flag there. |
| `boards.campagne` | `string`, `null` | | `^[a-z0-9][a-z0-9_-]{0,63}$` | The board of the current campaign, used for the cards it creates. It must be a valid Hermes board name. When null, no campaign is running. |
| `commandes.hermes` | `array` | | `1` | The Hermes command: the program (a name on the path or a full path) followed by its first arguments, at least one item. The guard runs it after an accepted verdict, and so do the handover and the playbooks. |
| `bases.attente_verrou_ms` | `integer` | | `0` | The longest wait on a locked database, in milliseconds. It applies to the task event reader, the session ends of the flux, the gates, the observer, and the irreversible-action hook that sits on the path of every tool. |
| `bases.copie.plafond_octets` | `integer` | `67108864` | `0` | The largest size, in bytes, of a byte-for-byte copy of a database (including its write-ahead log and journal). |
| `bases.copie.clonage` | `boolean` | `true` | | Whether to try a filesystem clone before falling back to a plain copy. |
| `secrets.motifs` | `array` | |  | The patterns refused in any value of the flux, so that no secret passes, and masked everywhere by the scheduler. |
| `patron.etapes` | `integer` | | `1` | The number of steps in the pattern, checked against the pattern contracts file. |
| `patron.mouvements` | `integer` | | `1` | The number of movements that group the steps. |
| `patron.activites_continues` | `integer` | | `0` | The number of continuous activities, which sit outside the steps. |
| `patron.portes` | `array` | |  | The gates of the pattern, from the first to the last. |
| `patron.barreau_minimal` | `string` | | `"consigne"`, `"juge"`, `"crochet"`, `"second_avis"`, `"monarque"` | The minimal rung that can hold a gate from the second gate onward, from weakest to strongest: instruction, judge, hook, second opinion, principal. |
| `patron.gardiens.P0` | `array` | |  | Who closes the first gate. |
| `patron.gardiens.P1` | `array` | |  | Who closes the second gate. |
| `patron.gardiens.P2` | `array` | |  | Who closes the third gate. |
| `patron.gardiens.P3` | `array` | |  | Who closes the fourth gate. |
| `patron.gardiens.P4` | `array` | |  | Who closes the fifth gate. |
| `patron.gardiens.P5` | `array` | |  | Who closes the sixth gate. |
| `patron.gardiens.P6` | `array` | |  | Who closes the seventh gate. |
| `patron.gardiens.P7` | `array` | |  | Who closes the eighth gate. |
| `patron.gardiens.P8` | `array` | |  | Who closes the ninth gate. |
| `patron.gardiens.P9` | `array` | |  | Who closes the tenth gate. |
| `patron.p4_tours_max` | `integer` | | `1` | The number of plan reviews at the fourth gate before the matter is escalated. |
| `patron.boucle_max_tours` | `integer` | | `1` | The number of rounds of a feedback loop before the matter goes back up to the orchestrator. |
| `patron.niveaux.eclair` | `niveau_patron` | |  | What the lightest level plays. |
| `patron.niveaux.quete` | `niveau_patron` | |  | What the second level plays. |
| `patron.niveaux.operation` | `niveau_patron` | |  | What the third level plays. |
| `patron.niveaux.campagne` | `niveau_patron` | |  | What the heaviest level plays. |
| `patron.outils_obligatoires_des.classement` | `seuil_outil` | |  | The threshold from which the tool `classement` is mandatory. |
| `patron.outils_obligatoires_des.cynefin` | `seuil_outil` | |  | The threshold from which the tool `cynefin` is mandatory. |
| `patron.outils_obligatoires_des.paliers_decision` | `seuil_outil` | |  | The threshold from which the tool `paliers_decision` is mandatory. |
| `patron.outils_obligatoires_des.regle_descente` | `seuil_outil` | |  | The threshold from which the tool `regle_descente` is mandatory. |
| `patron.outils_obligatoires_des.interrogatoire` | `seuil_outil` | |  | The threshold from which the tool `interrogatoire` is mandatory. |
| `patron.outils_obligatoires_des.backbrief` | `seuil_outil` | |  | The threshold from which the tool `backbrief` is mandatory. |
| `patron.outils_obligatoires_des.intention` | `seuil_outil` | |  | The threshold from which the tool `intention` is mandatory. |
| `patron.outils_obligatoires_des.objectifs_cinq_passes` | `seuil_outil` | |  | The threshold from which the tool `objectifs_cinq_passes` is mandatory. |
| `patron.outils_obligatoires_des.heilmeier` | `seuil_outil` | |  | The threshold from which the tool `heilmeier` is mandatory. |
| `patron.outils_obligatoires_des.rendez_vous_c0` | `seuil_outil` | |  | The threshold from which the tool `rendez_vous_c0` is mandatory. |
| `patron.outils_obligatoires_des.etat_ressources` | `seuil_outil` | |  | The threshold from which the tool `etat_ressources` is mandatory. |
| `patron.outils_obligatoires_des.prise_de_poste` | `seuil_outil` | |  | The threshold from which the tool `prise_de_poste` is mandatory. |
| `patron.outils_obligatoires_des.wayfinder` | `seuil_outil` | |  | The threshold from which the tool `wayfinder` is mandatory. |
| `patron.outils_obligatoires_des.facettes` | `seuil_outil` | |  | The threshold from which the tool `facettes` is mandatory. |
| `patron.outils_obligatoires_des.inconnu_inconnu` | `seuil_outil` | |  | The threshold from which the tool `inconnu_inconnu` is mandatory. |
| `patron.outils_obligatoires_des.vue_de_dehors` | `seuil_outil` | |  | The threshold from which the tool `vue_de_dehors` is mandatory. |
| `patron.outils_obligatoires_des.valeur_information` | `seuil_outil` | |  | The threshold from which the tool `valeur_information` is mandatory. |
| `patron.outils_obligatoires_des.registre_manques` | `seuil_outil` | |  | The threshold from which the tool `registre_manques` is mandatory. |
| `patron.outils_obligatoires_des.couverture` | `seuil_outil` | |  | The threshold from which the tool `couverture` is mandatory. |
| `patron.outils_obligatoires_des.ideal_d_abord` | `seuil_outil` | |  | The threshold from which the tool `ideal_d_abord` is mandatory. |
| `patron.outils_obligatoires_des.archetypes` | `seuil_outil` | |  | The threshold from which the tool `archetypes` is mandatory. |
| `patron.outils_obligatoires_des.table_consequences` | `seuil_outil` | |  | The threshold from which the tool `table_consequences` is mandatory. |
| `patron.outils_obligatoires_des.echanges_equivalents` | `seuil_outil` | |  | The threshold from which the tool `echanges_equivalents` is mandatory. |
| `patron.outils_obligatoires_des.test_ruine` | `seuil_outil` | |  | The threshold from which the tool `test_ruine` is mandatory. |
| `patron.outils_obligatoires_des.scenarios_moindre_regret` | `seuil_outil` | |  | The threshold from which the tool `scenarios_moindre_regret` is mandatory. |
| `patron.outils_obligatoires_des.premortem` | `seuil_outil` | |  | The threshold from which the tool `premortem` is mandatory. |
| `patron.outils_obligatoires_des.dissidence` | `seuil_outil` | |  | The threshold from which the tool `dissidence` is mandatory. |
| `patron.outils_obligatoires_des.audit_douze_biais` | `seuil_outil` | |  | The threshold from which the tool `audit_douze_biais` is mandatory. |
| `patron.outils_obligatoires_des.fiche_decision` | `seuil_outil` | |  | The threshold from which the tool `fiche_decision` is mandatory. |
| `patron.outils_obligatoires_des.regle_100` | `seuil_outil` | |  | The threshold from which the tool `regle_100` is mandatory. |
| `patron.outils_obligatoires_des.contrats_interface` | `seuil_outil` | |  | The threshold from which the tool `contrats_interface` is mandatory. |
| `patron.outils_obligatoires_des.registre_risques` | `seuil_outil` | |  | The threshold from which the tool `registre_risques` is mandatory. |
| `patron.outils_obligatoires_des.registre_recette` | `seuil_outil` | |  | The threshold from which the tool `registre_recette` is mandatory. |
| `patron.outils_obligatoires_des.go_no_go` | `seuil_outil` | |  | The threshold from which the tool `go_no_go` is mandatory. |
| `patron.outils_obligatoires_des.tests_avant` | `seuil_outil` | |  | The threshold from which the tool `tests_avant` is mandatory. |
| `patron.outils_obligatoires_des.gel_critere` | `seuil_outil` | |  | The threshold from which the tool `gel_critere` is mandatory. |
| `patron.outils_obligatoires_des.classes_action` | `seuil_outil` | |  | The threshold from which the tool `classes_action` is mandatory. |
| `patron.outils_obligatoires_des.carnet_de_marche` | `seuil_outil` | |  | The threshold from which the tool `carnet_de_marche` is mandatory. |
| `patron.outils_obligatoires_des.diagnostic_ecriture` | `seuil_outil` | |  | The threshold from which the tool `diagnostic_ecriture` is mandatory. |
| `patron.outils_obligatoires_des.ecriture_ancree` | `seuil_outil` | |  | The threshold from which the tool `ecriture_ancree` is mandatory. |
| `patron.outils_obligatoires_des.enlisement_budgets_releve` | `seuil_outil` | |  | The threshold from which the tool `enlisement_budgets_releve` is mandatory. |
| `patron.outils_obligatoires_des.socle_vert` | `seuil_outil` | `"operation"` | | The threshold from which the tool `socle_vert` is mandatory. |
| `patron.outils_obligatoires_des.assemblage` | `seuil_outil` | |  | The threshold from which the tool `assemblage` is mandatory. |
| `patron.outils_obligatoires_des.registre_dette` | `seuil_outil` | |  | The threshold from which the tool `registre_dette` is mandatory. |
| `patron.outils_obligatoires_des.intensites_zone_dangereuse` | `seuil_outil` | |  | The threshold from which the tool `intensites_zone_dangereuse` is mandatory. |
| `patron.outils_obligatoires_des.couches_epreuve` | `seuil_outil` | |  | The threshold from which the tool `couches_epreuve` is mandatory. |
| `patron.outils_obligatoires_des.grille_constats` | `seuil_outil` | |  | The threshold from which the tool `grille_constats` is mandatory. |
| `patron.outils_obligatoires_des.contre_expertise` | `seuil_outil` | |  | The threshold from which the tool `contre_expertise` is mandatory. |
| `patron.outils_obligatoires_des.revue_intention_froid` | `seuil_outil` | |  | The threshold from which the tool `revue_intention_froid` is mandatory. |
| `patron.outils_obligatoires_des.script_recette_c4` | `seuil_outil` | |  | The threshold from which the tool `script_recette_c4` is mandatory. |
| `patron.outils_obligatoires_des.debrief` | `seuil_outil` | |  | The threshold from which the tool `debrief` is mandatory. |
| `patron.outils_obligatoires_des.revue_decision` | `seuil_outil` | |  | The threshold from which the tool `revue_decision` is mandatory. |
| `patron.outils_obligatoires_des.regle_marechale` | `seuil_outil` | |  | The threshold from which the tool `regle_marechale` is mandatory. |
| `patron.outils_obligatoires_des.post_mortem` | `seuil_outil` | |  | The threshold from which the tool `post_mortem` is mandatory. |
| `patron.outils_obligatoires_des.banc` | `seuil_outil` | |  | The threshold from which the tool `banc` is mandatory. |
| `patron.outils_obligatoires_des.modes_crise` | `seuil_outil` | |  | The threshold from which the tool `modes_crise` is mandatory. |
| `patron.outils_obligatoires_des.documents_crise` | `seuil_outil` | |  | The threshold from which the tool `documents_crise` is mandatory. |
| `patron.outils_obligatoires_des.cycle_huit_temps` | `seuil_outil` | |  | The threshold from which the tool `cycle_huit_temps` is mandatory. |
| `patron.outils_obligatoires_des.cellule_reflexion` | `seuil_outil` | |  | The threshold from which the tool `cellule_reflexion` is mandatory. |
| `patron.outils_obligatoires_des.dix_secondes` | `seuil_outil` | |  | The threshold from which the tool `dix_secondes` is mandatory. |
| `patron.outils_obligatoires_des.liste_urgence` | `seuil_outil` | |  | The threshold from which the tool `liste_urgence` is mandatory. |
| `patron.outils_obligatoires_des.retex_exercice` | `seuil_outil` | |  | The threshold from which the tool `retex_exercice` is mandatory. |
| `patron.outils_obligatoires_des.boucle_decouverte` | `seuil_outil` | |  | The threshold from which the tool `boucle_decouverte` is mandatory. |
| `patron.outils_obligatoires_des.distance_temoins` | `seuil_outil` | |  | The threshold from which the tool `distance_temoins` is mandatory. |
| `patron.outils_obligatoires_des.chaleur_sure` | `seuil_outil` | |  | The threshold from which the tool `chaleur_sure` is mandatory. |
| `patron.outils_obligatoires_des.revues_personnelles` | `seuil_outil` | |  | The threshold from which the tool `revues_personnelles` is mandatory. |
| `patron.outils_obligatoires_des.anti_complaisance` | `seuil_outil` | |  | The threshold from which the tool `anti_complaisance` is mandatory. |
| `patron.premortem_soldats` | `integer` | | `1` | The number of soldiers in the premortem, who answer without seeing each other. |
| `patron.controle_carte_portes` | `array` | |  | The gates where the card control must pass. |
| `patron.fin.etapes` | `array` | `[9, 12]` | | The steps of the pattern whose output carries the handover. |
| `patron.fin.niveaux` | `array` | `["quete", "operation", "campagne"]` | | The levels that require the handover and the estimate. The lightest level closes in one go. |
| `patron.questions_manquantes_portes` | `array` | `["P2"]` | | The gates whose level requirement also demands the missing questions, asked by the Controller. |
| `patron.matrice_portes` | `array` | `["P4"]` | | The gates where the step check demands the decision matrix of step 7, when the level requires the gate. |
| `patron.classement.questions` | `integer` | | `1` | The number of questions in the classification. |
| `patron.classement.terrains` | `array` | |  | The terrains of the classification. |
| `patron.classement.seuil_confiance` | `number`, `null` | | `0`, `1` | The confidence threshold, from 0 to 1. Below it, a named decider is required. When null, the orchestrator always decides and a decider is always required. |
| `patron.exploration.facettes` | `array` | |  | The facets explored, in addition to the list on the weapon sheet. |
| `patron.exploration.passes_steriles_arret` | `integer` | | `1` | The number of sterile passes before exploration stops. |
| `patron.exploration.etats_fermeture` | `array` | |  | The states that close a question on the fog map. |
| `patron.bloc_intention_lignes` | `integer` | | `1` | The number of lines in the intention block: goal, end state, and what is not done. |
| `patron.debrief_questions` | `integer` | | `1` | The number of questions in the debrief. |
| `patron.routine_revalidation` | `string` | | `"mensuelle"`, `"trimestrielle"`, `"semestrielle"`, `"annuelle"` | How often steps 2 to 7 of a routine are replayed. |
| `patron.mentions_interdites` | `array` | |  | The mentions that make a step output be refused. A search stays blocking. |
| `patron.sortie_lignes_max` | `integer` | | `2` | The most lines an agent may output before a pointer to the journal takes over. At least 2. |
| `patron.journal` | `chemin` | |  | The journal that records the detail of each check, as JSONL. |
| `controle.intensite_defaut` | `object` | |  | The default check intensity for each kind of work. |
| `controle.criteres_intensite` | `array` | |  | The criteria that choose an intensity. |
| `controle.zone_dangereuse` | `ratio` | |  | The share of the work that counts as the danger zone. |
| `controle.echantillon` | `integer`, `null` | | `1` | The size of the sample drawn for a check, or null to check everything. |
| `controle.routine.creation` | `intensite` | |  | The check intensity applied when a routine is created. |
| `controle.routine.passage` | `intensite` | |  | The check intensity applied when a routine runs. |
| `controle.passage.vers_renforce.refus` | `integer` | | `1` | The number of refusals that moves a check to the reinforced intensity. |
| `controle.passage.vers_renforce.sur` | `integer` | | `1` | The window, in checks, over which those refusals are counted. |
| `controle.passage.vers_normal.acceptations` | `integer` | | `1` | The number of consecutive acceptances that moves a check back to the normal intensity. |
| `controle.passage.vers_reduit.acceptations` | `integer` | | `1` | The number of consecutive acceptances that moves a check to the reduced intensity. |
| `controle.passage.reduit_vers_normal.refus` | `integer` | | `1` | The number of refusals that moves a reduced check back to the normal intensity. |
| `controle.passage.arret.refus_en_renforce` | `integer` | | `1` | The number of refusals under reinforced intensity after which the work stops. |
| `controle.intensite_initiale_general` | `string` | | `"reduit"`, `"normal"`, `"renforce"` | The starting check intensity for a new general. |
| `controle.intensite_max_bot_non_releve` | `intensite` | |  | The highest check intensity for an agent that has not yet been handed over. |
| `controle.couches_actives` | `array` | |  | The check layers that are switched on. |
| `controle.adverse.relecteurs_min` | `integer` | | `1` | The minimum number of adversarial reviewers. |
| `controle.adverse.autres_familles` | `boolean` | |  | Whether the adversarial reviewers must come from other model families. |
| `controle.selection_aveugle` | `array` | |  | The blind selection rules applied when picking what to check. |
| `controle.observation.apres_releve.duree` | `duree` | |  | How long a probation lasts after a handover. |
| `controle.observation.apres_releve.intensite` | `string` | | `"reduit"`, `"normal"`, `"renforce"` | The check intensity applied during that probation. |
| `controle.observation.apres_derniere_releve.duree` | `duree` | |  | How long a probation lasts after the last handover. |
| `controle.observation.apres_derniere_releve.cran_intensite` | `integer` | | `0`, `3` | The number of notches by which the intensity is raised after the last handover. |
| `controle.audit.commandes_test` | `array` | `["\\bpytest\\b", "\\bpython3? -m (pytest\|unittest)\\b", "\\b(npm\|pnpm\|yarn) (run )?test\\b", "\\bcargo test\\b", "\\bgo test\\b", "\\bmake (test\|check)\\b"]` | | The regular expressions that recognise a test command. |
| `controle.audit.outils_lecture` | `object` | `{"read_file": "path"}` | | The reading tools and the name of the path argument each one takes. |
| `controle.audit.severite` | `string` | `"P1"` | `"P0"`, `"P1"`, `"P2"`, `"P3"` | The severity given to a gap between the report and the traces. |
| `revue.relecteurs_code.nombre` | `integer` | | `1` | The number of reviewers of a piece of code. |
| `revue.relecteurs_code.axes` | `integer` | | `1` | The number of review axes. |
| `revue.relecteurs_code.fusion` | `boolean` | |  | Whether the findings of the reviewers are merged into a single one. |
| `revue.relecteurs_livrables_clients.nombre` | `integer` | | `1` | The number of reviewers of a client deliverable. |
| `revue.relecteurs_livrables_clients.roles` | `array` | |  | The role of each reviewer. |
| `revue.relecteurs_livrables_clients.fait_par_humain` | `boolean` | |  | Whether a human performs this review. |
| `revue.statuts` | `array` | |  | The statuses of a Controller verdict, read by the verdict resolver. |
| `revue.severites` | `array` | |  | The severities of a Controller finding, read by the verdict resolver. |
| `revue.verdict_global` | `boolean` | |  | Whether a verdict without a status is refused, as read by the verdict resolver. |
| `decision.paliers` | `array` | |  | The rungs of the decision scale. |
| `decision.grille.faible.peu_couteuse` | `palier` | |  | The rung for a weak case when the action is cheap. |
| `decision.grille.faible.couteuse` | `palier` | |  | The rung for a weak case when the action is costly. |
| `decision.grille.faible.sans_retour` | `palier` | |  | The rung for a weak case when the action cannot be undone. |
| `decision.grille.moyen.peu_couteuse` | `palier` | |  | The rung for a medium case when the action is cheap. |
| `decision.grille.moyen.couteuse` | `palier` | |  | The rung for a medium case when the action is costly. |
| `decision.grille.moyen.sans_retour` | `palier` | |  | The rung for a medium case when the action cannot be undone. |
| `decision.grille.fort.peu_couteuse` | `palier` | |  | The rung for a strong case when the action is cheap. |
| `decision.grille.fort.couteuse` | `palier` | |  | The rung for a strong case when the action is costly. |
| `decision.grille.fort.sans_retour` | `palier` | |  | The rung for a strong case when the action cannot be undone. |
| `decision.temps.D0.max` | `duree_ou_null` | |  | The longest time allowed for the first decision class, or null for no limit. |
| `decision.temps.D0.ordre` | `string` | |  | The order in which the first decision class is handled. |
| `decision.temps.D0.par_etapes` | `boolean` | |  | Whether the first decision class is handled step by step. |
| `decision.temps.D1.max` | `duree_ou_null` | |  | The longest time allowed for the second decision class, or null for no limit. |
| `decision.temps.D1.ordre` | `string` | |  | The order in which the second decision class is handled. |
| `decision.temps.D1.par_etapes` | `boolean` | |  | Whether the second decision class is handled step by step. |
| `decision.temps.D2.max` | `duree_ou_null` | |  | The longest time allowed for the third decision class, or null for no limit. |
| `decision.temps.D2.ordre` | `string` | |  | The order in which the third decision class is handled. |
| `decision.temps.D2.par_etapes` | `boolean` | |  | Whether the third decision class is handled step by step. |
| `decision.temps.D3.max` | `duree_ou_null` | |  | The longest time allowed for the fourth decision class, or null for no limit. |
| `decision.temps.D3.ordre` | `string` | |  | The order in which the fourth decision class is handled. |
| `decision.temps.D3.par_etapes` | `boolean` | |  | Whether the fourth decision class is handled step by step. |
| `decision.options_min.D1.options` | `integer`, `null` | | `1` | The minimum number of options for the second decision class, or null for no minimum. |
| `decision.options_min.D1.statu_quo` | `boolean` | |  | Whether the second decision class must include the do-nothing option. |
| `decision.options_min.D1.generateurs` | `integer`, `null` | | `1` | The minimum number of option generators for the second decision class, or null for no minimum. |
| `decision.options_min.D1.generateurs_decorreles` | `boolean` | |  | Whether those generators must be decorrelated. |
| `decision.options_min.D1.stimuli` | `array` | |  | The stimuli offered to the option generators. |
| `decision.options_min.D2.options` | `integer`, `null` | | `1` | The minimum number of options for the third decision class, or null for no minimum. |
| `decision.options_min.D2.statu_quo` | `boolean` | |  | Whether the third decision class must include the do-nothing option. |
| `decision.options_min.D2.generateurs` | `integer`, `null` | | `1` | The minimum number of option generators for the third decision class, or null for no minimum. |
| `decision.options_min.D2.generateurs_decorreles` | `boolean` | |  | Whether those generators must be decorrelated. |
| `decision.options_min.D2.stimuli` | `array` | |  | The stimuli offered to the option generators. |
| `decision.options_min.D3.options` | `integer`, `null` | | `1` | The minimum number of options for the fourth decision class, or null for no minimum. |
| `decision.options_min.D3.statu_quo` | `boolean` | |  | Whether the fourth decision class must include the do-nothing option. |
| `decision.options_min.D3.generateurs` | `integer`, `null` | | `1` | The minimum number of option generators for the fourth decision class, or null for no minimum. |
| `decision.options_min.D3.generateurs_decorreles` | `boolean` | |  | Whether those generators must be decorrelated. |
| `decision.options_min.D3.stimuli` | `array` | |  | The stimuli offered to the option generators. |
| `decision.archetypes` | `array` | |  | The archetypes used to frame a decision. |
| `decision.saturation_passes` | `integer` | | `1` | The number of saturation passes before option generation stops. |
| `decision.diversite_finalistes_min` | `integer` | | `0` | The minimum diversity required among the finalists. |
| `decision.objectifs.passes` | `integer` | | `1` | The number of passes used to build the objectives. |
| `decision.objectifs.nombre` | `intervalle` | |  | The allowed range for the number of objectives. |
| `decision.objectifs.nombre_d1` | `intervalle` | |  | The allowed range for the number of objectives in the second decision class. |
| `decision.objectifs.categories` | `integer` | | `1` | The number of objective categories. |
| `decision.finalistes` | `intervalle` | |  | The allowed range for the number of finalists. |
| `decision.options_en_parallele` | `intervalle` | |  | The allowed range for the number of options pursued in parallel. |
| `decision.scenarios` | `intervalle` | |  | The allowed range for the number of scenarios. |
| `decision.second_ordre` | `integer` | | `1` | The depth of second-order effects to examine. |
| `decision.raisons_contraires` | `intervalle` | |  | The allowed range for the number of opposing reasons. |
| `decision.audit_questions` | `integer` | | `1` | The number of questions in the decision audit. |
| `decision.p3_controles` | `integer` | | `1` | The number of checks made at the third gate. |
| `decision.refroidissement_d3` | `duree_ou_null` | |  | The cooling-off delay before the fourth decision class is acted on, or null for none. |
| `decision.revue_echantillon.D0` | `ratio` | |  | The share of first-class decisions that is sampled for review. |
| `decision.revue_echantillon.D1` | `ratio` | |  | The share of second-class decisions that is sampled for review. |
| `decision.revue_echantillon.D2` | `ratio` | |  | The share of third-class decisions that is sampled for review. |
| `decision.revue_echantillon.D3` | `ratio` | |  | The share of fourth-class decisions that is sampled for review. |
| `decision.signal_alerte` | `array` | |  | The warning signals that call for a decision to be revisited. |
| `decision.delphi_tours` | `intervalle` | |  | The allowed range for the number of rounds of the Delphi method. |
| `decision.scoring` | `string` | | `"brier"` | The scoring rule used to grade forecasts. |
| `personnel.actif` | `boolean` | |  | Whether the personal module is switched on. |
| `personnel.chaleur_seuil` | `integer` | | `0`, `10` | The warmth level above which the personal safeguards apply, from 0 to 10. |
| `personnel.chaleur_comparaison` | `string`, `null` | | `"au_moins"`, `"plus_de"`, `null` | How the warmth level is compared with its threshold: at least, or more than. Null for no comparison. |
| `personnel.refroidissement` | `array` | |  | The cooling-off rules of the personal module. |
| `personnel.sure` | `integer` | | `0`, `4` | The level of certainty required before a personal answer is given, from 0 to 4. |
| `personnel.raisons_a_redire` | `integer` | | `1` | The number of reasons to disagree that are listed. |
| `personnel.temoins` | `intervalle` | |  | The allowed range for the number of witnesses. |
| `personnel.rumination_tours` | `integer` | | `1` | The number of rounds after which rumination is stopped. |
| `personnel.revues` | `array` | |  | The personal reviews that are held. |
| `personnel.regret_horizons` | `array` | |  | The horizons over which regret is considered. |
| `personnel.importance` | `intervalle` | |  | The allowed range for the importance of a personal matter. |
| `personnel.complaisance.regles` | `integer` | | `1` | The number of rules in the flattery check. |
| `personnel.complaisance.banc.quand` | `string` | |  | When the flattery test bench runs. |
| `personnel.complaisance.banc.mesures` | `array` | |  | The measures taken by the flattery test bench. |
| `personnel.complaisance.banc.seuils` | `object`, `null` | |  | The thresholds of the flattery test bench, or null for none. |
| `enlisement.repetitions` | `integer` | | `1` | The number of repetitions that counts as being bogged down. |
| `enlisement.echecs_avant_releve` | `integer` | | `1` | The number of failures before a handover. |
| `enlisement.corrections_avant_reconception` | `integer` | | `1` | The number of corrections before a redesign. |
| `enlisement.refus.consecutifs` | `integer` | | `1` | The number of consecutive refusals that counts as being bogged down. |
| `enlisement.refus.total` | `integer` | | `1` | The total number of refusals that counts as being bogged down. |
| `enlisement.pilote.gestes` | `integer` | | `1` | The number of pilot actions that counts as being bogged down. |
| `enlisement.pilote.corrections_ratees` | `integer` | | `1` | The number of failed pilot corrections that counts as being bogged down. |
| `enlisement.agir` | `boolean` | `true` | | When true, the bog-down check acts (redirects, stops, hands over, redesigns, through the Hermes kanban commands). When false it runs dry: the actions are produced and announced, never launched. |
| `enlisement.delai_commande_s` | `integer` | `120` | `1` | The time limit of each command of a bog-down action, in seconds. An action that exceeds it fails. |
| `budget.avertissement` | `ratio` | `0.9` | | The share of the budget at which a warning is raised. |
| `budget.au_plafond` | `string` | `"rapport_partiel"` | `"rapport_partiel"` | What happens at the budget ceiling. |
| `budget.campagne` | `number`, `null` | `null` | `0` | The budget of the campaign, or null for none. |
| `budget.facteur_exception` | `number` | `2.0` | `1` | The factor by which an exception may exceed the budget. |
| `tolerances.dimensions` | `array` | |  | The dimensions in which a tolerance is measured. |
| `tolerances.ecart_delai_exception` | `number` | | `0` | The longest delay overrun that an exception may allow. |
| `tolerances.escalade_echelons` | `integer` | | `1` | The number of escalation rungs. |
| `modeles.selection.critere` | `string` | | `"qualite_prix"`, `"qualite_d_abord"`, `"prix_d_abord"` | The criterion of the choice. |
| `modeles.selection.origine` | `string` | |  | The permitted origin of the models. |
| `modeles.selection.index.source` | `string` | |  | The source of the index. |
| `modeles.selection.index.pondere_par_usage` | `boolean` | |  | Whether the index is weighted by the real usage measured in the flux. |
| `modeles.selection.index.fichier` | `string`, `null` | |  | The index file, or null for the one shipped with the module. |
| `modeles.orchestrateur` | `modele` | |  | The strong model of the orchestrator, or null when it is yet to be chosen. |
| `modeles.executants` | `modele` | |  | The model of the executing generals, or null when it is yet to be chosen. |
| `modeles.controleur` | `modele` | |  | The model of the Controller, or null when it is not chosen. |
| `modeles.juge_goal` | `string` | |  | The model that judges goal mode: the Controller or a named model. |
| `modeles.soldats` | `modele` | |  | The model of the soldiers, or null when it is yet to be chosen. |
| `modeles.carte_sensible` | `string` | |  | Retired: a sensitive card now goes through the adversarial review of the Controller, and no code reads this key any more. It is still accepted while instance files carry it. |
| `modeles.generateurs_familles.D1` | `integer` | | `1` | The number of generator families at the second decision class. |
| `modeles.generateurs_familles.D2` | `integer` | | `1` | The number of generator families at the third decision class. |
| `modeles.generateurs_familles.D3` | `integer` | | `1` | The number of generator families at the fourth decision class. |
| `canaux.quotidien` | `string` | |  | The channel for the daily messages. |
| `canaux.urgent` | `string` | |  | The channel for urgent messages. |
| `canaux.bots_discord` | `integer` | | `0` | The number of Discord bots. |
| `canaux.telegram` | `boolean` | |  | Whether Telegram is used. |
| `alertes.niveaux.N1.delai` | `string` | | `"immediat"`, `"prochain_briefing"`, `"briefing_matin_ou_soir"`, `"registre"` | When an alert of the first level is delivered. |
| `alertes.niveaux.N1.regroupe` | `boolean` | |  | Whether alerts of the first level are grouped. |
| `alertes.niveaux.N2.delai` | `string` | | `"immediat"`, `"prochain_briefing"`, `"briefing_matin_ou_soir"`, `"registre"` | When an alert of the second level is delivered. |
| `alertes.niveaux.N2.regroupe` | `boolean` | |  | Whether alerts of the second level are grouped. |
| `alertes.niveaux.N3.delai` | `string` | | `"immediat"`, `"prochain_briefing"`, `"briefing_matin_ou_soir"`, `"registre"` | When an alert of the third level is delivered. |
| `alertes.niveaux.N3.regroupe` | `boolean` | |  | Whether alerts of the third level are grouped. |
| `alertes.niveaux.N4.delai` | `string` | | `"immediat"`, `"prochain_briefing"`, `"briefing_matin_ou_soir"`, `"registre"` | When an alert of the fourth level is delivered. |
| `alertes.niveaux.N4.regroupe` | `boolean` | |  | Whether alerts of the fourth level are grouped. |
| `alertes.niveaux.N5.delai` | `string` | | `"immediat"`, `"prochain_briefing"`, `"briefing_matin_ou_soir"`, `"registre"` | When an alert of the fifth level is delivered. |
| `alertes.niveaux.N5.regroupe` | `boolean` | |  | Whether alerts of the fifth level are grouped. |
| `alertes.discord` | `array` | |  | The alert levels sent to Discord. |
| `alertes.briefing` | `array` | |  | The alert levels included in the briefing. |
| `alertes.registre` | `array` | |  | The alert levels recorded in the registry. |
| `alertes.seuil_incident` | `integer`, `null` | | `1` | The number of alerts that makes an incident, or null for none. |
| `briefings.moments` | `array` | |  | The moments of the day at which a briefing is made. |
| `briefings.heures` | `array`, `null` | |  | The hours of the briefings, or null for the defaults. |
| `suivi.intervalle` | `duree_ou_null` | |  | The interval between follow-up passes, or null for none. |
| `suivi.cartes_datees` | `array` | `[]` | | The cards created at a fixed time or on a date: name, board, title, body, assignee, time or date, and days. |
| `suivi.coordination_min` | `integer` | `5` | `1` | The number of cards the orchestrator handles in one domain before a coordination proposal is made. |
| `crise.modes` | `array` | |  | The crisis modes. |
| `crise.allume` | `object` | |  | The crisis modes that are switched on. |
| `crise.seuils_outils.documents` | `integer` | `2` | `0`, `4` | The mode from which the four crisis documents are required. |
| `crise.seuils_outils.cycle_huit_temps` | `integer` | `3` | `0`, `4` | The mode from which the eight-step cycle sets the rhythm of a period and the briefing gives way. |
| `crise.seuils_outils.cellule_reflexion` | `integer` | `3` | `0`, `4` | The mode from which the reflection cell is held. |
| `crise.seuils_outils.calculateur_echeances` | `integer` | `2` | `0`, `4` | The mode from which the deadline calculator is switched on. |
| `crise.seuils_outils.horizon` | `integer` | `3` | `0`, `4` | The mode from which the anticipation role is designated. |
| `crise.seuils_outils.silence` | `integer` | `3` | `0`, `4` | The mode from which silence cuts the routines that are not part of the crisis. |
| `crise.mode2_analyse` | `duree` | |  | The duration of the analysis at the second crisis mode. |
| `crise.horloges` | `object` | |  | The clocks that run during a crisis. |
| `crise.periode.debut` | `intervalle_duree` | |  | The allowed range of duration for the start of a period. |
| `crise.periode.stable` | `intervalle_duree` | |  | The allowed range of duration for a stable period. |
| `crise.periode.max` | `duree` | |  | The longest duration of a period. |
| `crise.periode.juridique_personnel_par_jour` | `intervalle` | |  | The allowed range for personal and legal matters handled per day. |
| `crise.cycle_temps` | `integer` | | `1` | The number of steps in the cycle. |
| `crise.documents` | `array` | |  | The documents kept during a crisis. |
| `crise.reflexion.questions` | `integer` | | `1` | The number of questions asked in the reflection cell. |
| `crise.reflexion.explications_alternatives_min` | `integer` | | `0` | The minimum number of alternative explanations the reflection cell considers. |
| `crise.options_min` | `integer` | | `1` | The minimum number of options considered in a crisis. |
| `crise.jesip.temps` | `integer` | | `1` | The number of steps of the joint-response checklist. |
| `crise.jesip.controles` | `integer` | | `1` | The number of checks of the joint-response checklist. |
| `crise.pause.reflexion` | `duree` | |  | The duration of the reflection pause. |
| `crise.pause.pour` | `duree` | |  | The duration of the pause taken for rest. |
| `crise.adjoint_au_dela` | `integer` | | `1` | The number of items beyond which a deputy is appointed. |
| `crise.releve_chef` | `duree` | |  | The duration after which the lead is relieved. |
| `crise.fatigue` | `intervalle_duree` | |  | The allowed range of duration for fatigue limits. |
| `crise.retex.chaud` | `intervalle_duree` | |  | The allowed range of duration for the hot debrief. |
| `crise.retex.froid` | `duree` | |  | The duration after which the cold debrief is held. |
| `crise.exercice.cadence` | `string` | |  | How often a crisis exercise is run. |
| `crise.exercice.objectifs` | `intervalle` | |  | The allowed range for the number of objectives of an exercise. |
| `crise.exercice.duree_min` | `duree` | |  | The shortest duration of an exercise. |
| `crise.exercice.observateurs_passifs_max` | `integer` | | `0` | The largest number of passive observers in an exercise. |
| `crise.dossier` | `chemin_ou_null` | `null` | | The folder of the crisis registry and its writings, or null for a `Crise` folder inside the Empire folder. |
| `crise.declencheurs` | `object` | `{"vigilance": ["signal_faible", "un_seul_domaine", "reversible"], "alerte": ["deuxieme_domaine", "visible_exterieur", "analyse_sans_resolution", "horloge_legale"], "crise": ["enjeux_depassent", "irreversible_proche"], "crise_majeure": ["plusieurs_domaines", "autorites_exterieures", "enjeux_existentiels"]}` | | The triggers shared by each mode, keyed by the mode name. A declaration names at least one. |
| `crise.scenarios` | `object` | `{}` | | The crisis scenarios of the instance, keyed by name. |
| `crise.cycle` | `array` | `["point_situation", "previens_moi_si", "objectifs", "options", "decision", "taches", "execution", "revue"]` | `1` | The steps of a period, in order. Their number is the number of cycle steps. |
| `crise.redescente.saut_max` | `integer` | `2` | `1` | The largest number of ranks that one step-down action may cross (crisis, alert, watch). |
| `crise.sortie.criteres` | `array` | `["objectifs_ou_stable", "previens_moi_si_clos", "reste_confie", "communication_close", "preuves_conservees", "main_courante_close", "retex_date"]` | | The exit criteria of a crisis, all of which must hold before the return to watch. |
| `crise.sortie.accord_de` | `string`, `null` | `null` | `.*\S.*` | Who must agree to the end of a crisis, or null when no agreement is required. |
| `crise.classement.reversibilite` | `array` | `["reversible", "couteuse", "irreversible"]` | `1` | The reversibility classes that are accepted. |
| `crise.previens.max` | `integer` | `5` | `1` | The largest number of open heads-up notes. |
| `crise.suites.issues_min` | `integer` | `2` | `1` | The minimum number of outcomes for each follow-up. |
| `crise.logistique.repas` | `duree` | `"6h"` | | The interval after which a meal is offered. |
| `crise.suppleant.designe` | `string`, `null` | `null` | `.*\S.*` | The designated deputy, or null for none. |
| `crise.suppleant.des_rang` | `integer`, `null` | `null` | `0`, `4` | The mode from which a deputy is required, or null for never. |
| `crise.silence.passe` | `array` | `["N1"]` | | The alert levels that pass through silence. |
| `crise.silence.routines` | `array` | `[]` | | The routines suspended during a crisis, by identifier. |
| `crise.personnelle.dossier` | `chemin_ou_null` | `null` | | The folder of the personal crisis files, or null for a `Crise` folder inside the personal registry. |
| `long_cours.increment` | `intervalle_duree` | |  | The allowed range of duration for one increment of long-running work. |
| `long_cours.socle_echantillon_session.min` | `ratio` | |  | The lowest share of the test suite sampled in a session. |
| `long_cours.socle_echantillon_session.max` | `ratio` | |  | The highest share of the test suite sampled in a session. |
| `long_cours.socle_echantillon_session.deterministe` | `boolean` | |  | Whether the session sample is deterministic. |
| `long_cours.socle_suite_complete` | `string` | | `"chaque_session"`, `"chaque_jalon"`, `"hebdomadaire"` | How often the complete test suite runs. |
| `long_cours.socle_instabilite_max` | `ratio` | |  | The highest share of unstable tests that is tolerated. |
| `long_cours.derive_comparaison` | `string`, `null` | | `"chaque_jalon"`, `"hebdomadaire"`, `null` | How often results are compared to detect drift, or null for never. |
| `long_cours.dette_revue` | `string` | |  | How the review of technical debt is scheduled. |
| `long_cours.retours_conversion_notification` | `integer`, `null` | | `1` | The number of returns after which a conversion notification is sent, or null for none. |
| `long_cours.rendez_vous_durees` | `object` | |  | The durations allotted to each kind of meeting. |
| `long_cours.socle_rapports` | `chemin_ou_null` | `null` | | The folder of the dated reports of the green baseline, or null for a `Socle` folder inside the Empire folder. |
| `long_cours.socle_niveau_min` | `niveau` | `"operation"` | | The card level from which closing a card requires a green baseline. |
| `long_cours.contexte.compactions_avant_releve` | `integer` | `2` | `1` | The number of context compactions before a context handover. |
| `long_cours.contexte.alerte_tokens` | `integer`, `null` | `200000` | `1` | The number of input tokens that raises the fill alert, or null for none. |
| `organisation.envergure_max` | `integer` | `7` | `1` | The largest size of an organisation. |
| `organisation.marechale_seuil` | `integer` | `2` | `1` | The number of generals from which a Marshal is required. |
| `organisation.outils_permanents_max` | `integer` | | `1` | The largest number of permanent tools. |
| `organisation.outils_noyau` | `array` | |  | The core tools. |
| `organisation.outils_noyau_correspondance` | `object`, `null` | `null` | | For each core tool, the Hermes toolsets that carry it, or null for the module's table. |
| `organisation.appui_conditions.nombre` | `integer` | | `1` | The number of conditions for support. |
| `organisation.appui_conditions.generaux_domaine_min` | `integer` | | `1` | The minimum number of domain generals for support. |
| `organisation.examen.cas` | `integer` | | `1` | The number of cases in the entrance exam. |
| `organisation.examen.pieges` | `integer` | | `0` | The number of traps in the entrance exam. |
| `organisation.examen.epreuves_protocole` | `integer` | | `0` | The number of protocol tests in the entrance exam. |
| `organisation.examen.seuil` | `string` | |  | The pass mark of the entrance exam. |
| `organisation.recrutement_configurations` | `integer` | | `1` | The number of configurations tried when recruiting. |
| `organisation.salons.bots` | `intervalle` | |  | The allowed range for the number of bots in a room. |
| `organisation.salons.tours_max` | `integer` | | `1` | The largest number of turns in a room. |
| `organisation.eclaireur_veille` | `string` | | `"lundi"`, `"mardi"`, `"mercredi"`, `"jeudi"`, `"vendredi"`, `"samedi"`, `"dimanche"` | Retired: replaced by a per-general weekly schedule that no code reads. Still accepted for instance files that carry it. |
| `organisation.plafond_agents` | `integer`, `null` | | `1` | The ceiling on agents: cards in progress across the whole host, pushed into the Hermes kanban limit at handover. Null while the decision is pending. |
| `organisation.contexte_soul_pages` | `integer` | | `1` | The number of pages of context in a soul file. |
| `organisation.resume_soldat_tokens` | `intervalle` | |  | The allowed range for the length of a soldier's summary, in tokens. |
| `organisation.sorties_synthese.lignes` | `integer` | | `1` | The number of lines of a synthesis output. |
| `organisation.sorties_synthese.pointeur` | `boolean` | |  | Whether a synthesis output ends with a pointer to the journal. |
| `organisation.taille.fichier_lignes` | `integer` | `400` | `1` | The number of lines in a file, upper bound excluded. |
| `organisation.taille.fonction_lignes` | `integer` | `50` | `1` | The number of lines in a function, upper bound excluded. |
| `organisation.ledger_fenetre` | `duree` | `"1sem"` | | The window of each profile's ledger that is read back. |
| `lecons.max_par_mission` | `integer` | | `0` | The most lessons that one mission may add. |
| `lecons.verdicts` | `array` | |  | The verdicts that may lead to a lesson. |
| `lecons.listes` | `array`, `null` | `null` | | The lesson lists that are accepted, or null to switch the two-list rule off. |
| `lecons.motifs_dossier` | `array`, `null` | `null` | | The regular expressions refused inside a lesson, such as a path or a card. Required together with the lists. |
| `lecons.remplacement_seul` | `boolean`, `null` | `null` | | When true, a lesson is replaced and never edited in place. When null, false. |
| `banc.partie_cachee` | `number`, `null` | | `0`, `1` | The share of the test bench hidden from the generals, from 0 to 1, or null when not yet set. |
| `banc.renouvellement` | `duree_ou_null` | |  | The delay after which the hidden part is renewed, or null when not yet decided. |
| `banc.armes` | `array` | |  | The weapons for which a test bench exists. Each is a folder of the bench and of its hidden counterpart. |
| `banc.fichier_pieges` | `nom_fichier` | |  | The file of trap phrases, kept in the hidden folder of each weapon. |
| `banc.marqueurs` | `array` | |  | The grading verdict markers refused in a doctrine, compared after normalisation. |
| `banc.motifs` | `array` | |  | The regular expressions applied to the normalised text: the identifier of a test case is refused. |
| `banc.taille_max_octets` | `integer` | | `1` | The size beyond which a sheet is not read and is refused as unverifiable. |
| `banc.orchestrateur.essais` | `integer` | `3` | `1` | The number of attempts per case. |
| `banc.orchestrateur.champs` | `array` | `["terrain", "niveau", "urgence", "playbook", "proprietaire", "porte_monarque", "intensite_controle"]` | `1` | The fields required on a classification sheet. |
| `banc.orchestrateur.formes` | `array` | `["parallele", "sequentiel", "essais_paralleles", "lots_paralleles"]` | `1` | The accepted forms of work. |
| `banc.orchestrateur.dossier_instance` | `chemin_ou_null` | `null` | | The folder of the frozen cases, or null for the default folder inside the Empire folder. |
| `banc.orchestrateur.rejeux` | `chemin_ou_null` | `null` | | The folder of the replays, or null for the default folder inside the Empire folder. |
| `amelioration.cibles` | `integer` | | `1` | The number of targets in an improvement round. |
| `amelioration.plancher` | `string` | | `"meilleure_version"` | The floor an improvement must not fall below. |
| `amelioration.epsilon` | `number` | | `0` | The smallest gain that counts as an improvement. |
| `amelioration.patience` | `integer` | | `1` | The number of rounds without gain before the improvement stops. |
| `amelioration.taille_outil_lignes` | `integer` | | `1` | The largest size of a tool, in lines. |
| `playbooks.cle_idempotence` | `array` | |  | The parts of the idempotence key, in order: playbook, instance and card, once each. |
| `playbooks.dossier` | `chemin_ou_null` | |  | The folder of the playbooks, or null for the `Playbooks` folder inside the Empire folder. |
| `playbooks.auteur` | `texte` | |  | The author recorded on each card. |
| `playbooks.prefixe_cle` | `texte` | |  | The prefix of the key, in the form prefix, playbook, instance, card. |
| `playbooks.profils` | `array` | |  | The known profiles. An empty list means those found in the profiles folder of the Hermes root, as Hermes does. |
| `playbooks.etapes_irreversibles` | `array` | |  | The steps whose card is an irreversible action: the principal's gate is mandatory there. |
| `playbooks.portes_par_etape.1` | `porte` | |  | The gate of step 1. |
| `playbooks.portes_par_etape.2` | `porte` | |  | The gate of step 2. |
| `playbooks.portes_par_etape.3` | `porte` | |  | The gate of step 3. |
| `playbooks.portes_par_etape.4` | `porte` | |  | The gate of step 4. |
| `playbooks.portes_par_etape.5` | `porte` | |  | The gate of step 5. |
| `playbooks.portes_par_etape.6` | `porte` | |  | The gate of step 6. |
| `playbooks.portes_par_etape.7` | `porte` | |  | The gate of step 7. |
| `playbooks.portes_par_etape.8` | `porte` | |  | The gate of step 8. |
| `playbooks.portes_par_etape.9` | `porte` | |  | The gate of step 9. |
| `playbooks.portes_par_etape.10` | `porte` | |  | The gate of step 10. |
| `playbooks.portes_par_etape.11` | `porte` | |  | The gate of step 11. |
| `playbooks.portes_par_etape.12` | `porte` | |  | The gate of step 12. |
| `playbooks.delai_commande_s` | `number` | | `1` | The longest time a Hermes command may take, in seconds. |
| `playbooks.dossier_verrous` | `chemin_ou_null` | |  | The folder of the locks used when executing, or null for the system temporary folder. |
| `playbooks.source` | `chemin_ou_null` | `null` | | The source folder of the playbooks, or null for the `playbooks` folder at the root of the harness. |
| `playbooks.skill_index` | `nom_court` | `"playbooks"` | | The name of the skill that indexes the playbooks. |
| `registres.relectures` | `array` | |  | The review cadences allowed in the header of a registry. |
| `registres.verrou_attente_s` | `number` | | `0` | The longest wait for the write lock, in seconds. Beyond it the write is refused. |
| `registres.probleme.statuts` | `array` | |  | The statuses of a problem sheet. |
| `registres.probleme.statut_clos` | `mot` | |  | The status that triggers the closing check. |
| `registres.probleme.fermeurs` | `array` | |  | The profiles that may close a sheet once its effectiveness is established. |
| `registres.probleme.niveaux` | `array` | |  | The levels of a correction: the action (single loop) or the rule (double loop). |
| `registres.probleme.boucle_double` | `boolean` | |  | When true, at closing at least one correction addresses the rule that produced the gap. |
| `registres.probleme.delai_efficacite_h` | `number` | | `0` | The shortest delay, in hours, between the last correction and the observed effectiveness. |
| `registres.probleme.racines_attenuation` | `array` | |  | The roots that mark a mitigation. A correction that carries one is refused. |
| `registres.probleme.registres` | `array` | |  | The registries whose every anchored write checks the sheets that were added or changed. |
| `registres.probleme.controle_a_l_ecriture` | `boolean` | |  | Whether each anchored write to a problem registry checks its sheets. |
| `registres.ecriture_ancree.racines` | `array`, `null` | |  | The library folders where anchoring is mandatory, or null for the Empire folder. |
| `registres.ecriture_ancree.commande` | `texte` | |  | The `empire` program as an agent calls it in the terminal, named in the refusal message. |
| `flux.statuts_outil.ok` | `statut_flux` | |  | The flux status when a post-tool hook reports the status `ok`. |
| `flux.statuts_outil.error` | `statut_flux` | |  | The flux status when a post-tool hook reports the status `error`. |
| `flux.statuts_outil.blocked` | `statut_flux` | |  | The flux status when a post-tool hook reports the status `blocked`. |
| `flux.statuts_outil.cancelled` | `statut_flux` | |  | The flux status when a post-tool hook reports the status `cancelled`. |
| `flux.statuts_sous_agent.completed` | `statut_flux` | |  | The flux status when a sub-agent stop reports the child status `completed`. |
| `flux.statuts_sous_agent.interrupted` | `statut_flux` | |  | The flux status when a sub-agent stop reports the child status `interrupted`. |
| `flux.statuts_sous_agent.failed` | `statut_flux` | |  | The flux status when a sub-agent stop reports the child status `failed`. |
| `flux.statuts_sous_agent.error` | `statut_flux` | |  | The flux status when a sub-agent stop reports the child status `error`. |
| `flux.statuts_sous_agent.timeout` | `statut_flux` | |  | The flux status when a sub-agent stop reports the child status `timeout`. |
| `flux.appels_modele` | `boolean` | |  | Whether to write one line per model call of the main loop: model, input and output tokens, duration, and never any content. |
| `flux.statuts_approbation.once` | `statut_flux` | |  | The flux status when an approval response carries the choice `once`. |
| `flux.statuts_approbation.session` | `statut_flux` | |  | The flux status when an approval response carries the choice `session`. |
| `flux.statuts_approbation.always` | `statut_flux` | |  | The flux status when an approval response carries the choice `always`. |
| `flux.statuts_approbation.smart_approve` | `statut_flux` | |  | The flux status when an approval response carries the choice `smart_approve`. |
| `flux.statuts_approbation.deny` | `statut_flux` | |  | The flux status when an approval response carries the choice `deny`. |
| `flux.statuts_approbation.timeout` | `statut_flux` | |  | The flux status when an approval response carries the choice `timeout`. |
| `flux.statuts_approbation.cancelled` | `statut_flux` | |  | The flux status when an approval response carries the choice `cancelled`. |
| `flux.statuts_approbation.notify_failed` | `statut_flux` | |  | The flux status when an approval response carries the choice `notify_failed`. |
| `flux.statuts_approbation.smart_deny` | `statut_flux` | |  | The flux status when an approval response carries the choice `smart_deny`. |
| `flux.types_approbation.humain` | `statut_flux` | |  | The line type when no decider is given: a person answered, or nobody did. |
| `flux.types_approbation.aux_llm` | `statut_flux` | |  | The line type when the decider is the automatic judge of Hermes. |
| `flux.types_approbation.autre` | `statut_flux` | |  | The line type for any other decider. |
| `flux.outils_approbation` | `array` | |  | How the flux tool is derived from the pattern key of an approval response. The longest pattern wins, and with no pattern the tool stays absent. |
| `flux.enrichir_sessions` | `boolean` | |  | Whether to add model, tokens and cost to session and sub-agent ends, read from the state database in read-only mode. |
| `flux.prefixes_refus` | `array` | |  | The marks of a refused approval in a tool result. A JSON result whose error key starts with one of these prefixes is written as blocked in the flux. |
| `flux.tic.actif` | `boolean` | |  | When true, each dispatcher tick runs the task event reader on the ticked board and finishes the archived boards. When false, nothing runs and the reading is done by hand. |
| `flux.tic.observateur` | `boolean` | |  | When true, the same pass also runs the observer, which reads closings and stale cards, on the ticked board. |
| `flux.tic.observateur_initialise` | `boolean` | |  | When true, at the first tick of a board that has no observer cursor, the cursor is set to the end of the table without processing anything, so a start does not replay the board history. |
| `flux.tic.fond` | `boolean` | |  | When true, the pass runs in a separate thread and the hook returns to the dispatcher at once, because the hook has no time limit. A tick that arrives during a pass of the same board is skipped. |
| `flux.kanban.boards` | `array`, `null` | |  | The boards that are read, or null for the default board and every board of the Hermes kanban folder. |
| `flux.kanban.curseurs` | `chemin_ou_null` | |  | The folder of the cursors and locks, or null for a state folder outside the vault. |
| `flux.kanban.lot` | `integer` | | `1` | The number of events read in one batch between two cursor saves. |
| `flux.kanban.etats.created` | `statut_flux` | |  | The flux status for the task event kind `created`. |
| `flux.kanban.etats.promoted` | `statut_flux` | |  | The flux status for the task event kind `promoted`. |
| `flux.kanban.etats.promoted_manual` | `statut_flux` | |  | The flux status for the task event kind `promoted_manual`. |
| `flux.kanban.etats.specified` | `statut_flux` | |  | The flux status for the task event kind `specified`. |
| `flux.kanban.etats.decomposed` | `statut_flux` | |  | The flux status for the task event kind `decomposed`. |
| `flux.kanban.etats.claimed` | `statut_flux` | |  | The flux status for the task event kind `claimed`. |
| `flux.kanban.etats.completed` | `statut_flux` | |  | The flux status for the task event kind `completed`. |
| `flux.kanban.etats.review_requested` | `statut_flux` | |  | The flux status for the task event kind `review_requested`. |
| `flux.kanban.etats.changes_requested` | `statut_flux` | |  | The flux status for the task event kind `changes_requested`. |
| `flux.kanban.etats.review_reopened` | `statut_flux` | |  | The flux status for the task event kind `review_reopened`. |
| `flux.kanban.etats.blocked` | `statut_flux` | |  | The flux status for the task event kind `blocked`. |
| `flux.kanban.etats.dependency_wait` | `statut_flux` | |  | The flux status for the task event kind `dependency_wait`. |
| `flux.kanban.etats.block_loop_detected` | `statut_flux` | |  | The flux status for the task event kind `block_loop_detected`. |
| `flux.kanban.etats.unblocked` | `statut_flux` | |  | The flux status for the task event kind `unblocked`. |
| `flux.kanban.etats.scheduled` | `statut_flux` | |  | The flux status for the task event kind `scheduled`. |
| `flux.kanban.etats.archived` | `statut_flux` | |  | The flux status for the task event kind `archived`. |
| `flux.kanban.etats.status` | `statut_flux` | |  | The flux status for the task event kind `status`. |
| `flux.kanban.etats.reclaimed` | `statut_flux` | |  | The flux status for the task event kind `reclaimed`. |
| `flux.kanban.etats.reconciled` | `statut_flux` | |  | The flux status for the task event kind `reconciled`. |
| `flux.kanban.etats.crashed` | `statut_flux` | |  | The flux status for the task event kind `crashed`. |
| `flux.kanban.etats.protocol_violation` | `statut_flux` | |  | The flux status for the task event kind `protocol_violation`. |
| `flux.kanban.etats.rate_limited` | `statut_flux` | |  | The flux status for the task event kind `rate_limited`. |
| `flux.kanban.etats.timed_out` | `statut_flux` | |  | The flux status for the task event kind `timed_out`. |
| `flux.kanban.etats.stale` | `statut_flux` | |  | The flux status for the task event kind `stale`. |
| `flux.kanban.etats.spawn_failed` | `statut_flux` | |  | The flux status for the task event kind `spawn_failed`. |
| `flux.kanban.etats.gave_up` | `statut_flux` | |  | The flux status for the task event kind `gave_up`. |
| `flux.kanban.etats.claim_rejected` | `statut_flux` | |  | The flux status for the task event kind `claim_rejected`. |
| `flux.kanban.etats.imported` | `statut_flux` | |  | The flux status for the task event kind `imported`. |
| `flux.kanban.etats.completion_blocked_empty_result` | `statut_flux` | |  | The flux status for the task event kind `completion_blocked_empty_result`. |
| `flux.kanban.etats.completion_blocked_hallucination` | `statut_flux` | |  | The flux status for the task event kind `completion_blocked_hallucination`. |
| `flux.kanban.ignores` | `array` | |  | The known event kinds that are counted and never written. |
| `garde.profils_en_service` | `array` | |  | The profiles in service: any write to their folder is refused without an authorisation. The default profile is the Hermes root. |
| `garde.crontab_chemins` | `array` | |  | The crontab files on macOS. The crontab command is judged separately. |
| `garde.dossier_autorisations` | `chemin` | |  | The folder of the authorisations: one YAML file per handover or exception sheet, with its sheet, targets and expiry. |
| `garde.proteger_autorisations` | `boolean` | |  | Whether the guard also refuses to write to its own authorisation folder. |
| `garde.journal` | `chemin` | |  | The JSONL journal of each verdict, without the content of any command. |
| `garde.dossier_alias` | `chemin` | |  | The folder of the profile aliases that Hermes creates. Each alias launches Hermes with its profile. |
| `garde.etat.elements` | `array` | | `1` | The files and folders recorded in the folder of each profile in service, by name. |
| `garde.etat.exclus` | `array` | |  | The names (fnmatch patterns, exact case) skipped at any depth in a recorded folder: the state that Hermes rewrites by itself, such as counters, locks and caches. |
| `pulse.sources` | `array` | |  | The categories that are inventoried. A source that is removed leaves the catalogue and the independent survey. |
| `pulse.profils` | `array`, `null` | |  | The profiles that are inventoried, or null to discover them: the root is the default profile, and each profile folder that holds a configuration file. |
| `pulse.hermes_code` | `chemin_ou_null` | |  | The installed Hermes code, read for internal tasks, or null for the default location under the Hermes root. |
| `pulse.explications` | `chemin_ou_null` | |  | A YAML file of machine-specific explanations (gap rules, notes), or null for none. |
| `pulse.launchd.domaine_systeme` | `array` | |  | The system-domain folders, which a non-root service listing cannot see and which are therefore not expected in the survey. |
| `pulse.launchd.passerelle` | `array` | |  | The labels of the services that carry the Hermes gateway. |
| `pulse.commandes.delai_s` | `integer` | | `1` | The longest time a command of the survey may take, in seconds. |
| `pulse.motifs_modele` | `array` | |  | The patterns that say a script calls a model, matched on normalised text. |
| `pulse.motifs_chaines` | `array` | |  | The commands that wake a model through a chain: a card that is created wakes the dispatcher. |
| `pulse.profils_scripts` | `array` | |  | The profiles woken by a script whose argument vector carries a variable profile. A profile written in clear in the code wins. |
| `pulse.hermes_defauts.kanban.dispatch_in_gateway` | `boolean` | |  | The Hermes default for the kanban setting that runs the dispatcher inside the gateway. |
| `pulse.hermes_defauts.kanban.dispatch_interval_seconds` | `integer` | | `1` | The Hermes default for the kanban dispatcher interval, in seconds. |
| `pulse.hermes_defauts.kanban.notify_in_gateway` | `boolean` | |  | The Hermes default for the kanban setting that runs the notifier inside the gateway. |
| `pulse.hermes_defauts.kanban.review_dispatch` | `boolean` | |  | The Hermes default for the kanban setting that dispatches reviews. |
| `pulse.hermes_defauts.kanban.auto_decompose` | `boolean` | |  | The Hermes default for the kanban setting that splits triage cards automatically with a model. |
| `pulse.hermes_defauts.kanban.auto_decompose_per_tick` | `integer` | | `0` | The Hermes default for the most cards split at each tick. |
| `pulse.hermes_defauts.curator.enabled` | `boolean` | |  | The Hermes default for whether the skill curator is active. |
| `pulse.hermes_defauts.curator.interval_hours` | `number` | | `1` | The Hermes default for the curator interval, in hours. |
| `pulse.hermes_defauts.curator.consolidate` | `boolean` | |  | The Hermes default for whether the curator consolidates with a model. |
| `pulse.hermes_defauts.intervalle_ticker_s` | `integer` | | `1` | The interval of the routine ticker, in seconds. |
| `pulse.hermes_defauts.intervalle_notificateur_s` | `integer` | | `1` | The interval of the board notifier, in seconds. |
| `pulse.passerelle.taches.Runtime heartbeat` | `tache_passerelle` | |  | The annotation of the internal gateway task `Runtime heartbeat`. |
| `pulse.passerelle.taches.Cron durable delivery queue drain` | `tache_passerelle` | |  | The annotation of the internal gateway task `Cron durable delivery queue drain`. |
| `pulse.passerelle.taches.Channel directory refresh` | `tache_passerelle` | |  | The annotation of the internal gateway task `Channel directory refresh`. |
| `pulse.passerelle.taches.Media cache cleanup` | `tache_passerelle` | |  | The annotation of the internal gateway task `Media cache cleanup`. |
| `pulse.passerelle.taches.Paste sweep` | `tache_passerelle` | |  | The annotation of the internal gateway task `Paste sweep`. |
| `pulse.passerelle.taches.Auto-prune low-disk prompt` | `tache_passerelle` | |  | The annotation of the internal gateway task `Auto-prune low-disk prompt`. |
| `pulse.passerelle.taches.Misfire catch-up sweep` | `tache_passerelle` | |  | The annotation of the internal gateway task `Misfire catch-up sweep`. |
| `pulse.passerelle.taches.Cron ticker supervisor` | `tache_passerelle` | |  | The annotation of the internal gateway task `Cron ticker supervisor`. |
| `pulse.passerelle.taches.Curator tick` | `tache_passerelle` | |  | The annotation of the internal gateway task `Curator tick`. |
| `pulse.passerelle.taches.state.db maintenance tick` | `tache_passerelle` | |  | The annotation of the internal gateway task `state.db maintenance tick`. |
| `pulse.passerelle.taches.Plugin update check` | `tache_passerelle` | |  | The annotation of the internal gateway task `Plugin update check`. |
| `pulse.passerelle.taches.Deferred FTS retry tick` | `tache_passerelle` | |  | The annotation of the internal gateway task `Deferred FTS retry tick`. |
| `pulse.passerelle.taches.gateway housekeeping memory trim` | `tache_passerelle` | |  | The annotation of the internal gateway task `gateway housekeeping memory trim`. |
| `pulse.passerelle.taches.MCP config reconcile` | `tache_passerelle` | |  | The annotation of the internal gateway task `MCP config reconcile`. |
| `pulse.passerelle.taches.Checkpoint prune tick` | `tache_passerelle` | |  | The annotation of the internal gateway task `Checkpoint prune tick`. |
| `pulse.passerelle.taches.session_housekeeping_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `session_housekeeping_watcher`. |
| `pulse.passerelle.taches.model_catalog_refresh_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `model_catalog_refresh_watcher`. |
| `pulse.passerelle.taches.session_stall_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `session_stall_watcher`. |
| `pulse.passerelle.taches.kanban_notifier_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `kanban_notifier_watcher`. |
| `pulse.passerelle.taches.kanban_dispatcher_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `kanban_dispatcher_watcher`. |
| `pulse.passerelle.taches.handoff_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `handoff_watcher`. |
| `pulse.passerelle.taches.async_delegation_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `async_delegation_watcher`. |
| `pulse.passerelle.taches.loop_wakeup_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `loop_wakeup_watcher`. |
| `pulse.passerelle.taches.profile_reconcile_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `profile_reconcile_watcher`. |
| `pulse.passerelle.taches.cron_ticker` | `tache_passerelle` | |  | The annotation of the internal gateway task `cron_ticker`. |
| `pulse.passerelle.taches.hosted_room_worker` | `tache_passerelle` | |  | The annotation of the internal gateway task `hosted_room_worker`. |
| `pulse.passerelle.taches.runtime_downgrade_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `runtime_downgrade_watcher`. |
| `pulse.passerelle.taches.scale_to_zero_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `scale_to_zero_watcher`. |
| `pulse.passerelle.taches.drain_control_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `drain_control_watcher`. |
| `pulse.passerelle.taches.heartbeat_poller` | `tache_passerelle` | |  | The annotation of the internal gateway task `heartbeat_poller`. |
| `pulse.passerelle.taches.platform_reconnect_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `platform_reconnect_watcher`. |
| `pulse.passerelle.taches.process_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `process_watcher`. |
| `pulse.passerelle.taches.unmanaged_idle_exit_watcher` | `tache_passerelle` | |  | The annotation of the internal gateway task `unmanaged_idle_exit_watcher`. |
| `pulse.passerelle.taches.schedule_resume_pending_sessions` | `tache_passerelle` | |  | The annotation of the internal gateway task `schedule_resume_pending_sessions`. |
| `pulse.passerelle.taches.await_startup_boot_sends` | `tache_passerelle` | |  | The annotation of the internal gateway task `await_startup_boot_sends`. |
| `pulse.passerelle.taches.schedule_flood_redelivery` | `tache_passerelle` | |  | The annotation of the internal gateway task `schedule_flood_redelivery`. |
| `pulse.passerelle.taches.loop_heartbeat_task` | `tache_passerelle` | |  | The annotation of the internal gateway task `loop_heartbeat_task`. |
| `pulse.passerelle.taches.delivery_queue_watch` | `tache_passerelle` | |  | The annotation of the internal gateway task `delivery_queue_watch`. |
| `pulse.passerelle.taches.systemd_watchdog` | `tache_passerelle` | |  | The annotation of the internal gateway task `systemd_watchdog`. |
| `pulse.passerelle.demarrage.fichiers` | `array` | |  | The code files in which each task-creation call is a task. |
| `pulse.passerelle.demarrage.prefixes` | `array` | |  | The prefixes of the gateway functions in which each task-creation call is a task. |
| `pulse.passerelle.supplementaires` | `array` | |  | Tasks started outside the searches above, found by pattern in the installed code. |
| `pulse.regles` | `array` | |  | The generic rules that explain gaps. |
| `pulse.cout.sources` | `array` | `["session_model_usage", "executions", "usage_audit", "auxiliaires", "admissions"]` | | The cost sources that are read and written. |
| `pulse.cout.plafonds` | `object` | `{}` | | The spending ceilings per profile, per day and per week in dollars. An empty table means none. |
| `pulse.cout.preuve_sessions_max` | `integer` | `5` | `1` | The number of sessions cited as proof of an overrun. |
| `pulse.cout.board` | `string`, `null` | `null` | `^[a-z0-9][a-z0-9_-]{0,63}$` | The board of the overrun cards, or null for the current board. |
| `pulse.retours.minimum` | `integer` | `10` | `1` | The minimum number of returns before a notification. |
| `pulse.retours.hausse_semaines` | `integer` | `3` | `1` | The number of weeks of increase that makes a lasting increase. |
| `extensions.armurerie.onglet` | `boolean` | |  | Whether the armoury tab is shown. |
| `extensions.armurerie.regle` | `array` | |  | The armoury rules. |
| `extensions.evaluateur.mode` | `string` | | `"recommandation"` | The mode of the evaluator. |
| `extensions.evaluateur.rejeu_banc` | `boolean` | |  | Whether the evaluator replays the test bench. |
| `extensions.tableau_de_bord.port` | `integer` | | `1`, `65535` | The port of the dashboard. |
| `extensions.tableau_de_bord.etat` | `string`, `null` | |  | The state file of the dashboard, or null for none. |
| `hermes.version_verifiee` | `string` | |  | The Hermes version against which the instance was verified. |
| `hermes.kanban.auto_decompose` | `boolean`, `null` | |  | The Hermes setting for automatic splitting of kanban cards, or null to leave it alone. |
| `hermes.kanban.orchestrator_profile` | `string`, `null` | |  | The Hermes setting for the kanban orchestrator profile, or null to leave it alone. |
| `hermes.kanban.default_assignee` | `string`, `null` | |  | The Hermes setting for the default assignee of a kanban card, or null to leave it alone. |
| `hermes.kanban.auto_subscribe_on_create` | `boolean`, `null` | |  | The Hermes setting for subscribing automatically on card creation, or null to leave it alone. |
| `hermes.kanban.review_dispatch` | `boolean`, `null` | |  | The Hermes setting for dispatching reviews, or null to leave it alone. |
| `hermes.kanban.failure_limit` | `integer`, `null` | | `1` | The Hermes setting for the number of failures tolerated, or null to leave it alone. |
| `hermes.kanban.dispatch_stale_timeout_seconds` | `integer`, `null` | | `0` | The Hermes setting for the stale dispatch timeout in seconds, or null to leave it alone. |
| `hermes.kanban.auto_decompose_per_tick` | `integer`, `null` | | `1` | The Hermes setting for the most cards split per tick, or null to leave it alone. |
| `hermes.kanban.max_in_progress_per_profile` | `integer`, `null` | | `1` | The Hermes setting for the most cards in progress per profile, or null to leave it alone. |
| `hermes.delegation.oneshot_max_children` | `integer`, `null` | | `0` | The Hermes setting for the most children of a one-shot delegation, or null to leave it alone. |
| `hermes.delegation.max_concurrent_children` | `integer`, `null` | | `1` | The Hermes setting for the most children running at once, or null to leave it alone. |
| `hermes.delegation.max_iterations` | `integer`, `null` | | `1` | The Hermes setting for the most iterations of a delegated agent, or null to leave it alone. |
| `hermes.delegation.max_spawn_depth` | `integer`, `null` | | `1` | The Hermes setting for the deepest chain of spawned agents, or null to leave it alone. |
| `hermes.delegation.max_summary_chars` | `integer`, `null` | | `0` | The Hermes setting for the longest delegation summary, in characters, or null to leave it alone. |
| `hermes.goals.max_turns` | `integer`, `null` | | `1` | The Hermes setting for the most turns of a goal, or null to leave it alone. |
| `hermes.agent.max_turns` | `integer`, `null` | | `1` | The Hermes setting for the most turns of an agent, or null to leave it alone. |
| `hermes.agent.max_verify_nudges` | `integer`, `null` | | `0` | The Hermes setting for the most verification nudges, or null to leave it alone. |
| `hermes.agent.budget_warning_ratio` | `number`, `null` | | `0`, `1` | The Hermes setting for the budget warning ratio, from 0 to 1, or null to leave it alone. |
| `hermes.agent.stall_guards` | `boolean`, `null` | |  | The Hermes setting for the stall guards, or null to leave it alone. |
| `hermes.tool_loop_guardrails.hard_stop_enabled` | `boolean`, `null` | |  | The Hermes setting that enables the hard stop of a looping tool, or null to leave it alone. |
| `hermes.tool_loop_guardrails.warn_after.exact_failure` | `integer` | | `1` | The number of identical failures after which a warning is raised. |
| `hermes.tool_loop_guardrails.warn_after.same_tool_failure` | `integer` | | `1` | The number of failures of the same tool after which a warning is raised. |
| `hermes.tool_loop_guardrails.warn_after.idempotent_no_progress` | `integer` | | `1` | The number of idempotent calls without progress after which a warning is raised. |
| `hermes.tool_loop_guardrails.hard_stop_after.exact_failure` | `integer` | | `1` | The number of identical failures after which the loop is stopped. |
| `hermes.tool_loop_guardrails.hard_stop_after.same_tool_failure` | `integer` | | `1` | The number of failures of the same tool after which the loop is stopped. |
| `hermes.tool_loop_guardrails.hard_stop_after.idempotent_no_progress` | `integer` | | `1` | The number of idempotent calls without progress after which the loop is stopped. |
| `hermes.checkpoints.enabled` | `boolean`, `null` | |  | The Hermes setting that enables checkpoints, or null to leave it alone. |
| `hermes.checkpoints.max_snapshots` | `integer`, `null` | | `1` | The Hermes setting for the most snapshots kept, or null to leave it alone. |
| `hermes.plugins.hook_callback_timeout` | `integer`, `null` | | `0`, `600` | The Hermes setting for the plugin hook callback timeout in seconds, or null to leave it alone. |
| `hermes.lsp.wait_timeout` | `number`, `null` | | `0` | The Hermes setting for the language server wait timeout in seconds, or null to leave it alone. |
| `hermes.terminal.backend` | `string`, `null` | | `"local"`, `"docker"`, `null` | The Hermes terminal backend, or null to leave it alone. |
| `hermes.terminal.docker_volumes` | `array`, `null` | |  | The Hermes setting for the volumes mounted in the Docker backend, or null to leave it alone. |
| `hermes.compression.enabled` | `boolean`, `null` | `true` | | Whether context compression is active. |
| `hermes.compression.tail_mode` | `string`, `null` | `"lean"` | `"lean"`, `"legacy"`, `null` | The shape of the tail that is kept when compressing. |
| `hermes.compression.threshold` | `number`, `null` | `null` | `0.01`, `1` | The share of the context that triggers compression, or null for the Hermes value. |
| `hermes.skills.external_dirs` | `array`, `null` | `null` | | The skill folders that are read in read-only mode, or null to push nothing. |
| `hermes.skills.create_dir` | `chemin_ou_null` | `null` | | The folder where new skills are created, or null to push nothing. |
| `hermes.orchestrateur.agent.disabled_toolsets` | `array` | |  | The toolsets that are disabled for the orchestrator. |
| `hermes.orchestrateur.tools.tool_search.defer` | `array` | |  | The core tools that are loaded on demand by the tool search bridge. The list replaces the curated Hermes list. |
| `hermes.orchestrateur.delegation.backend` | `string`, `null` | |  | The delegation backend of the orchestrator, or null to leave it alone. |
| `hermes.cartes.goal_mode` | `boolean` | |  | Whether cards run in goal mode. |
| `hermes.cartes.goal_max_turns` | `integer` | | `1` | The most turns of a card in goal mode. |
| `hermes.cartes.max_runtime` | `duree_ou_null` | |  | The longest run time of a card, or null for no limit. |
| `hermes.cartes.battement_max` | `duree` | |  | The longest allowed gap between two heartbeats of a card. |
| `hermes.cartes.point_etape` | `ratio` | |  | The share of a run at which a progress checkpoint is requested. |
| `hermes.environnement.HERMES_KANBAN_CLAIM_TTL_SECONDS` | `integer`, `null` | | `1` | The Hermes environment variable for the lifetime of a kanban claim, in seconds, or null to leave it alone. |
| `hermes.constats.pieces_jointes_max_octets` | `integer` | | `1` | The largest size of an attached file, in bytes. |
| `hermes.constats.juge_fenetre_caracteres` | `integer` | | `1` | The size, in characters, of the window that the judge reads. |
| `hermes.constats.goal_gate_relances` | `integer` | | `0` | The number of retries of the goal gate. |
| `hermes.constats.goal_gate_delai_s` | `integer` | | `1` | The delay of the goal gate, in seconds. |
| `hermes.constats.orphan_end_grace_s` | `integer`, `null` | | `0` | The grace period at the end of an orphaned run, in seconds, or null to leave it alone. |
| `hermes.constats.boucle_blocage` | `integer`, `null` | `2` | `1` | The number of blocks of a card that raises a block loop detection, a Hermes finding that is never pushed. |
| `portes.cloture` | `array` | |  | The closing tools judged by the pattern: a card of the pattern is not closed without the artifact of its step. |
| `portes.assignation` | `array` | |  | The tools that assign a card, judged by the guard: card creation (assignee), review requests (reviewer, or the previous reviewer) and change requests (the executor of the review). |
| `portes.commandes` | `array` | |  | The command tools judged in a board worker session: no command may close, block, reassign or write the board there, or reach the board API. |
| `portes.fichiers` | `array` | |  | The file-writing tools judged against the declared writer of a registry. |
| `portes.navigateur` | `array` | |  | The browser tools whose arguments are judged in a worker session by the HTTP path alone. |
| `portes.lectures` | `array` | |  | The reading tools judged on their path in a worker session: refused if the path names the lock folder of the backbone, where its token sleeps, or a folder that contains it. |
| `portes.tableau.marqueurs` | `array` | |  | The texts that name the board database: a command or worker code that contains one is refused. |
| `portes.tableau.distance_verbe` | `integer` | | `1`, `8` | The number of words read after the board command name to look for an action that writes the board. |
| `portes.tableau.api.chemins` | `array` | |  | The paths of the board API, searched in the decoded text (percent escapes, slashes, case, doubled bars). |
| `portes.tableau.api.marqueurs` | `array` | |  | The texts that designate the survey or the token of the backbone: a command or worker code that contains one is refused. |
| `portes.tableau.api.releve` | `boolean` | |  | Whether to read, at each judgement, the backbone surveys to refuse its port and token. The token is recognised by its published fingerprint and the token file is never read. |
| `portes.tableau.api.clients` | `array` | |  | The network clients: in a worker, a client whose target keeps a part computed at run time is refused, except a read request to a host written outside the code. |
| `portes.tableau.scripts.lire` | `boolean` | |  | Whether to read the scripts that are launched. When false, the gate judges only the text of the command. |
| `portes.tableau.scripts.octets_max` | `integer` | | `1` | The size beyond which a launched script is refused because it cannot be read. |
| `portes.tableau.scripts.profondeur_max` | `integer` | | `1`, `8` | The most nested scripts that are read (a script that launches another). |
| `portes.tableau.scripts.fichiers_max` | `integer` | | `1` | The most files read for a task launcher that collects them itself, such as a test runner. Beyond it the launch is refused. |
| `portes.tableau.scripts.extensions` | `array` | |  | The extensions of a script named in code. A file that starts with a shebang is also one. |
| `portes.carte.inscrire` | `boolean` | |  | Whether, at each refusal, the gate writes on the card the gate that holds it and what is missing. |
| `portes.carte.auteur` | `nom_court` | |  | The author of the comment that the gate writes. |
| `portes.carte.lignes_max` | `integer` | | `1`, `200` | The most missing items written on the card. The blocking message carries all of them. |
| `observateur.stale_max` | `integer` | | `1` | The number of consecutive stale runs a card may end. Beyond it the observer blocks the card and files a problem sheet. |
| `observateur.redacteur` | `nom_hermes` | |  | The profile in whose name the observer writes to the problem registry. It must be the declared writer of the registry. |
| `observateur.registre_problemes` | `chemin_ou_null` | |  | The problem registry that receives the sheets, or null for the default file inside the Empire folder. |
| `observateur.delai_commande_s` | `number` | | `1` | The longest wait for a Hermes command, in seconds. |
| `observateur.etat` | `chemin_ou_null` | |  | The folder of the observer state (task event cursors, actions done per card, locks), or null for a state folder outside the vault. |
| `observateur.fille.max_runtime_s` | `integer` | | `1` | The longest run time of a child card, in seconds, when the parent has none. |
| `observateur.fille.max_retries` | `integer` | | `1` | The number of consecutive failures before Hermes blocks a child card, when the parent has no retry limit. A value of 1 blocks it at the first failure. |
| `irreversible.classes` | `array` | |  | The table of action classes of the module: native Hermes tools. A tool that no class names is not judged. |
| `irreversible.classes_instance` | `array`, `null` | |  | The classes specific to the instance (tools of its plugins). A class with the same name as a module class replaces it. When null, the instance table is unknown. |
| `irreversible.marqueur_go` | `string` | | `^\S*\{classe\}\S*$` | The marker that the reason of a blocked card carries to ask for the go-ahead of a class. The class placeholder is replaced by the class name. |
| `irreversible.validite_go` | `duree_ou_null` | |  | How long a per-card go-ahead stays valid after the card is unblocked, or null while the card is not blocked again. |
| `irreversible.outils_ecriture` | `array` | |  | The tools that can write a file: none of them writes into the authorisation folder of the guard, whatever the go-ahead. |
| `irreversible.zone_ecriture` | `array` | |  | The allowed zone of the orchestrator profile: file writes and patches pass only under one of these folders. |
| `irreversible.verrou_plafonds` | `chemin_ou_null` | |  | The lock file of the ceiling count, or null for a file in the state folder. |
| `irreversible.outils_surs` | `array` | |  | The tools (names or fnmatch patterns) that pass when the instance table is unknown. |
| `irreversible.lanceurs` | `array` | |  | The tools that launch code: a call whose arguments name a script of a guarded class is judged as that class. |
| `irreversible.autorisation_hors_agents` | `boolean` | |  | When true, an irreversible-action authorisation counts only if its file is an ordinary file, not a link, and its owner is not the user of the agents. |
| `irreversible.genres_du_monarque` | `array` | |  | The kinds of block that no agent lifts: a card blocked with one of these kinds cannot be unblocked or moved by an agent. |
| `depot.mode` | `string` | | `"ensemble"`, `"distribution"` | The repository mode: all in one repository for the whole installation, or one repository per profile. |
| `depot.git_dir` | `chemin` | |  | In the single-repository mode, the git directory of the repository, outside the Hermes root and outside every synchronised folder. Ignored in the other mode. |
| `depot.branche` | `string` | | `^(?!-)[A-Za-z0-9._/-]+$` | The branch of the first commit. |
| `depot.permis` | `array` | |  | What the repository keeps from each profile (an allow list). Everything else is ignored by construction. |
| `depot.exclus` | `array` | |  | The gitignore patterns added at the end of the rules, such as a nested repository to leave out. |
| `depot.gitleaks` | `commande` | |  | The gitleaks program that scans each commit and each push. |
| `depot.delai_s` | `integer` | | `1` | The longest time a git or gitleaks command may take, in seconds. |
| `depot.releve.fichiers` | `array` | |  | The names of the files that are surveyed, at the root of each profile and everywhere in the repository. |
| `depot.releve.cles` | `array` | |  | The names of the keys whose value is a secret. |
| `depot.releve.suffixes` | `array` | |  | The endings of the key names whose value is a secret. |
| `depot.releve.exceptions` | `array` | |  | The key paths (fnmatch patterns) judged free of secrets despite their name. |
| `depot.releve.references` | `array` | |  | The variable to set for a known key when Hermes already reads it under that name. Otherwise the name is derived from the key path. |
| `depot.sensibles.secret` | `array` | |  | The secret stores. |
| `depot.sensibles.base` | `array` | |  | The databases and their companion files. |
| `depot.sensibles.journal` | `array` | |  | The journals. |
| `depot.sensibles.session` | `array` | |  | The sessions and the data born from conversations. |
| `depot.sensibles.memoire` | `array` | |  | The memory of the profiles. |
| `releve.dossier` | `string` | | `\S.*` | The folder of the handovers, with one subfolder per profile (plan, surveys, timed journal, backup, git return point). It lies outside the Hermes root and every synchronised folder. |
| `releve.suivis` | `array` | |  | What the git return point tracks in the profile folder (relative paths, a folder ends with a slash). |
| `releve.reecrits_par_hermes` | `array` | |  | The patterns (fnmatch, relative to the profile folder) of the files that Hermes rewrites by itself: they are left out of the byte-for-byte comparison of a rollback. |
| `releve.secrets_non_lus` | `array` | |  | The patterns of the secret files and folders of a profile, with case folded. They are never read: their fingerprint is only size and date. |
| `releve.delai_commande_s` | `number` | | `1` | The longest time a Hermes or git command launched by the handover may take, in seconds. |
| `releve.verrou_routines_s` | `number` | | `0` | The longest wait for the lock of the Hermes routines at rollback, in seconds. |
| `dependances.plugins` | `array` | |  | The plugins to check, by their name in the enabled plugins or the memory provider. An empty list means every retained plugin of each home. |
| `dependances.sources` | `object` | |  | For each plugin name, the root of the code that a shim plugin puts on the import path: the checker follows its imports there. |
| `dependances.fournisseurs` | `object` | |  | For each home (the root or a profile name), the expected memory provider: an eviction by Hermes empties it. |
| `dependances.strict` | `boolean` | |  | When true, a single warning is enough to refuse (exit code 1). |
| `dependances.catalogue.copies` | `chemin_ou_null` | |  | A new folder, outside the Hermes root, where each plugin is copied before git runs, or null for a new temporary folder. |
| `dependances.catalogue.correctifs` | `chemin_ou_null` | |  | A new folder, outside the Hermes root, where one patch file per plugin is written, or null for no patch. |
| `dependances.catalogue.delai_git_s` | `integer` | | `1` | The time limit of each git command on a copy, in seconds. |
| `dependances.essai.python` | `chemin_ou_null` | |  | The interpreter that runs the trial and imports the code, or null for the one of the selected generation. |
| `dependances.essai.cache` | `chemin_ou_null` | |  | A reusable uv cache outside the Hermes root, or null for a new cache in the output folder. |
| `dependances.essai.delai_uv_s` | `integer` | | `1` | The time limit of the dependency lock resolution, in seconds. |
| `adverse.tours` | `integer` | | `1`, `10` | The number of rounds of an adversarial review. |
| `adverse.motifs` | `array` | |  | The reasons that call for an adversarial review. |
| `carnet.dossier` | `chemin_ou_null` | `null` | | The folder of the work notebooks, or null for a `Carnets` folder inside the Empire folder. |
| `carnet.marque_hypothese` | `texte` | `"Hypothèse :"` | | The mark that flags a reported fact in the resume sheet. |
| `carnet.origines` | `array` | `["autre_dossier", "memoire", "compte_rendu", "tiers"]` | | The origins permitted for a reported fact. |
| `carnet.tete_max` | `integer` | `2000` | `1` | The largest size of the head of the resume sheet, in characters. |
| `carnet.flux` | `boolean` | `true` | | Whether notebook events are written to the flux. |
| `carnet.rappel_max` | `integer` | `2000` | `200` | The largest number of characters of the reminder after compaction. |
| `carnet.fumee_delai_s` | `integer` | `60` | `1` | The time limit of the notebook smoke test, in seconds. |
| `effet.recette` | `chemin_ou_null` | `null` | | The acceptance registry that the briefing counts (absolute, or relative to the Empire folder), or null when not set. |
| `effet.statuts_verifies` | `array` | `["au vert"]` | `1` | The status prefixes that count a registry line as verified. |
| `effet.burnup_points` | `integer` | `7` | `1` | The number of days in the burn-up chart of the briefing. |
| `effet.brassage.activite_min` | `integer` | `20` | `1` | The number of actions of activity from which churn is judged. |
| `effet.brassage.effet_max` | `integer` | `0` | `0` | The most verified items allowed in a churn case: a lot of activity with almost no effect. |
| `effet.campagne.debut` | `string` | | `^\d{4}-\d{2}-\d{2}$` | The start date of the campaign, as a quoted year-month-day string. |
| `effet.campagne.echeance` | `string` | | `^\d{4}-\d{2}-\d{2}$` | The end date of the campaign, as a quoted year-month-day string, after the start. |
| `effet.fiches` | `chemin_ou_null` | `null` | | The folder of the planned exception sheets, outside the Hermes root, or null for a `fiches` folder in the state folder. |
| `tracabilite.recette` | `chemin_ou_null` | `null` | | The acceptance registry whose identifiers are traced, or null for a named refusal. |
| `tracabilite.boards` | `array`, `null` | `null` | `1` | The boards whose cards are traced, or null for the campaign board. |
| `tracabilite.statuts_ignores` | `array` | `["archived"]` | | The card statuses that are not judged. |
| `tracabilite.tests` | `array` | `[]` | | The globs of the test files that cover a requirement. An empty list means every requirement has no test. |
| `tracabilite.explications` | `chemin_ou_null` | `null` | | The file of the explained gaps, or null when nothing is explained. |
| `tracabilite.rejeu.tenu` | `chemin_ou_null` | `null` | | The single kept journal, which can be replayed, or null for a named refusal. |
| `tracabilite.revue.archive` | `chemin_ou_null` | `null` | | The folder of the archived intention reviews, or null for a `revues-intention` folder inside the Empire folder. |
| `tracabilite.revue.taille_max` | `integer` | `200000` | `1` | The largest size of the package of an intention review, in bytes. |
| `tracabilite.revue.questions` | `array` | `["Construit-on toujours ce qui a été demandé ?", "Que manque-t-il ?", "Qu'y a-t-il en trop ?"]` | `1` | The questions of the cold intention review. |
| `evaluateur.usage.types` | `array` | `[{"type": "carte", "avec_carte": true}]` | | The rules that give the task type of a model call. The first rule that holds wins. |
| `evaluateur.usage.type_defaut` | `string` | `"autres"` | `^[a-z0-9][a-z0-9_-]{0,39}$` | The type of a call that no rule takes. |
| `evaluateur.usage.jours_min` | `number` | `7` | `0` | The shortest duration of a real-usage measurement, in days. |
| `evaluateur.usage.costtrack` | `chemin_ou_null` | `null` | | The cost journal of the instance, used to cross-check the usage, or null for no cross-check. |
| `evaluateur.usage.ecart_max` | `number` | `0.1` | `0` | The relative gap allowed between the measured usage and the cost journal. |
| `evaluateur.rapports` | `chemin_ou_null` | `null` | | The folder of the evaluator reports, or null for an `Evaluateur` folder inside the Empire folder. |
| `evaluateur.index.poids_par` | `string` | `"jetons"` | `"appels"`, `"jetons"`, `"cout"` | What weights the index by usage. |
| `evaluateur.index.signaux` | `object` | `{}` | | For each task type, the index signals that score it. |
| `evaluateur.index.signaux_defaut` | `array` | `["artificial_analysis_intelligence_index"]` | `1` | The signals of a task type that the signals table does not name. |
| `evaluateur.recommandation.marge_note` | `number` | `5` | `0` | The score margin below which a cheaper model is recommended. |
| `gardes.flux` | `boolean` | `true` | | Whether to write a flux event at each refusal of the guards. |
| `gardes.delai_s` | `number` | `5` | `0.001`, `25` | The time limit of a card read or a flux write, in seconds, after which the guard fails. |
| `gardes.fin_sans_action.hors_actions` | `array` | `["kanban_complete", "kanban_request_review", "kanban_block", "kanban_heartbeat", "kanban_comment"]` | | The tool patterns that do not count as an action. |
| `gardes.carte_finie.etats` | `array` | `["done", "archived"]` | `1` | The states of a finished card. |
| `gardes.carte_finie.outils` | `array` | `["kanban_complete", "kanban_block", "kanban_request_review", "kanban_request_changes", "kanban_schedule", "kanban_unblock", "kanban_heartbeat", "kanban_attach", "kanban_attach_url", "kanban_link"]` | | The tools refused on a finished card. |
| `gardes.carte_finie.verbes` | `array` | `["complete", "block", "unblock", "schedule", "request-review", "request-changes", "reopen-review", "edit", "assign", "reassign", "promote", "claim", "heartbeat", "link"]` | | The verbs refused on a finished card. |
| `gardes.blocage.natures` | `array` | `["dependency", "needs_input", "capability", "transient"]` | `1` | The accepted block natures, among the four of Hermes. |
| `gardes.avant_p5.derniere_etape` | `integer` | `8` | `0`, `12` | The last step at which writing is refused. A value of 0 switches the guard off. |
| `gardes.skill_manage.permis` | `array`, `null` | `null` | | The profiles for which the skill management tool remains allowed, or null for the orchestrator alone. |
| `gardes.enumerations` | `array` | `[]` | | The status rules outside an enumeration: tool, when, field and values. |
| `gardes.carte_neuve.intention` | `array` | `["But", "État final", "Ce qu'on ne fait pas"]` | | The headings of the intention required in the body of a new card. |
| `gardes_forge.flux` | `boolean` | `true` | | Whether to write a flux event at each refusal of the forge guards. |
| `gardes_forge.delai_s` | `number` | `5` | `0.001`, `25` | The time limit of a flux write, in seconds, after which the guard fails. |
| `gardes_forge.general` | `string` | `"forge"` | `.*\S.*` | The forge general, a key of the generals table. |
| `gardes_forge.profils` | `array`, `null` | `null` | | The guarded profiles, or null for the general and its trial clone. |
| `gardes_forge.outils` | `array` | `["write_file", "patch"]` | | The write tools refused under the Hermes root. |
| `gardes_forge.exceptions` | `array` | `["kanban/workspaces", "kanban/boards/*/workspaces"]` | | The paths, relative to the Hermes root, where writing stays allowed, with a star standing for one path component. |
| `gardes_forge.sous_commandes` | `array` | `["config", "profile", "gateway", "cron", "skills", "plugins", "update", "setup"]` | `1` | The Hermes subcommands that write, set as denial patterns. |
| `gardes_forge.catastrophiques` | `array` | `["diskutil erase*", "diskutil secureerase*", "diskutil zerodisk*", "diskutil randomdisk*", "diskutil partitiondisk*", "diskutil apfs delete*", "diskutil apfs erase*", "csrutil disable*", "csrutil authenticated-root disable*", "spctl --master-disable*", "spctl --global-disable*", "fdesetup disable*", "nvram -c*", "tmutil delete *", "tmutil deletelocalsnapshots *", "tmutil disable*", "rm * /users", "rm * /users/", "rm * /users/[*]", "rm * /system", "rm * /system/", "rm * /system/[*]", "rm * /applications", "rm * /applications/", "rm * /applications/[*]", "rm * /library", "rm * /library/", "rm * /library/[*]", "rm * /private", "rm * /private/", "rm * /private/[*]"]` | | The catastrophic commands refused to the orchestrator, as denial patterns (fnmatch, case-insensitive). |
| `orion.complet` | `boolean` | `false` | | When false, the first snapshot format. When true, the complete second format, with routines, effect and project notes. |
| `orion.flux.jours` | `integer` | `1` | `1` | The number of days of the flux read by the snapshot, today included. |
| `orion.prix` | `chemin_ou_null` | `null` | | The model price table, or null for the table shipped with the module. |
| `orion.peremption_s.flux` | `integer`, `null` | `3600` | `1` | The age beyond which the flux source is stale, in seconds, or null for never. |
| `orion.peremption_s.tableau` | `integer`, `null` | `null` | `1` | The age beyond which the board source is stale, in seconds, or null for never. |
| `orion.peremption_s.couts` | `integer`, `null` | `7200` | `1` | The age beyond which the cost source is stale, in seconds, or null for never. |
| `orion.peremption_s.pulse` | `integer`, `null` | `172800` | `1` | The age beyond which the scheduler catalogue is stale, in seconds, or null for never. |
| `orion.peremption_s.armurerie` | `integer`, `null` | `172800` | `1` | The age beyond which the armoury catalogue is stale, in seconds, or null for never. |
| `orion.peremption_s.routines` | `integer`, `null` | `null` | `1` | The age beyond which the routines source is stale, in seconds, or null for never. |
| `orion.peremption_s.effet` | `integer`, `null` | `null` | `1` | The age beyond which the effect source is stale, in seconds, or null for never. |
| `orion.peremption_s.projets` | `integer`, `null` | `null` | `1` | The age beyond which the projects source is stale, in seconds, or null for never. |
| `orion.boards` | `array`, `null` | `null` | | The boards read by the snapshot, or null for the production boards. |
| `orion.tableau.titre_max` | `integer` | `120` | `1` | The longest title of a rendered card. |
| `orion.tableau.max_cartes` | `integer` | `200` | `1` | The largest number of cards rendered per board. |
| `orion.couts.fichier` | `chemin_ou_null` | `null` | | The cost file of the instance, or null for no cost source. |
| `orion.couts.champs` | `array`, `null` | `null` | | The keys read from the cost file, or null for every number. |
| `orion.catalogues.pulse` | `chemin_ou_null` | `null` | | The scheduler catalogue, or null for the default file inside the Empire folder. |
| `orion.catalogues.armurerie` | `chemin_ou_null` | `null` | | The armoury catalogue, or null for the default file inside the Empire folder. |
| `orion.projets.dossier` | `chemin_ou_null` | `null` | | The folder of the project notes, or null for the default folder inside the Empire folder. |
| `orion.demande.board` | `string`, `null` | `null` | `^[a-z0-9][a-z0-9_-]{0,63}$` | The board of a request to the kanban, or null for the first production board. |
| `orion.demande.titre_max` | `integer` | `200` | `1` | The longest title of a request. |
| `orion.demande.corps_max` | `integer` | `4000` | `1` | The longest body of a request. |
| `orion.demande.souhaits_max` | `integer` | `20` | `1` | The largest number of wishes attached to a request. |
| `orion.page.largeur_min` | `integer` | `300` | `1` | The smallest width of a page column, in pixels. |
| `orion.page.colonnes_max` | `integer` | `4` | `1` | The largest number of page columns. |
| `orion.page.perimee_apres_s` | `integer` | `900` | `1` | The age beyond which an ok source is shown as stale, in seconds. |
| `orion.page.rafraichir_s` | `integer` | `60` | `1` | The period at which the snapshot is read again, in seconds. |
| `citations.registres` | `array` | `[]` | | The path patterns (fnmatch, absolute, tilde allowed) of the fact registries that are rechecked by the citation check after a file write or patch. An empty list switches the rule off. |

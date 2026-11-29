# Command reference

Every command and subcommand of `empire`, generated from the argument parser of the harness. Each row gives the command, its options and positional arguments in declaration order, and a short description. A second name for the same command is shown on its row as an alias.

Most commands return an exit code: `0` when the check is accepted, `1` when it is refused, and `2` for a usage error such as a missing argument or an unreadable file. Four commands differ: `garde crochet-claude` returns `2` on a refusal, the only code that Claude Code reads as a block; `cartes p3` returns `0` "open", `1` "closed" and `3` "not judged below D2"; `creation creer` returns `3` for a failure during execution; `crise` returns `1` for missing writings and `2` for a refusal or a malformed argument (see [Architecture](../architecture.md)). `pulse couts --envoyer` exits like most commands, and records in its report the code of each card command it starts: `124` when the command runs past `commandes.delai_s` seconds, `127` when it cannot start. Most commands take `--config` to name the `empire.yaml` file to read, and `--json` to print the same report as JSON instead of short text.

The `crise` and `marechale` commands pass their arguments through to their own parsers, so their subcommands are listed after them.

| Command | Options | Description |
| --- | --- | --- |
| `empire config` | | Settings: check and show the `empire.yaml` file. |
| `empire config verifier` | `fichier`, `--json` | Validate a settings file, module defaults included. |
| `empire config montrer` | `cle`, `--fichier`, `--origine`, `--json` | Show the merged settings, or a single key. |
| `empire patron` | | The pattern: form checks and the skill. |
| `empire patron controle-etape` | `fichier`, `--etape`, `--json`, `--journal`, `--config` | Check the form of the output of a step. |
| `empire patron controle-carte` | `fichier`, `--facettes`, `--json`, `--journal`, `--config` | Check that the fog map is complete. |
| `empire patron generer-skill` | `dossier`, `--verifier`, `--json`, `--config` | Generate the pattern skill from its contracts file, or compare without writing. |
| `empire playbooks` | | Validate and instantiate playbooks. |
| `empire playbooks valider`, `empire playbooks valider-playbook` | `fichier`, `--json` | Check a playbook. |
| `empire playbooks instancier`, `empire playbooks instancier-playbook` | `fichier`, `--instance`, `--board`, `--param`, `--branche`, `--production`, `--bloquees`, `--executer`, `--json` | Print the plan of the card creation commands. Nothing runs unless execution is requested. |
| `empire playbooks index` | `--source`, `--sortie`, `--verifier` | Write the index skill of the playbooks, or check that it has not drifted. |
| `empire playbooks installer` | `--source`, `--vers`, `--executer`, `--json` | Copy the playbooks of the harness to the instance folder. Without the execute flag, only a plan is printed. |
| `empire registre`, `empire registres` | | Registries: anchored writes, a single declared writer, and problem sheets. |
| `empire registre lire` | `chemin`, `--json`, `--config` | Print the fingerprint, then the content, of a registry file. |
| `empire registre ecrire` | `chemin`, `--empreinte`, `--nouveau`, `--auteur`, `--depuis`, `--json`, `--config` | Anchored write: refused if the version has changed since it was read. |
| `empire registre verifier` | `chemins`, `--json`, `--config` | Check the header and the uniqueness of registries. |
| `empire registre controle-probleme` | `fiche`, `--id`, `--json`, `--config` | Refuse a closed problem sheet that breaks the closing rules. |
| `empire registre controle-lecons` | `registre`, `--json`, `--config` | Refuse a lesson that has no verdict or no proof, or that exceeds the cap of its mission. |
| `empire registre gabarit` | `nom` | Print a template for an entry or a sheet. |
| `empire flux` | | The event flux. |
| `empire flux ecrire` | `--evenement`, `--config`, `--json` | Write one event, given as JSON, through the single gate. |
| `empire flux verifier` | `fichiers`, `--config`, `--json` | Check the fields of flux files. |
| `empire flux kanban` | `--board`, `--db`, `--initialiser`, `--config`, `--json` | Report the state changes of board cards to the flux. |
| `empire flux couts-cron` | `--db`, `--prix`, `--config`, `--json` | Compute the cost of the scheduled-session runs found in a state database, read in read-only mode. |
| `empire garde` | `--config` | The guard of the explicit target: it judges writes to production. |
| `empire garde crochet-claude` | | The pre-tool hook for the coding assistant, which reads JSON on standard input. |
| `empire garde hermes` | `--a-blanc`, `--json`, `argv` | Judge a Hermes command, then run it. |
| `empire garde verifier-chemin` | `chemins`, `--json` | Report whether a write to the given paths would be allowed. |
| `empire garde verifier-bash` | `commande`, `--cwd`, `--json` | Report whether a shell command would be allowed. |
| `empire garde carte` | `board`, `assigne`, `--json` | Report whether a card of a board may go to a profile. |
| `empire garde autorisations` | `--json` | List the authorisations: valid, expired and rejected. |
| `empire garde etat` | `--sortie`, `--comparer`, `--detail`, `--json` | Record the state of the profiles in service, as fingerprints before and after an action. |
| `empire banc` | | The test bench: trap phrases and the layout of the library. |
| `empire banc verifier` | `chemins`, `--json` | Refuse a doctrine sheet that carries a trap phrase or a verdict marker. |
| `empire banc poser-piege` | `--arme`, `--synchro`, `--json` | Add a new trap phrase to a weapon. Its text is never displayed. |
| `empire banc agencement` | `--synchro`, `--json` | Check the layout of the library on disk. |
| `empire banc forme` | `racine`, `--arme`, `--json` | Check the form of a bench with a known verdict, from counts and fingerprints only. |
| `empire banc fuites` | `--cache`, `--depot`, `--dossier`, `--json` | Search git repositories and folders for the hidden part of the bench. |
| `empire banc plan` | `racine`, `--version`, `--profil`, `--travail`, `--arme`, `--json` | Print the plan of the trial cards, one per case. Nothing runs. |
| `empire banc rejouer` | `--visible`, `--cache`, `--arme`, `--cible`, `--candidate`, `--en-place`, `--verdicts`, `--archive`, `--json` | Replay a candidate doctrine version from the verdicts it obtained. |
| `empire banc orchestrateur` | | The test bench of the orchestrator, for classification. |
| `empire banc orchestrateur noter` | `--resultats`, `--essais`, `--json` | Score the sheets obtained, over several attempts. |
| `empire banc orchestrateur plan` | `--profil`, `--version`, `--travail`, `--essais`, `--json` | Print the plan of the trials, one per case and per attempt. Nothing runs. |
| `empire banc orchestrateur figer` | `--demande`, `--fiche`, `--source`, `--dossier`, `--json` | Freeze a past mission as a bench case in the instance. |
| `empire banc orchestrateur comparer` | `--avant`, `--apres`, `--json` | Report the regressions and gains between two reports. |
| `empire banc orchestrateur rejouer` | `--cible`, `--candidate`, `--en-place`, `--resultats`, `--archive`, `--json` | Replay a candidate doctrine version. |
| `empire banc ablation` | | Ablation: would removing a line cause an error? It works on a persona file. |
| `empire banc ablation variantes` | `--soul`, `--sortie` | Write one variant of the persona file for each permanent line. |
| `empire banc ablation juger` | `--base`, `--variantes`, `--json` | Judge the score reports of the variants. |
| `empire pulse` | | The scheduler inventory: every trigger of the instance. |
| `empire pulse recenser` | `--sortie`, `--base`, `--crontab`, `--config`, `--json`, `--explications` | Write the catalogue of triggers. |
| `empire pulse releve` | `--sortie`, `--config`, `--json`, `--explications` | Record an independent raw survey, read-only. |
| `empire pulse ecarts` | `--catalogue`, `--releve`, `--crontab`, `--sortie`, `--flux`, `--config`, `--json`, `--explications` | Compare the catalogue with the raw survey. |
| `empire pulse chiffrer` | `--depuis`, `--jusqu-a`, `--catalogue`, `--crontab`, `--prix`, `--sortie`, `--config`, `--json` | Trace and price each trigger within a time window, read-only. |
| `empire pulse couts` | `--depuis`, `--jusqu-a`, `--sortie`, `--flux`, `--cartes`, `--envoyer`, `--previsions`, `--retours`, `--maintenant`, `--config`, `--json` | Report the cost per general and its ceiling overruns, read-only. |
| `empire observateur` | | The end-of-card observer. |
| `empire observateur relire` | `--config`, `--board`, `--db`, `--initialiser`, `--json` | Catch up the closings and stale runs of the board, reading its events in read-only mode. |
| `empire irreversible` | | Irreversible action classes and who approves them. |
| `empire irreversible table` | `--config`, `--json` | Show the table of classes and its problems. |
| `empire irreversible juger` | `outil`, `--profil`, `--config`, `--json` | Judge a call without running anything. |
| `empire depot` | `--config` | The Hermes configuration under git. |
| `empire depot regles` | | Print the exclusion rules that are rendered. |
| `empire depot releve` | `--json` | List the plain-text secrets of the configuration files, per profile. |
| `empire depot preparer` | `--json` | Create the git folder, its rules and its hooks. |
| `empire depot controler` | `--json`, `--profil` | Show what the next commit would contain, and its refusals. |
| `empire depot commit` | `--json`, `-m`, `--message`, `--profil` | Scan, then commit. Any leak causes a refusal. |
| `empire depot envoyer` | `--json`, `distant`, `--branche` | Scan the history, then push. |
| `empire releve` | | The handover of an existing profile, a dry run by default. |
| `empire releve preparer` | `--source`, `profil`, `--config`, `--json`, `--executer`, `--releve`, `--interpreteur-routines`, `--dossier-routines`, `--essai` | Check the update and write the handover plan. |
| `empire releve appliquer` | `profil`, `--config`, `--json`, `--executer`, `--sans-redemarrage`, `--essai` | Check the conditions, set the return point, apply the update and resume (steps 1 to 4). |
| `empire releve defaire` | `profil`, `--config`, `--json`, `--executer`, `--sans-redemarrage`, `--essai` | Roll back (step 5), then compare byte for byte. |
| `empire releve cloturer` | `profil`, `--config`, `--json`, `--executer` | Delete the trial profile after the observation period (step 6). |
| `empire releve liste` | `profil`, `--config`, `--json` | Print the checklist of the handover. |
| `empire releve bloc` | `profils`, `--config`, `--json`, `--executer`, `--sans-redemarrage` | Run several prepared handovers in one block, in the order of the arguments. |
| `empire dependances` | | Dependencies of the Hermes plugins. |
| `empire dependances verifier` | `--config`, `--hermes`, `--plugin`, `--sources`, `--fournisseur`, `--strict`, `--json` | Check the plugin dependencies declared by the native route, read-only. |
| `empire dependances catalogue` | `--config`, `--hermes`, `--copies`, `--correctifs`, `--json` | Report the local changes of plugins installed from a repository, on a copy. |
| `empire dependances essayer` | `--config`, `--hermes`, `--candidat`, `--sortie`, `--cache`, `--python` | Run a dry resolution with candidate manifests. |
| `empire marechale` | `action` | The Marshal persona file: render, verify, skills. |
| `empire marechale rendre` | `--config`, `--sortie` | Render the persona file from the template and `empire.yaml`. |
| `empire marechale verifier` | `--config`, `--soul` | Judge a persona file under `empire.yaml`. |
| `empire marechale skills` | `--soul` | List the names of the skills index of a persona file. |
| `empire marechale profil` | `--config`, `--general`, `--source`, `--sortie` | Render the tokens of a profile. |
| `empire marechale contraintes` | `--config`, `--profil`, `--json` | Show the hard constraints of the persona files. |
| `empire cartes` | | Read closed cards and build card bodies. |
| `empire cartes verdicts-banc` | `--config`, `--db`, `--version`, `--sortie` | Print the verdicts of the closed bench cards of a version, in the format of the replay command. |
| `empire cartes aveugle-corps` | `--config`, `--demande`, `--version`, `--source`, `--graine`, `--corps`, `--correspondance` | Build the body of the blind-selection card and its mapping. |
| `empire cartes aveugle-departage` | `--config`, `--show`, `--correspondance` | Settle the blind selection on a closed card. |
| `empire cartes plaidoyer-corps` | `--config`, `--fiche`, `--corps` | Build the body of the counter-argument card. |
| `empire cartes continuation` | `--config`, `--fiche`, `--p3`, `--show` | Judge the decision to continue, on the signature read back. |
| `empire cartes historique-revues` | `--config`, `--db`, `--sortie`, `--revue` | Print the verdict of a closed review card, in the format of the sampling command. |
| `empire cartes p3` | `--config`, `--fiche`, `--maintenant` | Judge a decision sheet at the third gate: open, closed, or not judged. |
| `empire cartes squelette` | `--config`, `--generateur`, `--sortie` | Build the skeleton of a decision sheet from the raw outputs of its generators. |
| `empire cartes relier` | `--config`, `--fiche`, `--squelette`, `--sortie` | Link the skeleton to the sheet of the proposer, giving each finalist back to the generator of its option. |
| `empire creation` | | Create a new profile without a token, a dry run by default. |
| `empire creation creer` | `fiche`, `--config`, `--executer`, `--json` | Print the steps of a creation. The execute flag plays them. |
| `empire armurerie` | | The catalogue of the weapons of the instance, the gap with the baseline, and the additions. |
| `empire armurerie recenser` | `--config`, `--json`, `--sortie`, `--modeles` | Write the catalogue and, when enabled, its tab. |
| `empire armurerie ecarts` | `--config`, `--json`, `--catalogue`, `--base`, `--explications` | Compare a catalogue with the baseline inventory. |
| `empire armurerie controle-ajouts` | `--config`, `--json`, `--registre` | Judge each entry of the additions registry. |
| `empire armurerie audit` | `--config`, `--json`, `--avant`, `--apres`, `--registre` | Judge that each addition between two catalogues is traced. |
| `empire citations` | | The light route for sourced facts. |
| `empire citations verifier` | `registre`, `--racine`, `--config`, `--json` | Reread each citation word for word in its source, and refuse a fact that has no source. |
| `empire diagnostics` | | The domain-specific diagnosis of a written file. |
| `empire diagnostics verifier` | `fichier`, `--domaine`, `--avant`, `--racine`, `--sans-reseau`, `--config`, `--json` | Judge a written file and return only its new findings. |
| `empire adverse` | | The adversarial review of sensitive cards. |
| `empire adverse etat` | `--show`, `--config` | Show the state of the adversarial review. |
| `empire adverse dossier` | `--show`, `--config` | Show the file of the adversarial review. |
| `empire adverse consigne` | `--role`, `--config` | Print the instruction of a reviewer role. |
| `empire orion` | | The dashboard. |
| `empire orion instantane` | `--config`, `--sortie` | Write a snapshot of the instance. |
| `empire orion comparer` | `--config`, `--instantane` | Compare a snapshot with the current state. |
| `empire carnet` | | The work notebook: check, resume and anchored write. |
| `empire carnet controler` | `fichier`, `--base`, `--config` | Refuse a notebook that is not in the right form. |
| `empire carnet reprise` | `fichier`, `--config` | Print the resume sheet of an accepted notebook. |
| `empire carnet lire` | `fichier`, `--config` | Print the fingerprint, then the JSON. |
| `empire carnet ecrire` | `fichier`, `--depuis`, `--empreinte`, `--config` | Anchored write: refused if the version has changed since it was read. |
| `empire carnet gabarit` | | Print the notebook template. |
| `empire carnet fumee` | `fichier`, `--base`, `--config` | The smoke test of taking up a post. |
| `empire carnet rappel` | `fichier`, `--config` | Print the reminder to read again after a compaction. |
| `empire carnet recette` | | The acceptance registry of a campaign, as JSON. |
| `empire carnet recette bilan` | `fichier`, `--config` | Print the summary as JSON. The code is 0 if the end is held. |
| `empire carnet recette controler` | `fichier`, `--base`, `--controleur`, `--config` | Refuse a registry that is not in the right form. |
| `empire carnet recette proposer` | `fichier`, `id`, `--preuve`, `--par`, `--base`, `--config` | The executor proposes an item, with its proof. |
| `empire carnet recette valider` | `fichier`, `id`, `--par`, `--controleur`, `--config` | The Controller marks the proposed item as held. |
| `empire crise` | `--config`, `action` | Crisis mode and its writings. |
| `empire crise etat` | `--personnelle`, `--exercice` | Show the crisis state. |
| `empire crise echeances` | `regime`, `depart` | Compute the deadlines of a regime from a start time. |
| `empire crise main-courante` | `--debut`, `--fin`, `--exercice`, `--personnelle` | Print the running log between two times. |
| `empire crise verifier` | `dossier` | Check the writings of a crisis folder. |
| `empire crise declarer` | `mode`, `--auteur`, `--chef`, `--objectif`, `--declencheur`, `--scenario`, `--suppleant`, `--depart`, `--exercice`, `--personnelle` | Declare a crisis mode. |
| `empire crise redescendre` | `mode`, `--auteur`, `--raison`, `--critere`, `--accord`, `--exercice`, `--personnelle` | Step down from a crisis mode. |
| `empire crise attente` | | Pending decisions. |
| `empire crise attente poser` | `--exercice`, `identifiant`, `--decision`, `--reversibilite`, `--delai-dommage`, `--demi-vie`, `--heure-limite`, `--auteur` | Record a pending decision. |
| `empire crise attente decider` | `--exercice`, `identifiant`, `--auteur` | Decide a pending decision. |
| `empire crise attente classer` | `--exercice` | Classify the pending decisions. |
| `empire crise previens` | | Heads-up notes. |
| `empire crise previens poser` | `--exercice`, `identifiant`, `--condition`, `--decision`, `--auteur` | Record a heads-up note. |
| `empire crise previens clore` | `--exercice`, `identifiant`, `--auteur`, `--raison` | Close a heads-up note. |
| `empire crise previens liste` | `--exercice` | List the open heads-up notes. |
| `empire crise previens revoir` | `--exercice`, `numero`, `identifiants`, `--auteur` | Review heads-up notes. |
| `empire crise logistique` | | Logistics during a crisis. |
| `empire crise logistique noter` | `--exercice`, `quoi`, `--qui` | Note a logistics item. |
| `empire crise logistique bilan` | `--exercice`, `--qui` | Print the logistics summary. |
| `empire crise router` | `--exercice`, `--niveau`, `--crise`, `--previens` | Route an alert. |
| `empire crise silence` | `--exercice` | Show the silence state. |
| `empire crise periode` | | Periods of a crisis. |
| `empire crise periode ouvrir` | `--exercice`, `--tempo`, `--duree`, `--personnelle` | Open a period. |
| `empire crise periode clore` | `--exercice`, `numero`, `--pieces`, `--personnelle` | Close a period. |
| `empire crise horizon` | | The anticipation role. |
| `empire crise horizon designer` | `--exercice`, `qui`, `--auteur` | Designate who anticipates. |
| `empire crise horizon suites` | `--exercice`, `numero`, `--auteur`, `--pieces` | Record the follow-ups of a period. |
| `empire enlisement` | | The bog-down handling that acts. |
| `empire enlisement garde-fous` | `--config`, `--json` | Report the native guard rails and the compaction setting of each executing profile. |
| `empire evaluateur` | | Real usage and the evaluation of a model output. |
| `empire evaluateur usage` | `--debut`, `--fin`, `--ecrire`, `--config`, `--json` | Report the real usage of a window. |
| `empire evaluateur sorties` | `--avant`, `--apres`, `--config`, `--json` | Report the models that a new index adds. |
| `empire evaluateur evaluer` | `--sortie`, `--usage`, `--index`, `--banc`, `--ecrire`, `--config`, `--json` | Evaluate a model output, as a recommendation only. |
| `empire routines` | | The routines of the orchestrator. |
| `empire routines effet` | | The briefing by effect. |
| `empire routines effet noter` | `sorte`, `statut`, `--carte`, `--config` | Record a verdict or a defect in the flux. |
| `empire routines effet prevoir` | `--config`, `--json` | Write the exception sheets for the overruns that are forecast. |
| `empire socle` | | The dated green baseline, per milestone. |
| `empire socle rapport` | `--jalon`, `--controles`, `--acquis`, `--config` | Write the dated report of the baseline of a milestone. |
| `empire socle etat` | `--jalon`, `--config`, `--json` | Print the latest report and the judgement of the closing. |
| `empire tracabilite` | | Gaps, journal replay and the cold review package. |
| `empire tracabilite ecarts` | `--config`, `--json` | Report cards that have no requirement and requirements that have no test. |
| `empire tracabilite rejeu` | `--config`, `--json` | Compare the kept state with the recomputed state. |
| `empire tracabilite tenir` | `--config` | Write the computed state to the kept state file. |
| `empire tracabilite revue` | | The package of an intention review. |
| `empire tracabilite revue assembler` | `--config`, `--jalon`, `--piece`, `--json` | Assemble the package. |
| `empire tracabilite revue verifier` | `--config`, `dossier` | Check a package. |
| `empire tracabilite revue joindre` | `--config`, `dossier`, `reponse` | Attach the answer to the package. |
| `empire organisation` | | The organisation and its rendering. |
| `empire organisation envergure` | `--config` | List the direct reports of each chief. |
| `empire organisation recruter` | `--config`, `--profil`, `--chef` | Judge the recruitment of a new general. |
| `empire organisation regle` | `--config` | Print the proposals of the Marshal rule, as JSON. |
| `empire organisation skills` | `--config` | List the skill keys. |
| `empire organisation ledger` | `--config`, `--ledger`, `--maintenant` | Read back a copy of the curator ledger. |
| `empire organisation taille` | `--config`, `--racine` | Report the size of files and functions. |
| `empire arrets` | | The stop stack: settings that block each other. |
| `empire arrets verifier` | `--config` | Report one conflict per line. The code is 1 if there is any. |
| `empire generaux` | | Controls of the generals: persona, tools, exchanges, scripts. |
| `empire generaux soul` | `--profil`, `--config`, `--json` | Report the persona file of each profile. |
| `empire generaux outils` | `--releve`, `--correspondance`, `--profil`, `--config`, `--json` | Report the active tools of each profile. |
| `empire generaux echanges` | `--flux`, `--kanban`, `--registre`, `--delai-s`, `--config`, `--json` | Report the exchanges between generals and their traces. |
| `empire generaux scripts` | `--crontab`, `--racine`, `--explications`, `--config`, `--json` | Search for direct writes to a bot. |

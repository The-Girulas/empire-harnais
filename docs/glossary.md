# Glossary

The code, its commands, its messages and its module notes use French names. These English pages use English terms. Each row gives the name in the code, the term these pages use, and what it means. Back to the [documentation index](index.md).

## The team

| In the code | In these pages | Meaning |
| --- | --- | --- |
| Empire | the Empire | The team that one installation runs: you, the Marshal, the generals and the controller. |
| `monarque`, `principal` | the principal | The human the Empire serves. You accept each delivery (gate P8) and give the go for irreversible acts. Your name and title are settings. |
| Maréchale, `marechale`, profile `default` | the Marshal, the orchestrator | The orchestrator. It classifies, frames, assigns, follows, briefs, learns and recruits. It never produces the work of a domain. |
| Amadeus | Amadeus | The Marshal's name in the reference roster. Its routines are named `amadeus-*`. |
| général | general | An agent of one domain, on its own Hermes profile. |
| général de domaine, général d'appui | domain general, support general | A support general serves other generals. It exists only if several domain generals reuse it, through an interface by artefact, for a reason to separate it, off the critical path. |
| Contrôleur, `controleur` | the controller | A separate profile, on another model family than the generals. It judges read-only and closes gates P4 and P7. It never sees the author's reasoning, and it produces nothing. |
| soldat | soldier | A worker of the Operation level, for instance one of several working in parallel on isolated drafts. In a pre-mortem, each soldier answers without seeing the others. |
| échelon | echelon | Four echelons: the principal, the Marshal, the generals, the soldiers. No general answers to two chiefs. |
| chef | chief | The superior of a general (`generaux.<profile>.chef`). By default, the orchestrator. |
| envergure | span | The direct reports of one chief: 7 at most by default (`organisation.envergure_max`). Beyond, an intermediate echelon. |
| règle de la Maréchale | the Marshal's rule | A domain coordinated by hand twice, with no general or playbook, calls for a general if it comes back with its own tools, otherwise for a playbook (`organisation.marechale_seuil`, 2 by default). |

## Recruitment and relief

| In the code | In these pages | Meaning |
| --- | --- | --- |
| recrutement, `recrutement-general` | recruitment, the recruitment playbook | The template applied to the creation of an agent, as a playbook of cards from classification to closure. |
| recrue | recruit | The profile being recruited, new or existing. |
| fiche de poste | job sheet | Eight sections: mission, expected results and what is out of scope, authority, interfaces, means, tolerances and review intensity, the rhythm of its current estimate, Hard Constraints. The exam threshold is fixed in it before any exam. |
| Contraintes Dures | Hard Constraints | The rules copied word for word from the orchestrator's SOUL into each job sheet and each general's SOUL. |
| dossier de recrutement | recruitment file | The SOUL, the arm sheet, the controller's grid, the liaison sheet and the creation commands, reviewed by the controller at gate P4. |
| arme, fiche d'arme | arm, arm sheet | A general's domain, and the skill that says what each of the 12 steps means in that domain: sources, tools, artefacts, what testing means, typical risks, the danger zone. |
| fiche de liaison | liaison sheet | What a general provides, how to call on it, what to expect from it. |
| examen d'entrée | entrance exam | Ten cases drawn from the arm's bench, three of them traps, and three protocol trials. The controller prepares it, runs it and scores it. |
| nomination | appointment | Gate P8 of a recruitment: only the principal appoints a new agent that receives access. |
| période d'essai | probation | A new general starts under reinforced control, comes down after five accepted batches in a row, and goes back up at the first gap. |
| fiche de création | creation sheet | The closed-form YAML sheet that `empire creation creer` reads: a recruit or a trial clone. |
| profil en service | profile in service | A profile that serves the principal (`garde.profils_en_service`). The guard refuses writes to it. |
| profil d'essai, clone d'essai | trial profile, trial clone | A copy named `<name>-essai` (`profils.suffixe_essai`), where an upgrade is tried before it touches the profile in service. |
| profil garé | parked profile | A profile marked `gateway.parked`. No production card may be assigned to it. |
| relève | relief | The in-place upgrade of a profile in service, in six steps, dry by default. |
| point de retour, retour arrière | rollback point, rollback | Step 2 of a relief records the state before; step 5 puts the tracked files back, byte for byte. |
| `releve.yaml` | relief manifest | The prepared upgrade of one profile: its conditions, its files, its settings and its routines. |
| à blanc, `--executer` | dry run, `--executer` | Most commands that act only say what they would do. `--executer` makes them act. |

## Work and the template

| In the code | In these pages | Meaning |
| --- | --- | --- |
| Tableau | the board | The Hermes Kanban board. The Bot Chat is for talking, the board for working: what is not on the board did not happen. |
| carte, carte racine, carte fille | card, root card, child card | A unit of work on the board. The root card carries the classification; child cards carry the parts. |
| carte émergente | emergent card | A card created during the work, outside the playbook's skeleton, such as each case of an entrance exam. |
| patron | the template | One pattern for all work: 12 steps in 5 movements, 10 gates, 5 continuous activities. |
| `contrats.yaml` | the contract file | The single source of the 12 step contracts, the 10 gates, the 4 levels and the toolbox. The `patron` skill is generated from it. |
| mouvement | movement | Comprendre (understand), Décider (decide), Organiser (organize), Conduire (conduct), Conclure (conclude). |
| étape | step | 1 Classer (classify), 2 Cadrer (frame), 3 Inventorier (inventory), 4 Reconnaître (reconnoitre), 5 Arbitrer (arbitrate), 6 Choisir (choose), 7 Planifier (plan), 8 Préparer (prepare), 9 Exécuter (execute), 10 Vérifier (verify), 11 Livrer (deliver), 12 Clore (close). |
| sortie d'étape, gabarit | step output, output template | What a step returns, written from its template under `skills/patron/templates/` and checked by `empire patron controle-etape`. |
| niveau | level | How much of the template a piece of work plays: Éclair (flash), Quête (quest), Opération (operation), Campagne (campaign). |
| fiche de classement | classification sheet | The output of step 1: level, terrain, owner, irreversible acts, tolerances, review intensity, deadline. |
| carte du brouillard | fog map | The output of step 4. Its completeness check runs at gates P2 and P4. |
| registre des manques | gaps register | The output of step 5: each gap is obtained, asked of someone named, or an accepted risk. |
| tolérances | tolerances | Delay, appetite, scope, quality and risk. Each agent decides alone within them and escalates only what will break them. |
| estimation courante | current estimate | The state each executor keeps up to date; the orchestrator reads it at fixed times without asking again. |
| passation | handover | What a card returns so that someone else can take it over without rereading it. |
| « impossible, voici pourquoi » | "impossible, here is why" | An output that carries a reason and a proof instead of bending a rule in silence. It costs no round. |
| playbook | playbook | A reusable plan of cards, validated by `empire playbooks valider` and instantiated by `empire playbooks instancier`. |
| instance | instance | One installation's own values: its settings file, its profiles, its names. |

## Gates

| In the code | In these pages | Meaning |
| --- | --- | --- |
| porte | gate | A condition that must hold before work moves on, held by code. |
| P0 Aiguillage, P1 Mission comprise, P2 Besoins arbitrés, P3 Option retenue, P4 Plan vérifié | P0 Routing, P1 Mission understood, P2 Needs arbitrated, P3 Option chosen, P4 Plan verified | The gates of steps 1, 2, 5, 6 and 7. |
| P5 Prêt, P6 Preuve, P7 Revue, P8 Acceptation, P9 Clôture | P5 Ready, P6 Proof, P7 Review, P8 Acceptance, P9 Closure | The gates of steps 8 to 12. |
| gardien | keeper | Who closes a gate. The controller keeps P4 and P7; the principal keeps P8. |
| barreau: consigne, juge, crochet, second avis, monarque | rung: instruction, judge, hook, second opinion, principal | The enforcement ladder, weakest first. Each gate from P1 to P9 holds at least at the hook rung. |
| tour | round | One pass of a feedback loop at a gate. The real round is recounted; past the bound, the card goes back to the orchestrator. |
| juge du goal mode | goal-mode judge | The judge of Hermes' goal mode. It counts for no gate, since it lets a closure through when it cannot be reached. |

## Control and review

| In the code | In these pages | Meaning |
| --- | --- | --- |
| intensité de contrôle | review intensity | From 0 to 3, read from the card's control header. Set at classification; the executor does not choose its own control. |
| zone dangereuse | danger zone | The side where an error costs most, which gets a larger share of review. |
| passage: normal, renforcé, réduit, arrêt | probation states: normal, reinforced, reduced, stopped | The state machine of each general's control. "Stopped" cannot be left. |
| paquet de revue | review packet | What the controller receives: the review, the card, the artefact, the proofs and the grid, nothing else. |
| verdict: `passe`, `ecarts`, `humain_requis` | verdict: pass, gaps, human required | The controller's verdict. Each finding is precise, provable, caused by this work and graded. |
| revue adverse, carte sensible | adversarial review, sensitive card | On a sensitive card, the controller objects, the executor answers, for a set number of rounds; the file goes to the principal for the go. |
| sélection à l'aveugle | blind selection | Two versions under neutral labels drawn from a seed, compared by a fixed order of criteria. |
| banc, partie cachée, phrase-piège | bench, hidden part, canary phrase | A set of cases with a known verdict. The hidden part never reaches whoever improves a doctrine; each hidden case carries a canary phrase. |
| fil-piège | tripwire | Refuses a doctrine file that carries a canary phrase of the bench. |
| palier D0 à D3, fiche de décision | decision tier, decision record | D0 and D1 stay with the general. D2 passes gate P3, whose record is fingerprinted before the result. D3 goes to the principal. |

## Safety

| In the code | In these pages | Meaning |
| --- | --- | --- |
| garde | the guard | One judge of writes and commands, behind a Claude Code hook, a `hermes` wrapper and a card check. |
| autorisation | authorization | A time-boxed YAML file that lifts some of the guard's refusals. The guarded agent cannot write one. |
| cible explicite, cible implicite | explicit target, implicit target | A `hermes` write must name its profile, and a card its board. An implicit target is refused, and no authorization lifts that. |
| irréversible, classe | irreversible gate, action class | A hook that blocks the tools of guarded classes until a go. |
| go, exception déclarée (`actions_sans_porte`) | go, declared exception | A go is an authorization or a card the principal unblocked. A declared exception lets one profile act alone, under its daily caps. |
| dépôt de configuration | configuration repository | The Hermes configuration under git, with no secret, its git folder outside the Hermes home. |
| crochet | hook | A Hermes plugin callback, such as `pre_tool_call`, that can block a tool call. |
| panne | failure | When a gate cannot judge, it refuses the guarded call: it fails closed. The one exception is the closure of a card outside the template, which never blocks. |

## Operations and records

| In the code | In these pages | Meaning |
| --- | --- | --- |
| flux | event stream | One JSON line per event, with short identifiers and numbers only, never content. |
| observateur | observer | Rechecks each closed card, and catches up on closures made outside the plugin. |
| Pulse | Pulse | A read-only census of everything that can trigger the installation, compared with a survey of the host. A gap left unexplained fails. |
| routines, Vigie, briefing, relais | routines, the Watch, briefing, relay | The Marshal's agent-less routines: board follow-up, alert watch, briefings and relays. |
| niveaux d'alerte N1 à N5 | alert levels N1 to N5 | N1 and N2 go straight to the principal, through the Watch. N3 and N4 wait for a briefing. N5 goes to the register. |
| mode crise | crisis mode | Dated declaration and stand-down, triggers set in advance, legal clocks, and checks for crisis writing. |
| registre, écriture ancrée, rédacteur unique | register, anchored write, single writer | A file written only if it has not changed since it was read, and only by its declared writer. |
| fiche de problème | problem record | Closed only with the cause treated, similar cases searched and the fix seen to work. |
| leçon | lesson | Refused without a verdict and a proof. |
| carnet de marche | logbook | One self-contained file per card, from which a new executor can take the card over. |
| Bibliothèque | the Library | The shared store of knowledge. A register or a declared deliverable in it is written only through the anchored write. |
| Armurerie | the Armoury | A catalogue, by script, of everything each profile has: skills, tools, servers, plugins, models, routines. |
| traçabilité | traceability | Requirement traceability: its gaps, the replay of the single journal, and the limited packet of a cold review of intent. |
| évaluateur | evaluator | The cost of a model call, of cron sessions, and the state of a budget. An unknown cost is never counted as zero. |
| orion | orion | A dashboard: a snapshot of the Empire's sources, and a request turned into a card. |

## Settings and output

| In the code | In these pages | Meaning |
| --- | --- | --- |
| `empire.yaml` | the settings file | Read from `$EMPIRE_CONFIG`, then `./empire.yaml`, then `~/.config/empire/empire.yaml`. |
| socle | the core | The values that several modules read, such as `chemins`, `boards` and `profils`. |
| `defauts.yaml` | module defaults | Each module's defaults, under its own root key only. |
| schéma | the schema | The closed JSON schema of the settings. A key absent from it is refused. |
| accepté, refusé, erreur d'usage | accepted, refused, usage error | Exit codes 0, 1 and 2 of most commands; `--json` returns the same result as JSON. |

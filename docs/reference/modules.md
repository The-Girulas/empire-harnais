# Modules

Every subsystem of the package `empire_harnais`, one line each, with its command and where to read more. The detailed notes are in French; a module without a note links to its code. The [architecture](../architecture.md) groups them by family.

## The 35 subpackages

| Module | What it does | Command | Read more |
| --- | --- | --- | --- |
| `adverse` | The adversarial review of a sensitive card: markers in comments, phases, the file for the go, and the go gate on `kanban_block`. | `empire adverse` | [note](../adverse.md), [review](../concepts/review.md) |
| `armurerie` | The catalogue of everything the instance has, per Hermes profile: skills, tools, MCP servers, plugins, scripts, local models and routines; compared with an initial inventory, each addition traced. | `empire armurerie` | [note](../armurerie.md) |
| `banc` | The controller's bench of cases with a known verdict: its shape, the leak sweep, the plan of trial cards, the replay of a doctrine version; and the canary-phrase tripwire. | `empire banc` | [note](../banc.md), [review](../concepts/review.md) |
| `carnet` | The logbook: one JSON file per card, anchored write, append-only logs, a reminder after compaction. | `empire carnet` | [code](../../src/empire_harnais/carnet/), [ledgers](../concepts/ledgers.md) |
| `cartes` | Reads closed cards from a read-only copy of a board and builds the bodies of the cards to create; judges gate P3 of a decision record. Runs nothing. | `empire cartes` | [note](../cartes.md) |
| `citations` | A Markdown ledger where each fact carries the exact quote of its source; every quote is read again, word for word, in its source. Read-only. | `empire citations verifier` | [note](../citations.md) |
| `controle` | The controller: card intensity, probation of each general, the sample draw, the review plan, the packet, the verdict grid, blind selection; and the checks of each general's SOUL, tools, exchanges and scripts. | `empire generaux` | [note](../controle.md), [review](../concepts/review.md) |
| `creation` | Creates a new profile without a token from a closed-form sheet, a recruit or a trial clone; dry by default, `--executer` to act. | `empire creation creer` | [code](../../src/empire_harnais/creation/), [relief](../concepts/relief.md) |
| `crise` | Crisis mode: the ledger of modes, periods in eight steps, a legal deadline calculator, a log drawn from the stream alone, templates and checks of crisis writings. | `empire crise` | [note](../crise.md) |
| `decision` | The decision protocol: classification, gate P3 and its nine checks, the record written before the result, signals, the decision to continue, the review. Calls neither Hermes nor a model, writes nothing. | through `empire cartes p3` | [note](../decision.md) |
| `dependances` | Hermes plugin dependencies: declared the native way, locked, installed; and the local changes of plugins installed from a repository, read on copies. | `empire dependances` | [note](../dependances.md) |
| `depot` | The Hermes configuration under git: exclusion rules, a survey of plaintext secrets, a gitleaks scan of each commit and each push. | `empire depot` | [note](../depot.md) |
| `diagnostics` | Cheap domain checks at each write of three generals, returning only the new gaps of that write. Read-only. | `empire diagnostics verifier` | [note](../diagnostics.md) |
| `evaluateur` | The cost of a model call by Hermes' formula and a price table, the cost of cron sessions from a read-only `state.db`, the spend read from the stream, the state of a budget. Launches nothing. | `empire evaluateur` | [note](../evaluateur.md) |
| `flux` | The event stream: the single writer, the board reader of `task_events`, the hooks of the observer plugin. | `empire flux` | [code](../../src/empire_harnais/flux/), [event stream](../concepts/event-stream.md) |
| `garde` | The write guard: refuses writes to an in-service profile, the root Hermes configuration, startup services, the crontab and its own authorization folder, and any write command with an implicit target. Reading is allowed everywhere. | `empire garde` | [note](../garde.md), [guard](../concepts/guard.md) |
| `gardes` | The eight guards of the `empire` plugin: end without action, finished card, review without the controller, block without a kind, write before P5, `skill_manage`, status outside its list, card without intent. | none | [code](../../src/empire_harnais/gardes/), [plugins](plugins.md) |
| `gardes_forge` | A `pre_tool_call` guard that refuses writes into the Hermes configuration for the profiles it guards, and the `approvals.deny` patterns of the `hermes` commands that write. | none | [code](../../src/empire_harnais/gardes_forge/), [plugins](plugins.md) |
| `irreversible` | The table of irreversible action classes and their approvers, and the `pre_tool_call` hook that blocks such a call without a go; each irreversible act found at classification becomes a card for the human principal. | `empire irreversible` | [note](../irreversible.md) |
| `lanceurs` | Shared logic for routine scripts that Hermes starts without arguments: each finds its profile from its own path and reads `empire.yaml`. | none | [note](../lanceurs.md) |
| `lecons` | The lessons ledger: a lesson without a verdict or a proof is refused; a cap per mission. | `empire registre controle-lecons` | [note](../lecons.md), [ledgers](../concepts/ledgers.md) |
| `marechale` | The orchestrator's SOUL, rendered from a template and `empire.yaml`, then checked; the index of its skills; the approval rate of returns by type. | `empire marechale` | [note](../marechale.md) |
| `observateur` | The end-of-card observer: an agent's closure of a templated card without its artefact gets a child card, a problem record and a stream line; repeated stale runs block the card; nothing is done twice. | `empire observateur relire` | [code](../../src/empire_harnais/observateur/), [event stream](../concepts/event-stream.md) |
| `organisation` | The span counted, one chief per general, recruitment refused beyond the span, the orchestrator rule, skill keys, the curator ledger, file sizes. Read-only. | `empire organisation` | [code](../../src/empire_harnais/organisation/) |
| `orion` | The dashboard back end: a snapshot of the instance's sources, and a request from the dashboard that becomes a card for the orchestrator. | `empire orion` | [code](../../src/empire_harnais/orion/), [plugins](plugins.md) |
| `patron` | The 12-step template as data: step contracts, gates, levels, the check of a step output, and the generated `patron` skill. | `empire patron` | [code](../../src/empire_harnais/patron/), [pattern](../concepts/pattern.md) |
| `personnel` | An optional module for personal decisions: a safety screen, a cooling-off rule, the validation of a personal decision, the opposing plea, a restricted ledger. | none | [note](../personnel.md) |
| `playbooks` | Reusable card graphs: validation, a plan of `hermes kanban create` commands with idempotency keys, run only with `--executer`; an index and an installer. | `empire playbooks` | [code](../../src/empire_harnais/playbooks/), [playbooks](../examples/playbooks.md) |
| `portes` | The gates, held by the `pre_tool_call` hook of the `empire` plugin: closure, assignment, board, writer, read gate. Its only command records and reads the dated baseline report that long work must keep green. | `empire socle` | [note](../portes.md), [gates](../concepts/gates.md) |
| `poste` | The mail intake of the mail general, as two Hermes routines: one reads each mailbox read-only and routes the mail of watched senders as cards; the other routes what the first did not see and reports. The only code that speaks IMAP. | none | [note](../poste.md) |
| `pulse` | A read-only census of every trigger of the instance (launch agents, crontab, Hermes cron, scripts, webhooks, Kanban, gateway), compared with an independent survey. | `empire pulse` | [note](../pulse.md) |
| `registres` | Ledgers: the anchored write, the single writer, the checks of problem records. | `empire registre` | [code](../../src/empire_harnais/registres/), [ledgers](../concepts/ledgers.md) |
| `releve` | Relief: the in-place update of a profile in service, dry by default, with a git rollback point and a byte-for-byte undo. | `empire releve` | [note](../releve.md), [relief](../concepts/relief.md) |
| `routines` | The orchestrator's agent-less routines: board follow-up, the alert watch, briefings and relays; and the stall checks. | `empire routines`, `empire enlisement`, `empire arrets` | [note](../routines.md) |
| `tracabilite` | Traceability and replay: cards without a requirement, requirements without a test, the state recomputed and compared, the packet of a cold intent review. | `empire tracabilite` | [code](../../src/empire_harnais/tracabilite/), [ledgers](../concepts/ledgers.md) |

## The top-level modules

| Module | What it does | Command |
| --- | --- | --- |
| `cli.py` | The `empire` entry point: the list `MODULES`, the five branches it sets itself, and the `generaux` command. | `empire` |
| `config.py` | The loader of `empire.yaml`: the base layer `SOCLE`, the module defaults, the user's file, the strict YAML reader, the origin of each key. | |
| `config_schema.py` | The small standard-library validator of the closed schema `schema/empire.schema.json`. | |
| `config_cli.py` | Checks a settings file, shows a key and its origin. | `empire config verifier`, `empire config montrer` |
| `chemins.py` | One path comparator for the whole package, by file identity and by the measured rules of the volume. | |

## Read next

- [Architecture](../architecture.md): how the modules fit together.
- [Plugins](plugins.md): the hooks through which several modules run inside Hermes.
- The French note [`docs/INTERFACES.md`](../INTERFACES.md): the contracts between modules.

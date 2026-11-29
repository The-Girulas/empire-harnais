# Architecture

The harness is one Python package, `empire_harnais`, plus three Hermes plugins. Each subsystem is a folder under `src/empire_harnais/`, with its tests under `tests/`. One command, `empire`, reaches all of them. At run time the package needs only the Python standard library and PyYAML, because it loads inside the Hermes gateway.

This page is the map. The [concepts](concepts/overview.md) explain each part, the [modules reference](reference/modules.md) lists every subsystem in one line, and the French note [`docs/INTERFACES.md`](INTERFACES.md) holds the contracts between modules.

## The shape of an instance

An instance starts from one Marshal and grows by recruitment.

- **The Marshal**, the orchestrator, is a Hermes profile named by `profils.orchestrateur` (`default` unless set). It classifies each request, frames it and assigns it as cards to the right general, follows those cards, and never produces a domain's work itself.
- **The generals** are the profiles listed under `generaux` in `empire.yaml`, each with its own settings under its profile name. The Marshal recruits a general through the recruitment playbook and the harness commands (`empire creation creer`, then [relief](concepts/relief.md) for later changes), with a go from the human principal on the mission and on sensitive accesses. `empire organisation recruter` refuses a recruit beyond the span set by `organisation.envergure_max`.
- **The controller** is the profile named by `profils.controleur`. It judges, read-only, and produces nothing. See [review](concepts/review.md).
- **The human principal** is a parameter of the instance (`monarque`, `principal`), never a name in the code. The principal alone closes gate P8 in the example settings.

The eight profiles under `profils/` are one such instance, recruited for one user and published as an example: see the [reference roster](examples/reference-roster.md).

## Repository layout

| Path | What it holds |
| --- | --- |
| `src/empire_harnais/` | the package: 35 subpackages, plus `cli.py`, `config.py`, `config_schema.py`, `config_cli.py` and `chemins.py` |
| `src/empire_harnais/schema/empire.schema.json` | the closed JSON schema of `empire.yaml`, shipped in the package |
| `tests/` | one folder of tests per module |
| `plugins/` | the Hermes plugins `empire`, `empire-observateur` and `orion` |
| `skills/` | the skills `patron` (generated), `doctrine` and `crise` |
| `playbooks/`, `exemples/playbooks/` | reusable card graphs, among them `recrutement-general.yaml`, and a commented example |
| `profils/` | the reference instance: one folder per profile |
| `docker/` | the container images of two generals |
| `empire.yaml` | the commented example configuration |
| `docs/` | these pages in English, and 24 detailed notes in French, most of them one per module |

## The main flows

```mermaid
flowchart LR
  PR["Human principal"]
  OR["Marshal, the orchestrator"]
  GE["General profile"]
  CO["Controller profile"]
  KB[("Hermes Kanban board")]
  PE["plugin empire"]
  PO["plugin empire-observateur"]
  FX[("event stream, JSONL")]
  GD["guard"]
  RL["creation and relief"]

  OR -->|cards| KB
  KB -->|a worker runs the card| GE
  GE -->|each tool call| PE
  PE -->|allow or block| GE
  PE -->|refusals| FX
  PO -->|content-free lines| FX
  KB -->|task_events, read-only| FX
  OR -->|review cards for sampled work| KB
  KB --> CO
  OR -->|recruits and changes profiles| RL
  RL -->|every write judged| GD
  PR -->|go on cards that wait for a human| KB
```

1. **The gate flow.** A general calls a tool. The `empire` plugin passes the call to its `pre_tool_call` callbacks: the [gates](concepts/gates.md), the irreversible gate, the orchestrator's write gate, the read gate and others. Each returns nothing (allow) or `{"action": "block", "message": ...}`. Hermes keeps the first valid block, in registration order. Refusals go to the event stream and to a comment on the card.
2. **The observation flow.** The observer plugin writes one content-free line per tool call, sub-agent, session end, model call and approval answer. At each tick of the board dispatcher, the board reader copies card state changes from `task_events`, and the end-of-card observer reacts to closures without their artefact and to stale runs. See [event stream](concepts/event-stream.md).
3. **The review flow.** A sampling routine draws cards by their control intensity and creates one review card per sampled card, assigned to the controller, with a packet that never carries the author's reasoning. See [review](concepts/review.md).
4. **The change flow.** Profiles are created and changed only by harness commands that are dry by default. The [guard](concepts/guard.md) judges each write before it happens, and relief takes a git rollback point first. See [relief](concepts/relief.md).

## The package, by family

| Family | Modules | Role |
| --- | --- | --- |
| Doctrine | `patron`, `portes`, `playbooks`, `decision`, `cartes` | the 12-step template and its gates, reusable card graphs, the decision protocol |
| Organization | `marechale`, `organisation`, `creation`, `releve`, `routines`, `poste` | the orchestrator's persona, span and recruitment, profile creation and relief, agent-less routines |
| Safety | `garde`, `gardes`, `gardes_forge`, `irreversible`, `depot`, `dependances`, `lanceurs` | the write guard, the plugin guards, irreversible actions, the configuration under git |
| Review and records | `controle`, `adverse`, `banc`, `registres`, `lecons`, `carnet`, `tracabilite`, `citations` | the controller, adversarial review, the bench, ledgers, lessons, logbooks, traceability |
| Observation | `flux`, `observateur`, `pulse`, `evaluateur`, `diagnostics`, `armurerie`, `orion`, `crise` | the event stream, the end-of-card observer, the trigger census, cost, per-write diagnostics, the catalogue, the dashboard back end, crisis mode |
| Personal | `personnel` | an optional module for personal decisions |

Every module is listed with its command and its note in the [modules reference](reference/modules.md).

## The command line

`empire <module> <action>`. Each module of the list `MODULES` in `cli.py` exposes `register(subparsers)` in its own `cli.py`; a missing `cli.py` makes `empire` fail instead of being skipped. Five entries of that list are branches that `cli.py` sets itself (`marechale`, `crise`, `socle`, `enlisement`, `arrets`), and one more command, `generaux`, lives in the `controle` module. `portes` has no command: it lives in the `empire` plugin.

Most commands share one convention: exit code 0 accepted, 1 refused, 2 usage error, one line per gap, and `--json` for the same result as JSON. The exceptions are written in the code:

- `empire garde crochet-claude` returns 2 on a refusal, the only code that Claude Code reads as a block;
- `empire cartes p3` returns 0 "open", 1 "closed", and 3 "not judged below D2";
- `empire creation creer` returns 3 for a failure during execution;
- `empire crise` returns 1 for missing writings and 2 for a refusal or a malformed argument.

The full tree of commands is generated into the [command reference](reference/cli.md).

## Configuration

Every module reads one merged configuration, built in this order, the last one winning:

1. the base layer, `config.SOCLE`: the values that several modules read (`chemins`, `boards`, `profils`, `commandes`, `revue`, `modeles`, `bases`, `secrets`);
2. each module's own `defauts.yaml`, which may set only its own root key;
3. the user's file: `$EMPIRE_CONFIG`, then `./empire.yaml`, then `~/.config/empire/empire.yaml`.

The loader has three rules: a `defauts.yaml` sets only its root key; no key is inferred, every key is in the schema; without a file at the default places, `charger()` returns the defaults, while a named file that is missing is an error (exit code 2 for `empire config`).

- **One key per value.** A value lives under one key only. When several modules read it, it sits in the base layer, and each reads it through `config.valeur(reglages, key, config.du_socle(key))`. A test searches for duplicates.
- **A strict YAML loader** refuses a duplicate key, which plain PyYAML would silently overwrite.
- **A closed schema.** The standard-library validator understands a small subset of JSON Schema and refuses any other keyword when it reads the schema, instead of ignoring it. Each refusal names the key, the value found (masked when it looks like a secret) and what was expected. `empire config montrer <key> --origine` says which layer set a key.

Every setting is listed in the generated [configuration reference](reference/configuration.md).

## Contracts between modules

- A new module adds its line to the layout table of [`docs/INTERFACES.md`](INTERFACES.md), its root key to the schema and, if it has a command, its name to `MODULES`.
- Every package resource (`defauts.yaml`, `patron/contrats.yaml`, the ledger templates, `releve/liste.yaml`) ships in the wheel, and a test checks it.
- A new event-stream source is added to the contract before it is written.

## Conventions across the package

- **Hermes databases are only read.** The board reader opens `kanban.db` with `mode=ro`; other readers work on a private copy outside the Hermes home (`bases.copie`). Board writes go through the native `hermes kanban` command line, with idempotency keys.
- **Dry by default.** The commands that act on Hermes (`releve`, `creation`, `playbooks instancier`, the sampling routine) print their plan and act only with `--executer`.
- **Fail closed where it guards.** The `empire` plugin installs fallback hooks that close the gates when the harness cannot load, because a plugin whose `register()` raises installs no hook and Hermes would then let everything through.
- **One path comparator.** `chemins.py` compares the existing part of a path by file identity and the missing part by the measured case and Unicode rules of its volume; when a rule cannot be measured, each caller states which side doubt falls on.

## Read next

- [Plugins](reference/plugins.md): the hooks of each plugin and how to install them on a profile.
- [Modules](reference/modules.md): one line per subsystem.
- The [glossary](glossary.md): each name of the code and its English term.

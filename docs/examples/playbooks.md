# Playbooks

A playbook is the plan of cards for a work that comes back: the same steps of the 12-step template, the same gates, and only a few parameters that change. It is a YAML file. `empire playbooks valider` checks its form. `empire playbooks instancier` turns it into the `hermes kanban create` commands of its cards, in dependency order, and runs nothing without `--executer`.

In the orchestrator's rule, a domain coordinated by hand twice calls for a playbook when its cards did not come back with their own tools, and for a general when they did. The recruitment playbook says it plainly: a missing playbook is not a missing general. See [Getting started](../guide/getting-started.md).

> **Language.** The playbooks are in French today, like the rest of the doctrine. This page translates what it quotes.

## The four playbooks

| File | Trigger | Level | Pilot | Generals | Control | Parameters | Branch |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [`exemples/playbooks/exemple.yaml`](../../exemples/playbooks/exemple.yaml) | a request that comes back a second time | operation | `default` | `default` | 2 | `periode` (required), `echeance` | `reprise`, when the deliverable is refused at delivery |
| [`playbooks/recrutement-general.yaml`](../../playbooks/recrutement-general.yaml) | a quest the orchestrator handled itself twice, the principal's request, a weapon sheet that overflows (split), two generals who step on each other (merge) | operation | `@orchestrateur` | `@orchestrateur` | 3 | `nom`, `domaine`, `motif` (required), `echeance` | `correction`, `mise-a-jour`, `reexamen`, `reverification`, when the controller grades the entrance exam below the pass mark |
| [`playbooks/controle-fiscal.yaml`](../../playbooks/controle-fiscal.yaml) | a letter announcing a tax audit | operation | `juriste` | `juriste`, `tresorier` | 3 | `annee`, `echeance` (required) | `contestation`, `envoi-contestation`, when a reassessment is notified |
| [`playbooks/demenager.yaml`](../../playbooks/demenager.yaml) | an office move: a new lease to sign, the old lease and contracts to end, addresses to change | campaign | `@orchestrateur` | `juriste`, `tresorier`, `poste` | 2, and 3 on the signatures | `date_demenagement` (required), `preavis` | none |

The example is neutral: it shows the format and serves as the test case of the two commands. The three others belong to the harness. They name neither the instance nor its principal; two of them name generals of [the reference roster](reference-roster.md) (`juriste`, `tresorier`, `poste`).

- **The recruitment** applies the template to the creation of an agent: job sheet, entrance exam set and graded by the controller, appointment by the principal. [Getting started](../guide/getting-started.md#then-the-general-you-need) walks through its 15 cards.
- **The tax audit** goes from the announcement letter to the last answer sent. Every answer sent is irreversible, hence control intensity 3. Every figure points to a numbered document, and the controller replays each figure against its document before anything leaves.
- **The office move** runs three independent lots in parallel (budget, addresses, lease documents), none of them the parent of another, and no termination goes out before the new lease is signed.

## The format

A playbook has these top-level fields. Any other field is refused.

| Field | What it holds |
| --- | --- |
| `playbook` | its identifier: lowercase letters, digits, `-` and `_` |
| `version` | an integer, 1 or more; it goes up with each patch from a debrief, and the old version stays archived |
| `declencheur` | the trigger, in words |
| `niveau` | the scale level: `eclair`, `quete`, `operation` or `campagne` |
| `pilote`, `generaux` | the pilot profile and the generals involved |
| `intensite_controle` | the default control intensity |
| `parametres` | the parameters, each with `requis`, `defaut` or `description`; nothing else varies |
| `tolerances` | delay, appetite, scope, quality |
| `cartes` | the cards |
| `branches` | cards added on a decision: `si` (the condition) and `ajouter` (the cards) |
| `pieges_connus` | known traps, filled by the debriefs |

A card has an `id`, a template step (`etape`, 1 to 12), a `titre`, an `assignee`, and may have `porte`, `parents`, `criteres`, `skills`, `monarque`, `irreversible`, `emergente`, `goal_mode`, `goal_max_turns`, `modele`, `provider`, `duree_max` and `dossier`. Several map to an option of `hermes kanban create`:

| Card field | Option |
| --- | --- |
| `skills` | `--skill`, once per skill |
| `goal_mode`, `goal_max_turns` | `--goal`, `--goal-max-turns` |
| `modele`, `provider` | `--model`, `--provider` (`provider` needs `modele`) |
| `duree_max` | `--max-runtime` (`300`, `30s`, `5m`, `2h`, `1d`) |
| `dossier` | `--workspace dir:<folder>`, an absolute folder with no `..` |
| `monarque: true` | `--initial-status blocked`: the card waits for the principal |

Each card also gets a key, `--idempotency-key playbook:<playbook>:<instance>:<card>`, and a body that opens with a YAML header (playbook, version, instance, card, step, gate, parameters), then lists the card's criteria.

### The gate of each step

Each step of the template has its gate. A card whose gate is missing, wrong, or set on a step without a gate is refused.

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gate | P0 | P1 | none | none | P2 | P3 | P4 | P5 | P6 | P7 | P8 | P9 |

Step 11 is irreversible by setting (`playbooks.etapes_irreversibles: [11]`). A card of that step, or a card that declares `irreversible: true`, must carry `monarque: true`.

### Parameters, tokens and roles

Three kinds of placeholders, so that a playbook in the harness names neither the instance nor its principal:

- **`{name}`**, a parameter. It must be declared under `parametres`. At instantiation, a value given by `--param name=value` wins, then the declared default; a required parameter without a value is refused.
- **`{{appel}}` and `{{nom}}`**, the instance tokens: how the card's assignee addresses the principal, and the principal's name. They are rendered from `empire.yaml` (`generaux.<profile>.appel`, else `principal.titre`; `principal.nom`). Any other `{{token}}` is refused.
- **`@orchestrateur` and `@controleur`**, the roles. They resolve through `profils.orchestrateur` and `profils.controleur`. A name without `@` is a profile.

## Validate

```bash
uv run empire playbooks valider exemples/playbooks/exemple.yaml
```

It prints `accepté : <file>` ("accepted") and exits 0, or `refusé : <file> (<n> manques)` ("refused, n gaps") followed by one line per gap, and exits 1. Besides the form, it holds five refusals:

1. a parent that does not exist;
2. a cycle between cards;
3. a card without a step, or without the gate of its step;
4. an irreversible act without the principal's gate (`monarque: true`);
5. an assignee, pilot or general that is not an existing profile.

The existing profiles are `playbooks.profils` when that list is set; otherwise `default` plus each live profile folder under `<chemins.hermes>/profiles`, read the way Hermes v0.22.5 reads them, without opening any file. This is why the recruitment playbook is refused until the controller's profile exists.

The command finds its settings in `$EMPIRE_CONFIG`, then `./empire.yaml`, then `~/.config/empire/empire.yaml`. A playbook given by name, not by path, is looked up in the instance's playbook folder.

## Instantiate, dry

```bash
uv run empire playbooks instancier exemples/playbooks/exemple.yaml \
  --instance demo-1 --board essai --param periode=2026-11
```

The plan starts with `Plan : <n> cartes, playbook « exemple » version 1, instance « demo-1 », board « essai ».` and `Plan seul : rien n'est exécuté (--executer pour lancer).` ("plan only, nothing is run"). Then comes one numbered line per card, with its key, and below it the full `hermes -p <orchestrator> kanban --board essai create …` command. For the example, eight cards: the base cards without the `reprise` branch. A card without a title gets `<playbook> · <card> · <instance>`.

| Option | Effect |
| --- | --- |
| `--instance` | the identifier of this run, part of every card's key |
| `--board` | the Hermes board, always named; a production board (`boards.production`, `[default]` by default) is refused without `--production` |
| `--param NOM=VALEUR` | the value of a declared parameter, repeatable |
| `--branche CARTE` | adds a branch card, on a decision, repeatable |
| `--bloquees` | creates every card blocked: no worker starts |
| `--executer` | runs the commands; refused inside a Kanban worker |
| `--json` | the same result as JSON |

Instantiating the same instance again creates no duplicate: Hermes returns the card that already carries the key. A key that lost one of its three parts would make two instances share their cards, so the setting `playbooks.cle_idempotence` must hold `playbook`, `instance` and `carte`, once each.

## Install the playbooks of your instance

```bash
uv run empire playbooks installer            # a plan only
uv run empire playbooks installer --executer
```

`installer` copies the playbooks of the harness (`playbooks.source`, by default the `playbooks/` folder of the repository) to the instance's folder (`playbooks.dossier`, by default `Playbooks/` under `chemins.empire`, the vault). `empire playbooks index --source <folder> --sortie <folder>` writes the orchestrator's index skill of the playbooks, and `--verifier <SKILL.md>` says whether it has drifted.

## Write your own

Start from the example. Keep one card per step that the work needs, the gate of each step, and `monarque: true` wherever the principal decides or an act cannot be undone. Validate, then instantiate dry on a board that is not a production board. After the first real run, the debrief either adds a known trap or patches the playbook, and the version goes up.

See [the template](../concepts/pattern.md) for the 12 steps and [Gates](../concepts/gates.md) for the ten gates.

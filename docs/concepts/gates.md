# Gates

A gate is a condition that can be checked, with someone or something that closes it. The next step does not open until the gate is passed. The harness holds the gates with code, inside Hermes, at the moment an agent calls a tool.

The ten gates belong to the [template](pattern.md). This page says what each one requires, how the `empire` plugin holds them, and what they do not see. The detailed French note is [`docs/portes.md`](../portes.md).

## The ten gates

| Gate | After step | What must be true | Closed by | Rung |
| --- | --- | --- | --- | --- |
| P0 Routing | 1 | Level, terrain, owner, any playbook and reversibility are written in the root card. | the orchestrator | hook |
| P1 Mission understood | 2 | The executor has restated the intent, the criteria and what is out of scope; any gap is corrected before acting. | the orchestrator; the principal, in a campaign | hook |
| P2 Needs arbitrated | 5 | The completeness check of the fog map passes; each gap has a fate: obtained, asked of someone named, or accepted as a risk. | the orchestrator; the principal, if money or a sensitive access is at stake | hook |
| P3 Option chosen | 6 | At least two options compared and tested; the choice and its reason in the decision register. | the orchestrator; the principal, in a campaign and for anything without return | hook |
| P4 Plan verified | 7 | The 100 % rule; interface contracts written; each card has an owner, criteria and its check command; tolerances set; no "to be specified" left. | the controller | second opinion |
| P5 Ready | 8 | Resources in place, accesses tested, tests written and seen red, rehearsal done. | the pilot general; the orchestrator, who checks the list | hook |
| P6 Proof | 9 | The proof is attached: a command seen red then green, an output, a source, a capture; on the assembly card, the overall proof. | a script | hook |
| P7 Review | 10 | Conforms to the contract, proofs replayed, edge cases covered, and the right question has been answered. | the controller, on another model family | second opinion |
| P8 Acceptance | 11 | The principal has accepted the deliverable; whoever maintains it is named. | the principal | principal |
| P9 Closure | 12 | Accesses revoked, cards closed, file archived, debrief done, lessons recorded, open problems handed over. | the orchestrator | hook |

A card's level says which gates it needs: a Flash needs only P6, a Quest P1, P6, P7 and P8, an Operation or a Campaign all ten.

## The ladder and its floor

The contract file ranks how a gate is held, from weakest to strongest: instruction, judge, hook, second opinion, principal. Every gate from P1 to P9 holds at least at the hook rung. The contract loader refuses a gate below that floor, and the setting `patron.barreau_minimal` can raise it but never lower it.

Two things never count as a gate:

- **An instruction.** Hermes has no setting that forbids closing a card without review: the hook is needed.
- **The Hermes goal-mode judge.** It lets a closure through when it cannot be reached. It stays as a support and holds no gate.

Each gate names the test that makes it refuse: `test_porte_bute[Px]` for the step output (`tests/patron/test_portes.py`), and `test_porte_bute_par_le_crochet[Px]` for P1 to P9 through the gates hook itself, `Portes.pre_tool_call`, on a trial board (`tests/portes/test_j2_tableau_portes.py`). The loader refuses a gate whose test is not named.

## Where the gates run

The gates live in the `empire` Hermes plugin (`plugins/empire/`), enabled per profile in `plugins.enabled`. There is no `empire portes` command. The plugin code is thin; the logic is in `src/empire_harnais/portes/`.

They use `pre_tool_call`, Hermes' native veto path. A callback that raises or runs out of time blocks the call, and a block wins over any other directive. Middleware was set aside on purpose: a middleware that raises is skipped and the call goes on, so a gate there would be opened by its own failure.

The gates hook runs four judges, each on its own tools (`portes:` in `empire.yaml`):

| Judge | Tools | What it refuses |
| --- | --- | --- |
| **Closure** | `kanban_complete`, `kanban_request_review` | a templated card without the output of its step, a declared round that does not match the real round, a round past the bound |
| **Assignment** | `kanban_create`, `kanban_request_review`, `kanban_request_changes` | a production card assigned to a trial or parked profile; a board left implicit; a card from a profile out of service to a profile in service |
| **Board** | `terminal`, `execute_code`, `process_manage`, browser and reading tools, in a worker session | any command that closes, blocks, reassigns or writes the board, by `hermes kanban`, its database, the dashboard's HTTP API or a script it launches; any command the shell computes at run time; any read of the folder where the dashboard keeps its token |
| **Writer** | `write_file`, `patch` | a register written by anyone but its declared writer; in the Library, a register written other than by an anchored write; a relative path |

A card outside the template, with no `patron:` header, never blocks its closure. A malformed header is refused, never read as outside the template.

## The closure, in detail

- **The step output.** The card's header gives its step; the closure names the output, in `metadata.patron.sortie` or as the first `.md` of `artifacts`. The output must pass the step's contract (see [What controle-etape checks](pattern.md#what-controle-etape-checks)).
- **What Hermes keeps.** Hermes deletes the card's managed scratch workspace at closure and keeps only the files that `artifacts` names. The gate refuses an output, or a file it cites, left there without being listed.
- **The real round.** The real round is 1, plus the changes requested on the card, plus this gate's own refusals, read back from the event stream. An output whose `tour` differs is refused, and the message gives the round to declare. Past `patron.boucle_max_tours` (or `patron.p4_tours_max` at P4), the gate refuses and sends the card back to the orchestrator.
- **The keepers.** `kanban_complete` of a P4 or P7 card is refused to any profile but the controller's. P8 is refused to every agent: a tool call always comes from an agent, never from the principal. `kanban_request_review` stays open: it is the way to the controller.
- **Frozen criteria.** A card may name a criteria file, written by someone other than the executor, with its SHA-256. In the card's worker session, `write_file` and `patch` on that file are refused; at closure, a missing file or a changed hash refuses the closure.
- **Long work.** Last, the closure requires a green baseline above `long_cours.socle_niveau_min`, and, at the card's budget cap, a partial report with its gaps marked.

## What a refusal looks like

1. The block message becomes the tool's result: the gate, the card and the list of what is missing.
2. The gate writes a native comment on the card, by `empire-portes`. It stays visible, and enters the context of the next worker.
3. One line goes to the event stream: the gate, the card, the step, the board, the tool and the profile. Never what is missing.

A closure refused by the gate, or a change requested by the controller, is counted on the card. The first time, the card is relaunched with the reason. The second time, and each time after, the card is blocked in `needs_input`, which no agent can lift, and an alert goes to the Watch, the orchestrator's alert box.

## A failure closes the gate

- Unreadable settings, an unreadable board database or a harness error while judging: the guarded call is refused and the failure is said.
- The one exception: the closure of a card outside the template still passes, if the card can be read without settings.
- If the harness cannot be loaded at all, the plugin still registers its hooks, in their failure form. Its `register()` runs nothing before its `try` block: a `register()` that raises would install no hook, and Hermes would then let everything through.
- A tool outside the gates is never blocked by the gates hook, even in failure.

## The other hooks of the plugin

The same plugin registers 22 callbacks in a fixed order; the first valid block wins. Besides the gates and the [guard](guard.md) side (the irreversible gate, the orchestrator's write zone, the plugin guards, the Hermes configuration guard), three more act as gates:

- **The reading gate.** For a general, any tool that takes a path is refused when that path, resolved on the real volume, is under the personal register or the hidden part of the bench.
- **The go gate.** On `kanban_block`, a sensitive card asks the principal for a go only after its adversarial review, its file posted.
- **The template reminders.** At card creation and closure, and on `delegate_task` (see [The template at the board](pattern.md#the-template-at-the-board)).

## What the gates do not see

- **A profile without the plugin.** A gate holds only on a profile whose `plugins.enabled` names `empire`.
- **Anything that is not a tool call.** A card created, assigned or closed from the `hermes kanban` command line, a script, the dashboard or a direct SQL write reaches no `pre_tool_call` hook. The end-of-card observer rechecks every closure it receives: it takes up a closure made outside the tool while a worker held the card, and logs a closure with no worker running as human.
- **What a program computes itself.** The board judge reads shell text statically. Strings built inside an interpreter, a network client copied under another name, task runners it does not read, a script changed between judgment and launch: these pass, and the French note lists them.
- **A criteria file changed by another route.** The terminal, `execute_code` or a session outside the worker: seen only at closure, by the hash.
- **Substance.** The gates judge the form of an output and who closes it. The substance is for the [controller](review.md).

The gates follow Hermes Agent v0.22.5. Many of their rules mirror specific lines of its code: a Hermes update means rereading them.

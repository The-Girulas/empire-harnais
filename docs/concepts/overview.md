# Overview

An Empire starts with one agent: the Marshal, the orchestrator. You, the principal, give it your needs. It recruits the generals those needs call for, one at a time, each with a job sheet, its own Hermes profile, an entrance exam and your appointment. The harness holds that method with code at the moments where agents act.

This page is the map. Each concept has its own page: [the template](pattern.md), [gates](gates.md), [the guard](guard.md), [relief](relief.md), [review](review.md), [the event stream](event-stream.md) and [ledgers](ledgers.md). French terms of the code are in the [glossary](../glossary.md).

## The team

| Role | What it does | How the code holds it |
| --- | --- | --- |
| **The principal** | The human the Empire serves. Accepts each delivery and decides anything irreversible or external. | Gate P8 is never closed by an agent tool call. A guarded irreversible tool passes only under the profile's declared exception and its daily caps, a valid authorization, or a card that the principal unblocked. |
| **The Marshal** (orchestrator) | Classifies, frames, assigns, follows, briefs, learns and recruits. Never produces the work of a domain: it creates the card for it. | Keeps gates P0, P1, P2, P3 and P9. Its SOUL is rendered from a template and checked: required sections in order, a word budget, no code execution, the browser only on demand. In its profile, `write_file` and `patch` reach only its allowed zone. |
| **Generals** | Agents of one domain each, on their own Hermes profile. Their arm sheet, a skill, adapts the template to the domain without changing it. | Each general has a probation state under the controller: normal, reinforced, reduced or stopped. Stopped cannot be left. |
| **The controller** | Reviews, read-only, on a separate profile. Produces nothing. | The family check refuses a controller model (`modeles.controleur`) from the executors' family. Only it closes gates P4 and P7. Its review packet keeps five fields and never the author's reasoning. |
| **Soldiers** | Helpers that a general launches inside one card, through Hermes `delegate_task`. | From a templated card, each delegated task needs a goal and an output schema; two tasks or more need isolated drafts and distinct angles. |
| **Scripts** | Produce the proof. | Gate P6 is closed by a script. |

The Marshal is the profile named in `profils.orchestrateur`; in the example settings it is Hermes' `default` profile. The controller is `profils.controleur`.

## One Marshal first

You do not install a team. You start from the Marshal alone, and the team grows from your needs.

1. **The need shows up as work.** When the Marshal closes a card it handled itself, tagged with its domain, a `coordination` event goes to the event stream. Once one domain reaches `organisation.marechale_seuil` cards (2 by default), the follow-up routine opens a card for the Marshal: write a playbook for that domain, or recruit a general if those cards came back with their own tools. This is the Marshal's rule. Your own request, a general that outgrew its arm, or two generals that overlap also start a recruitment.
2. **The cheapest form that works.** Before any agent, the recruitment weighs a routine or a script, then a skill or a read-only agent, and only then an agent that writes. A missing playbook is not a missing general.
3. **The span is counted.** With the recruit, one chief has at most seven direct reports (`organisation.envergure_max`); beyond that, `empire organisation recruter --profil <name>` refuses the recruitment and asks for an intermediate echelon.
4. **The recruitment is a playbook.** `playbooks/recrutement-general.yaml` is the template applied to the creation of an agent: fifteen cards that walk the twelve steps:
   - classify the recruitment, then draft the **job sheet** (eight sections, from the mission to the Hard Constraints); you validate the mission and what is out of scope;
   - inventory the means in place, survey the best tools for the domain, list the gaps; you decide the accounts, keys and accesses;
   - choose between two configurations, then write the recruitment file, reviewed by the controller at gate P4;
   - the controller prepares the **entrance exam** on the arm's bench: ten cases, three of them traps, and three protocol trials, with a pass threshold fixed in the job sheet before any exam; the exam profile is created in a sandbox (gate P5);
   - the controller runs the exam and scores it against the grid (gates P6 and P7);
   - you **appoint** the general (gate P8): a new agent that receives access needs your go; then the closure (gate P9) starts its probation under reinforced control.
   - Below the threshold, four correction cards and a second exam follow. Below it a second time, the general is not appointed and the question comes back to you.
5. **The profile is created by a command.** The Marshal's skill names the route: `empire creation creer <sheet>` for a new profile, dry first, then `--executer`; never by hand in the Hermes configuration. The command reads a creation sheet of closed form, for a recruit or a trial clone. It does not use Hermes' own clone, which copies the source's `.env`: it creates an empty profile and copies a closed list of files itself. Without your two go decisions, on the mission and on the sensitive accesses, nothing is created. At this version, the creation card of the recruitment playbook still describes the older route: you run `hermes profile create` from your terminal.
6. **A profile in service is never replaced.** It is rebuilt in place by a [relief](relief.md), after an exam passed on its clone `<name>-essai`.

**Status.** The recruitment playbook, the creation command and the span rule exist and have tests (`tests/playbooks/`, `tests/creation/`, `tests/organisation/`). A full run from a single Marshal on a fresh Hermes installation has not yet been recorded end to end. Until it is, read this path as designed and tested in parts, not as proven. [Getting started](../guide/getting-started.md) walks through it, command by command.

The [reference roster](../examples/reference-roster.md) shows where this led for one user: eight profiles, the Marshal, the controller and six generals. It is an example of what a Marshal recruited, not the product.

## Work as cards

Work lives on the Hermes Kanban board, as cards: what is not on the board did not happen. The root card carries the classification; a finished card is never reopened, and what follows is a child card.

- **The template.** Every card follows one [template](pattern.md): 12 steps in 5 movements, 10 gates, 4 levels. The card's step and level sit in a YAML header at the top of its body, `patron: {etape, niveau}`.
- **Gates.** The [gates](gates.md) run inside Hermes, as `pre_tool_call` hooks of the `empire` plugin. A templated card does not close without the output of its step, and the closure hook recounts the real round.
- **Review.** The [controller](review.md) samples cards by intensity and judges plans at P4 and deliverables at P7.
- **Records.** [Registers](ledgers.md) are written only by their declared writer, through anchored writes.
- **The stream.** The [event stream](event-stream.md) keeps one content-free JSON line per event.
- **Safety.** The [guard](guard.md) judges writes and commands before they run; the irreversible gate holds actions without return until a go; [relief](relief.md) upgrades a profile in place with a rollback point.

## Code, not prompt

The contract file, `src/empire_harnais/patron/contrats.yaml`, defines a ladder of enforcement, from weakest to strongest: instruction, judge, hook, second opinion, principal. Every gate from P1 to P9 sits at the hook rung or above, and the contract loader refuses a gate below it. An instruction alone is not a gate. The Hermes goal-mode judge counts for no gate: it lets a closure through when it cannot be reached.

## What this does not do

- **A gate holds only where the plugin runs.** The `empire` plugin is enabled per profile, in `plugins.enabled`. A profile without it is not gated.
- **Tool calls only.** A `pre_tool_call` hook sees an agent's tool calls. A card closed or assigned from the `hermes kanban` command line, a script, the dashboard or a direct database write is not a tool call. The end-of-card observer catches a closure made outside the tool while a worker held the card; a closure with no worker running is logged as human.
- **Form, not substance.** `empire patron controle-etape` checks the form of an output. The substance is for the controller and the goal-mode judge.
- **French inside.** Commands, settings keys, messages, skills and the module notes of `docs/` are in French. These pages are in English.
- **One Hermes version.** The plugin targets Hermes Agent v0.22.5, and many rules mirror specific lines of its code.

The French note on the Marshal's SOUL and its checks is [`docs/marechale.md`](../marechale.md).

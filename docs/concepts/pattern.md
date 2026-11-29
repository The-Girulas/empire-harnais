# The template

One pattern for all work, from a quick task to a campaign: 12 steps in 5 movements, 10 gates, 5 activities that run throughout, and 4 levels that say how much of it a piece of work plays. A step changes its content from one domain to another, never its nature. A general's arm sheet adapts it to a domain without changing it.

In the code, the template is `patron`. Its terms are in the [glossary](../glossary.md); its gates have their own page, [Gates](gates.md).

## Written once, as data

`src/empire_harnais/patron/contrats.yaml` is the single source of the 12 step contracts, the 10 gates, the 4 levels and the toolbox. It holds no domain word.

- **The skill is generated.** `empire patron generer-skill <folder>` writes the `patron` skill and its output templates from that file. The result depends only on `contrats.yaml` and the module defaults, never on the user's settings: two generations, or two profiles, give the same skill. Nobody edits the skill by hand; you change `contrats.yaml` and generate again.
- **The copy is checked.** `generer-skill --verifier` compares without writing and returns 0 when the installed skill is identical.
- **The Hermes home is out of reach.** The generator refuses to write under the Hermes root, symbolic links resolved: installing the skill in a profile is a separate act.
- **The contract checks itself.** The loader requires steps 1 to 12 in order, gates P0 to P9 in order, each gate naming the test that makes it refuse, and each gate from P1 to P9 held at least by the hook. Before it checks a step output or generates the skill, `empire patron` compares the instance's settings with the contracts; an inconsistency returns 2 and names the settings keys at fault.

## The 12 steps

You go down Understand and Decide, then back up Organize, Conduct and Conclude. Gate P9 leads back to the classification of the next quest.

| Movement | Step | Output | Gate | Closed by |
| --- | --- | --- | --- | --- |
| Understand | 1 Classify | the classification sheet | P0 Routing | the orchestrator |
| Understand | 2 Frame | the mission order | P1 Mission understood | the orchestrator; the principal, in a campaign |
| Understand | 3 Inventory | the state of resources | none | |
| Understand | 4 Reconnoitre | the fog map and its sourced notes | none | |
| Decide | 5 Arbitrate | the gaps register | P2 Needs arbitrated | the orchestrator; the principal, if money or a sensitive access is at stake |
| Decide | 6 Choose | the decision record and its line in the register | P3 Option chosen | the orchestrator; the principal, in a campaign and for anything without return |
| Organize | 7 Plan | the plan and its draft cards | P4 Plan verified | the controller |
| Organize | 8 Prepare | the launch checklist | P5 Ready | the pilot general; the orchestrator, who checks the list |
| Conduct | 9 Execute | the deliverables and their proofs | P6 Proof | a script |
| Conduct | 10 Verify | the verdict | P7 Review | the controller, on another model family |
| Conclude | 11 Deliver | the delivery report | P8 Acceptance | the principal |
| Conclude | 12 Close | the debrief and the recorded lessons | P9 Closure | the orchestrator |

Each step's contract names its questions, its output file and fields, its rules and its gate. Step 1, for instance, asks whether damage is under way, whether a playbook covers the case, which terrain, what cannot be undone, which level, who owns the result, which tolerances and review intensity, and which deadline. Each act without return becomes a gate for the principal.

## The 4 levels

The level is set at classification. The closure hook requires only the gates of the card's level.

| Level | Steps played | In one line | Gates | Means |
| --- | --- | --- | --- | --- |
| Flash (`eclair`) | 9, 10, 12 | 12 | P6 | one general, no root card |
| Quest (`quete`) | 1, 2, 4, 9, 10, 11, 12 | 3, 5 | P1, P6, P7, P8 | one general and the controller |
| Operation (`operation`) | all 12, the sixth lightened | none | all | one or two generals, soldiers |
| Campaign (`campagne`) | all 12, replayed at each milestone | none | all; P1, P3 and P8 kept by the principal | several generals, a root card, a full file |

A step played in one line returns `etape`, `niveau`, `sources` and `une_ligne:` instead of the step's own fields.

## Five activities that run throughout

- **Follow.** Each executor keeps its current estimate; the orchestrator reads it at fixed times without asking again.
- **Keep the registers.** Questions, gaps, risks, decisions, changes, problems, lessons; one writer per register.
- **Manage changes.** Any request that touches the scope is logged, then decided. Nothing changes in passing.
- **Escalate by exception.** Each one works within its tolerances and raises only what will break them, through alert levels N1 to N5.
- **Go back to the source.** Each deviation opens a problem record, closed only when its cause is treated.

## How a card plays a step

1. **The card names its step.** A YAML header at the top of the card's body: `patron: {etape: 4, niveau: operation}`. The orchestrator writes it when it creates the card. The card's step and level win over what the output says: the executor does not choose its own control. A malformed header refuses the closure; it is never read as a card outside the template.
2. **The executor fills the template.** It copies `skills/patron/templates/etape-NN-<name>.yaml` as the frontmatter of a Markdown file and fills each field. At least one source; a path must exist; a URL keeps its scheme. The mandatory tools of the context are declared under `outils:`, each with its trace.
3. **The form is checked by code.** `empire patron controle-etape <file>` returns 0 when the output is accepted, 1 when it is refused, with one gap per line, and 2 on a usage error. The output is short, made for an agent: a verdict line, at most `patron.sortie_lignes_max` gaps (10 by default), then a pointer to the journal that keeps the detail. `empire patron controle-carte <fog map>` checks the completeness of the fog map the same way.
4. **The card closes in one form.** `kanban_complete` or `kanban_request_review` with `artifacts: [<output path>]` and `metadata: {patron: {etape: N, sortie: <output path>}}`, the same path in both. Hermes deletes the card's scratch workspace at closure and keeps only what `artifacts` names, so the closure gate refuses an output left there without being listed. See [Gates](gates.md).

## What `controle-etape` checks

- Fields present, not empty, within their allowed values; sources attached.
- The contract's rules, written as data and read by a table of 25 rule types.
- The tools that the context makes mandatory. The toolbox lists 67 tools, each tied to its steps; the threshold at which each becomes mandatory is a setting, `patron.outils_obligatoires_des`.
- The bounded loop: a feedback loop stops after 3 rounds (3 at P4 too, `patron.p4_tours_max`), then goes back to the orchestrator. An output at a gated step declares its `tour`, 1 on the first pass.
- The fog map, at the gates set in `patron.controle_carte_portes` (P2 and P4 by default).
- Two mentions block any output: `à préciser` and `[NEEDS CLARIFICATION]`.

## Three outputs with their own form

- **"Impossible, here is why."** Instead of bending a rule in silence, an output may carry `etape`, `niveau`, `sources` and `impossible: {raison, preuve}`, without the step's fields. Attached like any output, it is penalized neither by the closure gate, nor by the observer, nor by the rerun.
- **Handover.** At the steps of `patron.fin.etapes` (9 and 12 by default) and the levels of `patron.fin.niveaux` (quest, operation, campaign), the output carries `passation`: its state, what changed, the files changed, how it is checked, how to resume, the residual risk.
- **Soldier brief.** `skills/patron/templates/brief-soldat.yaml` turns into a Hermes `delegate_task` call: the objective becomes `goal`, the output format `output_schema`.

## The template at the board

The `empire` plugin also holds the template when cards are created and closed:

- `kanban_create` of a templated card requires its end contract, whole, in the first 2000 characters;
- a card whose parent is a templated step 1 card is allowed only after a complete classification sheet;
- `kanban_complete` of a templated card is judged outside the executor: without any action in the session, it is refused;
- `delegate_task` from a templated card requires a goal and an `output_schema` for each task.

## Limits

- **Form, not substance.** `controle-etape` judges the form. The substance is for the controller and the goal-mode judge; you need both.
- **French inside.** The skill, its references, the templates, the field names and the command output are in French.

The generated skill itself is [`skills/patron/SKILL.md`](../../skills/patron/SKILL.md), with one reference page per step under `skills/patron/references/`.

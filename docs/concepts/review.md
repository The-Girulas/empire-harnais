# Review

The one who does the work does not judge it. In an instance built on the harness, a separate profile, the controller (`profils.controleur`, `controleur` in the example), judges the work of the generals and produces nothing itself. The harness holds what Hermes does not: how much of each kind of work is reviewed, what the controller receives, and the shape of its verdict.

The detailed notes, in French: [`docs/controle.md`](../controle.md), [`docs/adverse.md`](../adverse.md) and [`docs/banc.md`](../banc.md).

## Independence by construction

- **Another model family.** The family of a model is the prefix of its identifier before the first slash. `modeles.controleur` must belong to another family than `modeles.executants`; a controller of the executors' family is refused, named. While it is null, the controller is reported as "not chosen": the module chooses no model.
- **Never the author's reasoning.** The review packet keeps only five fields: `revue`, `carte` (id, title, body), `artefact`, `preuves` and `grille`. Any other input field is dropped, and what the author wrote outside the card body never enters.
- **Never the author as reviewer.** No entry of a review plan names the card's author, and the sampling routine never hands the controller a card that the controller itself holds.
- **Read-only proofs.** When the controller replays proofs in its Docker container, relief refuses any host mount in write mode for its profile.
- **Its gates.** In the example settings (`patron.gardiens`), the controller alone holds gates P4 and P7, and the human principal alone holds P8. See [gates](gates.md).

## How much is reviewed: intensity

Each card carries a control sheet in the YAML header of its body, next to `patron:`: a category (a key of `controle.intensite_defaut`), an optional intensity from 0 to 3, whether it is in the danger zone, and one non-empty justification per criterion of `controle.criteres_intensite`. A criterion without text makes the sheet "intensity not justified"; an unknown category is refused, named.

The sampling rules:

- intensity 0 outside the danger zone: never sampled;
- intensity 1 outside the danger zone: `controle.echantillon` cards per general;
- danger zone, intensity 0 or 1: `ceil(controle.zone_dangereuse × n)` of the n cards;
- intensity 2 or 3: not sampled; its review goes through gate P7;
- a sheet that is missing, unreadable or not justified: sampled, and named.

The same seed gives the same draw. Without `--graine`, the seed comes from the system and the plan records it.

## Probation

Each general is in one of four states: `normal`, `renforce`, `reduit` or `arret`. A new general starts at `controle.intensite_initiale_general` (`renforce` in the example). The thresholds are those of `controle.passage`. No sequence of batches leaves `arret`.

The state changes the draw: under `renforce`, every intensity 1 and danger-zone card of that general is sampled; under `arret`, every intensity 0 or 1 card is. The history is an append-only JSONL file, never rewritten, and the state is replayed from the general's first line.

## The sampling routine

```sh
python profils/default/scripts/controle/echantillonner.py \
  --config empire.yaml --db <kanban.db> --board <slug> \
  --curseur <cursor.json> --historique <history.jsonl> --consignes <folder> \
  [--graine <n>] [--executer] [--verdict <verdict.json>]
```

- **Dry by default.** Without `--executer`, it prints its plan as JSON (seed, sampled cards, packets, commands) and writes nothing.
- **`--executer`** records each packet, creates one review card per sampled card with `hermes kanban create`, assigned to the controller profile, with the idempotency key `revue-<id>`, then moves the cursor. A second pass over the same database samples nothing more.
- **Read-only.** The `kanban.db` opens with `mode=ro`.

It creates a new card instead of using `request-review`, because Hermes only sends a `running` or `ready` card to review: a finished card cannot enter.

## The packet and the verdict

- A text file enters the packet by its content; any other file by its path and SHA-256. The recorded bytes are exactly those that `--body-file` receives.
- A packet with a value that matches `secrets.motifs` is neither recorded nor sent; the refusal names the field, never the value.
- The verdict is `{revue, carte, general, statut, constats}`. The status is one of `revue.statuts`: `passe`, `ecarts`, `humain_requis`. Each finding carries a `severite` (`revue.severites`, P0 to P3), the finding itself, its `preuve` and its `cause`. "No finding" is valid.

## Full and adversarial review plans

For a card of intensity 2 or 3, the review plan lists reviewers, or returns `humain_requis` with its reason:

- intensity 3 with the adversarial layer active: `controle.adverse.relecteurs_min` adversarial entries, from another family than the executors when `controle.adverse.autres_familles` is set;
- otherwise, for code, one entry per axis; for a client deliverable, one entry per role; without a kind, one entry, the controller.

## Blind selection

When two versions of a deliverable exist, both are shown with the request and the sources under two neutral labels, drawn from a seed. The packet carries only the deliverable of each version: no author, profile, model or trajectory. The label map is returned separately, never in the packet. The tie-break follows the fixed order of `controle.selection_aveugle`: the first criterion that is not equal decides; all equal gives "equal".

## Adversarial review of a sensitive card

On a sensitive card, the executor prepares, the controller objects, the executor answers and fixes, for `adverse.tours` rounds (default 2). Then the file and the objections not lifted go to the human principal for a go. Everything goes through the card and its comments; the harness starts no model.

- **Markers** in comments, each read from its own author only: `[sensible:<motif>]` in the first 2000 characters of the body, `[objection:<id>]` and `[levee:<id>]` from the controller, `[reponse:<id>]` and `[adverse:dossier]` from the executor.
- **Phases**: `hors`, `preparation`, `objection`, `reponse`, `dossier`, `go_demande`, `go_donne`. `empire adverse etat` returns the phase and the next actor.
- **The go gate.** On `kanban_block` with `needs_input` for a sensitive card, the `empire` plugin refuses until the phase is `dossier` and the executor has posted the current file. It never raises.
- **Without a terminal**, a profile uses the `empire_adverse` tool that the `empire` plugin registers (see [plugins](../reference/plugins.md)).

## The bench: testing the controller itself

The controller's bench is a set of cases with a known verdict, the one a good controller returns. Its commands start no `hermes` command and no model call; the only process they start is `git`.

- Cases are split into a visible part and a hidden part. Each hidden case carries a canary phrase, and no visible file does. No output ever carries the text of a case or of a canary phrase: identifiers, paths, counts and SHA-256 fingerprints only.
- `empire banc rejouer` scores a candidate doctrine against the verdicts it obtained. A tripwire first refuses a candidate that contains a phrase of the hidden part.
- A candidate is adopted only strictly above the best adopted score; at equal or below, it is set aside. The version set aside, or the one replaced, is committed to an archive repository, and nothing is ever removed from it.

## What is not established

- The recorded packet proves what the harness sends, not what the model receives.
- Hermes cannot review a finished card through `request-review`, and has no review sampling of its own: hence the new review card.

## Read next

- [Gates](gates.md): where P4 and P7 are held.
- [Ledgers](ledgers.md): the problem records and lessons that follow a review.
- [Event stream](event-stream.md): the `adverse` lines.

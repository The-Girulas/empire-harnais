# Event stream

The event stream (`flux`) is the harness's record of what happened: one JSON line per event, in one file per day, `<chemins.flux>/YYYY-MM-DD.jsonl`. It is content-free by construction. A line says which profile, card, gate, tool or model was involved, with what status, duration, tokens and cost. It never says what was written, asked or answered.

The modules that read it back (the spend and budget of the evaluator, the crisis log, the traceability replay) therefore never see a conversation or a secret.

## The fields

A line carries only these 16 fields, absent rather than empty:

`ts` (ISO 8601 with a timezone), `profil`, `board`, `carte`, `etape`, `porte`, `type`, `statut`, `duree_ms`, `outil` (the tool name only, never its arguments), `modele`, `fournisseur` (the provider of a model call), `tokens_entree`, `tokens_sortie`, `cout_usd`, `source`.

`type` and `source` are required. The writer orders the fields as above.

## What can never enter

`empire_harnais.flux.ecrire(evenement)` is the only write path. It refuses the whole event, naming each faulty field, for:

- a field outside the list;
- a text value that is not a short identifier: no space, no slash, at most 128 characters (a model name may carry one slash, as in `provider/model`);
- a number that is negative, not finite, or a boolean; an integer field given a float;
- a `ts` that is not ISO 8601, or has no timezone;
- any text value that matches one of the secret patterns of `secrets.motifs`, or that names the personal folder (`chemins.personnel`).

The stream folder itself may not sit under the personal folder.

## How a line is written

The event is validated, then appended to the file of its own date under an exclusive lock taken on that file (no lock file beside it), plus a thread lock for hooks in the same process. Several profiles in one process, and several processes, therefore produce whole lines.

## Who writes what

Each line names its `source`. The contract table in [`docs/INTERFACES.md`](../INTERFACES.md), section 6, lists every source with its `type` and `statut` values. A new source is added there before it is written. The main groups:

| Source | Written by | What it records |
| --- | --- | --- |
| `post_tool_call`, `subagent_start`, `subagent_stop`, `on_session_finalize` | the `empire-observateur` plugin | a tool call and its status, a sub-agent start and end, a session end |
| `post_api_request` | the `empire-observateur` plugin | a model call: model, provider, tokens, duration |
| `post_approval_response` | the `empire-observateur` plugin | a human or automatic approval answer, granted or blocked |
| `task_events` | the board reader | a card state change, read from the Hermes Kanban |
| `pre_tool_call` | the `empire` plugin, the [gates](gates.md) | a blocked call, with the gate that blocked it |
| `irreversible` | the `empire` plugin | an irreversible call blocked or permitted, and why |
| `observateur` | the end-of-card observer | a closure without its artefact, a card blocked after repeated stale runs |
| `adverse` | the go gate of the adversarial [review](review.md) | a go request refused or passed on |
| `carnet` | the logbook (see [ledgers](ledgers.md)) | a logbook written or refused, a compaction |
| `gardes`, `gardes_forge` | the `empire` plugin | a call blocked by one of the eight card guards, or by the Hermes configuration guard |
| `amadeus_suivi`, `amadeus_vigie`, `amadeus_relais` | the orchestrator's routines | an alert and its level, `N1` to `N5` |

## The observer plugin

`empire-observateur` registers seven hooks: `post_tool_call`, `subagent_start`, `subagent_stop`, `on_session_finalize`, `post_api_request`, `post_approval_response` and `on_kanban_dispatch_tick`. It only observes: no hook returns a value, none blocks, and each error is logged without breaking the session.

From a hook payload it keeps names and numbers only. For a model call it reads `model`, `provider`, `usage` and `api_duration`, never the response text. Hermes gives no cost in that payload, so the plugin computes `cout_usd` from the token categories and a price table; a model without a price gets no cost, never a zero.

If the plugin cannot set itself up (harness not found, a setting refused), it registers seven fallback hooks that block nothing and write nothing, and say so in the log. The stream of that session is lost, except the card state changes, which the next healthy tick reads back from the board.

## Reading the board

Hermes records each card change in the `task_events` table of its Kanban database. The board reader:

- opens the database read-only (`mode=ro`), never for writing;
- keeps one cursor per board, under a lock, on the last `task_events.id` it handled, so a second read writes nothing twice;
- keeps a witness of that event (card, kind, date), so a board recreated at the same path is reported as an anomaly instead of being read from the old cursor;
- never reads the payload contents (`summary`, `reason`, `error`, `worker_output`).

With the plugin enabled on the profile that runs the board dispatcher, the hook `on_kanban_dispatch_tick` runs the board reader and the end-of-card observer at each tick, with no model call. A board archived since the last pass is read to its end in its archive.

## Commands

```sh
empire flux ecrire --evenement '<json>'        # write one event through the single writer
empire flux verifier <YYYY-MM-DD.jsonl>...     # check the fields of stream files
empire flux kanban [--board <b>] [--db <copy>] [--initialiser]   # report card state changes
empire flux couts-cron --db <state.db copy>    # the cost of cron sessions, read-only
```

Exit codes: 0 accepted, 1 refused, 2 usage error; `--json` returns the same result as JSON.

## Known limits

- **Cron session cost.** Hermes emits no session-end hook for cron runs, so their model, tokens and session cost never reach the stream through that hook. `empire flux couts-cron` reads them from a `state.db` copy instead.
- **Approval refusals with nobody present.** In cron, in single-query runs (each board worker) and on platforms with no human, Hermes refuses without emitting the approval hook. The refusal of `execute_code` is still recognized in the tool result and written as `bloque`, and so is a refusal whose error message opens with the `BLOCKED` prefix of Hermes' refusal templates. An approval still pending is not a refusal: it stays `erreur`.
- **The profile of an event without a run** comes from the card's assignee at read time, not at event time: after a reassignment, older unread events carry the new assignee.

## Read next

- [Ledgers](ledgers.md): the records that are kept by name, with one writer each.
- [Plugins](../reference/plugins.md): how to install the observer plugin on a profile.
- The French notes [`docs/INTERFACES.md`](../INTERFACES.md) (section 6, the contract) and [`docs/evaluateur.md`](../evaluateur.md) (cost and budget).

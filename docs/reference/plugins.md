# Plugins

The harness reaches inside Hermes through three plugins, under `plugins/`. Each is a general Hermes plugin: a folder with a `plugin.yaml` and a `register(ctx)` function, enabled per profile in `plugins.enabled`. Their code stays thin; the logic lives in the package `empire_harnais`.

| Plugin | Version | What it does |
| --- | --- | --- |
| `empire` | 0.4.0 | the gates and the guards of tool calls, the irreversible gate, the end-of-card observer, and the `empire_adverse` tool |
| `empire-observateur` | 0.2.0 | the [event stream](../concepts/event-stream.md): one content-free line per event |
| `orion` | 0.1.0 | the back end of the dashboard page |

The detailed notes, in French: [`docs/portes.md`](../portes.md) (the gates, the plugin settings and the installation) and [`docs/INTERFACES.md`](../INTERFACES.md), section 8 (the hooks).

## `empire`

### The order of its callbacks

The manifest declares nine hook kinds: `pre_tool_call`, `kanban_task_completed`, `transform_tool_result`, `post_api_request`, `post_tool_call`, `post_auxiliary_call`, `post_gateway_admission`, `post_compaction` and `pre_llm_call`. Under them, `register()` installs 22 callbacks, always in the same order, because order matters: Hermes calls every `pre_tool_call` callback and keeps the first valid block, in registration order. A `pre_tool_call` callback that raises blocks too.

| Rank | Hook | What it does |
| --- | --- | --- |
| 1 | `pre_tool_call` | the [gates](../concepts/gates.md), wrapped by the relaunch: a refused closure counts on the card; the first time, a relaunch with the reason; after that, the card is blocked for a human and an alert goes to the orchestrator's watch |
| 2 | `pre_tool_call` | the irreversible gate: an irreversible action class without a go is blocked |
| 3 | `pre_tool_call` | the orchestrator's write gate: in the orchestrator profile, `write_file` and `patch` pass only toward its permitted zone |
| 4 | `kanban_task_completed` | the end-of-card observer, then the card born from classification for each irreversible act |
| 5, 6 | `pre_tool_call`, `transform_tool_result` | the per-write diagnostics of three domains: the content before, then the new gaps joined to the result; never a refusal |
| 7 | `pre_tool_call` | the read gate: for a general, any tool that takes a path is refused under the personal folder or the hidden part of the bench |
| 8 | `pre_tool_call` | the go gate of the adversarial [review](../concepts/review.md), on `kanban_block` only |
| 9 | `post_api_request` | the budget watch: one warning comment on the card at the threshold; blocks nothing |
| 10, 11 | `pre_tool_call`, `post_tool_call` | the eight plugin guards, and the count of the actions of the worker's card |
| 12 | `pre_tool_call` | the Hermes configuration guard: `write_file` and `patch` refused under the Hermes home for the guarded profiles |
| 13, 14 | `pre_tool_call`, `post_tool_call` | the template reminders: the end contract of a templated card, the full classification sheet before a child card, the closure metadata, the brief of each delegated task |
| 15 | `post_tool_call` | the coordination line, when the orchestrator closes a card it handled itself |
| 16, 17 | `post_auxiliary_call`, `post_gateway_admission` | the cost of auxiliary model calls, and gateway admissions |
| 18 to 20 | `post_compaction`, `transform_tool_result`, `pre_llm_call` | the logbook reminder, joined once after a context compaction |
| 21 | `pre_tool_call` | leaving crisis mode toward its first mode is sent to Hermes' own human approval |
| 22 | `transform_tool_result` | after a write to a facts ledger named in `citations.registres` (none by default), its quotes are checked again and a refusal is joined to the result |

After its hooks, the plugin registers one tool, `empire_adverse` (tool set `empire`): the instructions and the file of the adversarial review, for a profile without a terminal. It reads the worker's card read-only and never raises. A `ctx` without `register_tool` gets the same hooks and no tool.

### When it cannot set itself up

Nothing in `register()` comes before its `try`: a `register()` that raises installs no hook, and Hermes would then let everything through. So when the harness does not load, a setting is refused, or `ctx.get_config` raises, the plugin installs fallback hooks instead:

- the gates close: a card outside the template still passes, because it is first read through Hermes alone; a card that is unreadable, unknown or templated is refused;
- the irreversible gate lets through only the safe tools and those that Hermes' own approvals hold;
- the write gate refuses `write_file` and `patch` in every profile;
- the end-of-card observer says so in the log at each closure, and `empire observateur relire` catches up later;
- each other callback has its own fallback; the ones that block nothing do nothing.

## `empire-observateur`

It registers seven hooks: `post_tool_call`, `subagent_start`, `subagent_stop`, `on_session_finalize`, `post_api_request`, `post_approval_response` and `on_kanban_dispatch_tick`. It only observes: no hook returns a value, none blocks, and an error is logged without breaking the session.

Enabled on the profile that runs the board dispatcher, its tick hook runs the board reader and the end-of-card observer at each tick, with no model call. On another profile, that hook receives nothing.

If it cannot set itself up, it registers seven fallback hooks that block nothing, write nothing to the stream, and say so in the log once per hook.

## `orion`

The back end of a dashboard page. Its `register()` installs nothing. Hermes mounts its dashboard API, which has three routes: `GET /instantane` (the snapshot of the instance's sources), `GET /source/{nom}` (one source) and `POST /demande` (a request, which becomes a card assigned to the orchestrator). The Desktop page, `desktop/plugin.js`, reads only `GET /instantane`. When the harness fails, the API answers 503 with the type of the error only, never its text; an unknown source answers 404, and a refused request 422 with its reason.

The same snapshot is available on the command line: `empire orion instantane` and `empire orion comparer`.

## The plugin settings

`empire` and `empire-observateur` read two settings from the profile's `config.yaml`, under `plugins.entries.<plugin>.settings`, when `register()` runs, that is when the plugin is enabled:

| Setting | Value | If missing |
| --- | --- | --- |
| `empire_config` | an absolute path (or `~/...`) to `empire.yaml` | the instance file, `~/.config/empire/empire.yaml` |
| `harnais_src` | the `src` folder of the harness repository, or of a copy | the installed package, then `EMPIRE_HARNAIS_SRC`, then a default checkout path |

Never `./empire.yaml` of the current folder, and never `$EMPIRE_CONFIG`: in a gateway, the environment belongs to the whole process, not to one profile. A relative, empty or non-text `empire_config` is refused, and the plugin installs its fallback hooks. If the named file is missing, the gates and the irreversible gate close, and the observer and the stream write nothing.

`harnais_src` is needed only when the package is not installed in the gateway's environment. If set, it must be the origin of the harness already loaded in the process.

## Installing on a profile

Try it first on a trial profile, then profile by profile. Before enabling `empire`, the target `empire.yaml` declares `irreversible.classes_instance` (`[]` when no plugin tool needs guarding); otherwise every plugin tool outside `irreversible.outils_surs` is blocked. `empire irreversible table --config <empire.yaml>` must return 0.

Four rules, each drawn from the installed Hermes code:

1. **The profile's own folder.** Hermes looks for a profile's plugins under `<home>/plugins`: `~/.hermes/profiles/<profile>/plugins/`. `~/.hermes/plugins/` belongs to `default` alone.
2. **Copy with `rsync`, or install from the commit.** `hermes plugins install` reads a bare path as a GitHub `owner/repo` shortcut. The form `file://<repository>#plugins/empire` works and clones the last commit, not the working tree.
3. **Set before you enable.** `plugins enable` loads the plugin at once, and `register()` reads its settings then. A `config set` made afterwards reloads nothing.
4. **`-p <profile>` on every command.** Without it, the command targets the sticky profile, or `default`.

```sh
P=<profile>                                  # a trial profile first
HARNESS=<your clone of empire-harnais>
CONFIG=~/.config/empire/empire.yaml          # an absolute path
# 0. The instance is valid and declares its table.
uv run --project "$HARNESS" --no-sync empire config verifier "$CONFIG"
uv run --project "$HARNESS" --no-sync empire irreversible table --config "$CONFIG"
# 1. The plugins in the profile's folder.
mkdir -p ~/.hermes/profiles/$P/plugins
rsync -a --delete --exclude __pycache__ "$HARNESS/plugins/empire" "$HARNESS/plugins/empire-observateur" \
  ~/.hermes/profiles/$P/plugins/
# 2. The settings, BEFORE enabling.
for PL in empire empire-observateur; do
  hermes -p $P config set plugins.entries.$PL.settings.harnais_src "$HARNESS/src"
  hermes -p $P config set plugins.entries.$PL.settings.empire_config "$CONFIG"
done
# 3. Enabling: each command reloads this profile's plugins only.
hermes -p $P plugins enable empire
hermes -p $P plugins enable empire-observateur
# 4. The check.
hermes -p $P plugins list --plain --no-bundled
```

No host restart is needed: each board run is a fresh worker process that reads the profile's plugins again, and `hermes -p <profile> gateway restart` does not reload plugins. Only `plugins enable`, `disable` and `install` do.

To try an activation: a `kanban_complete` without its artefact on a templated card of a trial board. Expected: the refusal in the tool result, the `empire-portes` comment on the card, and a `porte` line in the stream.

**Status.** These steps are those of the reference instance, where each profile received the plugins one at a time. A fresh installation on a new Hermes, starting from a single orchestrator, is not yet proven end to end.

## One gateway, several profiles

A multiplexed gateway serves several profiles in one process: one plugin manager per home, but `sys.path`, `sys.modules` and the package `empire_harnais` are shared.

- The gates and the stream keep their settings in an instance created by each `register()`, so per profile. The irreversible gate and the end-of-card observer store theirs per home. Two profiles of the same process each judge with their own `empire.yaml`.
- One harness per process: the first `harnais_src` loaded serves every profile. A profile whose `harnais_src` names another folder gets the fallback hooks, with the cause, instead of running silently on its neighbour's harness.
- Never set `plugins.load_timeout_seconds` to 0 on a profile that carries these plugins.

After `plugins disable`, or after a profile is deleted, the harness stays loaded in the gateway until each process restarts, and the Desktop back end is not told of a `disable`: its hooks survive there.

## Read next

- [Gates](../concepts/gates.md) and [guard](../concepts/guard.md): what the callbacks judge.
- [Event stream](../concepts/event-stream.md): what the observer writes.
- [Architecture](../architecture.md).

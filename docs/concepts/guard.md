# The guard

Three layers keep agents, and the operator's own sessions, from writing where they should not:

1. **The write guard** (`empire garde`) judges a shell command or a file write before it runs: from a Claude Code session, from a `hermes` command, or for a card assignment.
2. **The plugin guards** judge the tool calls of Hermes agents, inside the `empire` plugin: eight checks on cards and writes, and a guard on the Hermes configuration.
3. **The irreversible gate** holds the tools of guarded action classes until a go.

None of them replaces the others. The French notes are [`docs/garde.md`](../garde.md) and [`docs/irreversible.md`](../irreversible.md).

## The write guard

The guard holds the rule of the explicit target. It is deterministic: it reads the command, it does not run it, and it calls no model.

### What it refuses

| Refusal | Code | Lifted by an authorization? |
| --- | --- | --- |
| A write in a profile in service (`garde.profils_en_service`); the folder of `default` is the Hermes root | `profil_en_service` | yes |
| A write in the root Hermes configuration, `config.yaml` at the Hermes root | `config_racine` | yes |
| A write in the startup services (launchd folders), or `launchctl` beyond reading | `services_demarrage` | yes |
| A write in the crontab, by `crontab` beyond `-l` or by its files | `crontab` | yes |
| A write on a folder that contains a protected zone | `ancetre_protege` | only by a target that covers it |
| A write in the guard's own authorization folder | `autorisations` | never |
| A `hermes` write that does not name its profile (`-p`), or a card that does not name its board (`--board`) | `cible_implicite` | never |
| A production card assigned to a trial profile (suffix `-essai`) or a parked one (`gateway.parked`) | `carte_profil_essai`, `carte_profil_gare` | never |
| `kanban specify` or `decompose` on a production board: they call a model, and `decompose` picks assignees | `board_production_modele` | never |
| Removing or renaming a production board | `board_production_gestion` | never |
| An unknown command that names a protected zone without a readable path | `mention` | never |
| An unreadable command (an open quote, an unknown variable as target) that touches a protected zone | `illisible` | never |

Reading is allowed everywhere. A refusal names its target and goes to the journal. When the guard cannot tell whether an unknown command reads or writes, the refusal says how to read instead: `cat`, `grep`, `head`, `tail`, `stat`, `diff`, `cmp`, `awk` without redirection or `system`, or the read tool.

### How it reads a command

The guard reads the shell text by the rules of Bash and zsh: heredocs and quoting, redirections, subshells, `cd`, `xargs` and `find -exec`, leading variable assignments, prefixes such as `env` and `sudo`, interpreters that read their program on standard input, and the options of `sed`, `perl`, `sqlite3`, `git`, `patch` and `gitleaks` that write a file or run a program. A reading tool used with an option that writes is judged as a write.

### Authorizations

An authorization is one YAML file per relief or change sheet, in `garde.dossier_autorisations`:

```yaml
fiche: relief-of-a-profile        # the relief or change sheet it serves
cibles:                           # what it opens
  - profil:<name>                 # a profile in service, its whole folder
  - config_racine                 # the root Hermes configuration
  - services_demarrage            # launchd services
  - crontab                       # crontab and its files
  - <a path>                      # or a path, and everything under it
echeance: 2026-11-02T18:00:00+01:00   # a bare date lasts to the end of that day
motif: why                        # optional
commande: "hermes -p <name> config set <key>"   # optional: only this command
```

- **Time-boxed.** Past its deadline it lifts nothing; the refusal then says which sheet expired.
- **Narrow.** With `commande`, it covers only a write made by a simple command whose words start with those words. A redirection, a Write, an Edit or any other command stays refused.
- **Out of the agent's reach.** The guard refuses any write in its own authorization folder, and no authorization opens that folder: the guarded agent cannot authorize itself. A human deposits the file.
- `empire garde autorisations` lists the valid, expired and rejected files. A malformed file is worth nothing.

### The journal

One JSON line per verdict, appended under an exclusive lock, so several sessions can share it. It keeps the adapter, the tool, the verdict, the reasons, the authorizations used, a summary made of known words only, and a 16-hex-digit SHA-256 of the command to find it again. Never the command itself, a prompt, a free argument or a file's content: any unknown word becomes `?`. A test checks that a marker word passed as a prompt, a title, an assignee or a subcommand appears nowhere in the journal.

### Commands

| Command | What it does |
| --- | --- |
| `empire garde crochet-claude` | the Claude Code `PreToolUse` hook: JSON on standard input |
| `empire garde hermes -- <argv>` | judges, then runs `hermes <argv>`; refused, it runs nothing; `--a-blanc` judges only |
| `empire garde verifier-bash "<command>"` | would this Bash command be allowed? |
| `empire garde verifier-chemin <path>...` | would a write on these paths be allowed? |
| `empire garde carte <board> <assignee>` | may a card of this board go to this profile? |
| `empire garde autorisations` | the authorizations: valid, expired, rejected |
| `empire garde etat` | SHA-256 fingerprints of each profile in service, before and after an act |

`--config` goes before the action: `empire garde --config <file> verifier-bash "<command>"`. The exit codes are 0 accepted, 1 refused, 2 usage error, with one exception: `crochet-claude` returns 2 on a refusal, the only code Claude Code reads as a block, and it has no `--json`.

`empire garde etat` fingerprints `config.yaml`, `SOUL.md`, `plugins` and `skills` of each profile in service. Secret files are never opened: only their size, date and mode count. `--comparer <before.json>` returns 0 when nothing changed and 1 with the differences named.

### As a Claude Code hook

`python -m empire_harnais.garde` loads only the guard: a broken module elsewhere in the package cannot stop it from judging. The French note gives the full hook entry. Its shape:

```json
{
  "matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
  "hooks": [{
    "type": "command",
    "command": "PYTHONPATH=<frozen export>/src EMPIRE_CONFIG=<empire.yaml> <python> -P -s -m empire_harnais.garde",
    "timeout": 10,
    "onFailure": "block"
  }]
}
```

`-P` keeps the session's current folder out of `sys.path`, so an `empire_harnais/` or a `yaml.py` lying there cannot replace the guard; `-s` drops the user site. The note recommends running the guard from a frozen export of a commit, with its own interpreter, rather than from a working tree.

### When something breaks

- A missing or invalid `empire.yaml` gives the guard's own defaults, which protect production, and a warning in the journal. The guard does not block everything, which would prevent repairing the file.
- Any error while judging refuses the call.

### What it does not hold

The guard is a net against mistakes, not a prison.

- **What it cannot read.** The content of a script run by an interpreter, the user's shell aliases and functions, a variable set in an earlier tool call, a program that a reading tool launches from a configuration written earlier.
- **Hermes agents' tool calls.** That is the plugin's job (below, and [Gates](gates.md)).
- **Assignments made by Hermes itself**, without any tool call: the triage decomposer, the dispatcher's default assignee.
- **Itself.** Its own settings, its code, its frozen export and its interpreter are not protected by it.
- **Known routes it accepts.** `uv run -`, `uv tool run` and `npm exec` fed on standard input; `caffeinate` read as a prefix with a value; `git apply --unsafe-paths` fed on standard input; `git status` on a repository under the Hermes root, which rewrites its index; `sqlite3 -readonly` on a live database, which still writes its `-shm`; `ssh localhost`. Each is written down in the French note with its reproduction. For the project's own sessions, the note relies on Claude Code's native sandbox to hold them.

### The `hermes` environment

`empire garde hermes` judges the command but passes the caller's environment to `hermes` unchanged, `HERMES_HOME` and other `HERMES_*` variables included. The harness's own launchers do more: the relief, the controller's sampling routine, the signal launcher, the observer, the playbook executor, Pulse, the routine relays and profile creation each build a copy of the environment with no inherited `HERMES_*` variable and `HERMES_HOME` pinned to the profile they target. They also treat the two messages of Hermes' profile fallback ("profile override failed", "Saved profile ... no longer exists") as a failure, whatever the exit code.

## The plugin guards

Inside the `empire` plugin, eight checks run on agent tool calls. They never raise and answer fast: a Hermes callback that raises or runs late blocks the tool. In doubt, they refuse.

| Guard | What it refuses |
| --- | --- |
| `fin_sans_action` | closing your own card when no action was counted for it |
| `carte_finie` | changing or reopening a finished card; what follows is a child card |
| `revue_sans_controleur` | a review requested of anyone but the controller's profile |
| `blocage_sans_nature` | a block without one of Hermes' four kinds: `dependency`, `needs_input`, `capability`, `transient` |
| `ecriture_avant_p5` | before gate P5, a write outside the card's workspace |
| `skill_manage` | `skill_manage` from any profile but the allowed ones (by default the orchestrator and the controller) |
| `statut_hors_enumeration` | a field value outside its declared list (`gardes.enumerations`) |
| `carte_sans_intention` | a new card whose body lacks its intent: goal, end state, what is not done |

**The Hermes configuration guard.** For the profiles of `gardes_forge.profils` (by default the general named in `gardes_forge.general` and its trial clone; the example settings add the orchestrator), `write_file` and `patch` are refused under the Hermes root, except the board's workspaces: the Hermes configuration and its profiles change only through a relief. The module also builds patterns for Hermes' own `approvals.deny`, merged with those already in a profile's `config.yaml`: the `hermes` subcommands that write (`config`, `profile`, `gateway`, `cron`, `skills`, `plugins`, `update`, `setup`), and, for the orchestrator, a list of catastrophic commands such as erasing a disk, turning off system protections or deleting backups.

**The orchestrator's write zone.** In the orchestrator's profile, `write_file` and `patch` pass only toward the folders of `irreversible.zone_ecriture`; an empty zone lets nothing through. Even inside the zone, the personal register, the hidden part of the bench, the Hermes root, the guard's authorization folder, an anchored register, a nested git repository and any hidden name stay refused. The refusal says to hand the work over with `kanban_create`.

## The irreversible gate

A `pre_tool_call` hook of the `empire` plugin. Each native Hermes tool has an action class, or sits in the list of safe tools; the instance declares the classes of its own plugins' tools. Each class has an approver: the principal (an explicit go), `natif` (Hermes' own approvals already hold it) or `aucun` (audited after the fact). The last two pass the hook.

For a class whose approver is the principal, the call passes only on one of three, in this order:

1. the profile's **declared exception** (`generaux.<profile>.actions_sans_porte`), under its daily caps;
2. a valid **authorization** with the target `irreversible:<class>`;
3. a **`needs_input` card that the principal unblocked**.

Otherwise it is blocked. A call that launches a script of a guarded class through the terminal is judged as that class, without the profile's exception.

- **A go an agent cannot forge.** An authorization counts only if its file is a regular file owned by another Unix user than the agents, and writable by neither group nor others. The kernel holds the gate, not the text. The principal deposits it with `sudo install -o root -g wheel -m 0644`. This holds only while no agent has `sudo`.
- **No self-unblocking.** The hook refuses an agent's attempt to unblock, or to reschedule, a card that waits for the principal, when the call's text names that route; an encoded text escapes it. Only an `irreversible:deblocage` authorization allows it.
- **From classification to a card.** At the end of a templated step 1 card, each act listed in `irreversibles` becomes a card for the principal, born blocked in `needs_input`, with no assignee. No agent lifts it.
- **Fail closed.** Any failure of the judgment closes the gate. Without valid settings, or if the instance has not declared `irreversible.classes_instance`, every plugin tool that no class recognizes is blocked, except `irreversible.outils_surs`.
- **Every verdict on a guarded class** goes to the event stream, without content.

## Read next

[Gates](gates.md) for the hooks that hold the template, [Relief](relief.md) for the only way a profile in service changes, and the [configuration reference](../reference/configuration.md) for the `garde`, `gardes`, `gardes_forge` and `irreversible` keys.

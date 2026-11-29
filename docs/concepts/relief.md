# Relief

Relief (`empire releve`, French *relève*) updates a Hermes profile that is already in service, in place: its SOUL, its skills, its settings, its description and its routines. It is dry by default, it takes a git rollback point before the first write, and its undo checks the profile byte for byte against the state before.

Relief is how a recruited general enters service and how it changes afterwards. The Marshal, the orchestrator, never edits a profile by hand: it uses `empire creation creer` for a new profile, and relief for a profile in service.

The detailed note, in French, is [`docs/releve.md`](../releve.md).

## Where relief fits in recruitment

- **The orchestrator recruits through the harness.** It recruits or widens a general by the harness commands: `empire creation creer` for a new profile, dry first and then `--executer`; relief (`empire releve preparer`, then `appliquer`) for a profile in service. Never by hand in the Hermes configuration.
- **Two go decisions from the human principal.** One on the mission and what is out of scope, one on the accounts, keys and sensitive accesses. Without both, nothing is created or widened.
- **A new profile starts empty.** `empire creation creer <sheet>` reads a creation sheet of closed form, prints the steps dry, and runs them only with `--executer`. The native Hermes clone is not used, because it copies the `.env` of its source: the module creates an empty profile, then copies a closed list of files itself.
- **A profile in service is never replaced.** The recruitment playbook (`playbooks/recrutement-general.yaml`) says it is rebuilt in place, after an exam passed on its clone `<name>-essai`. Relief checks that proof: its first step requires the entrance exam and the demonstration proofs from the trial profile.

## The six steps

| Step | Command | What the harness does |
| --- | --- | --- |
| 1. Conditions | `appliquer` | checks the authorization, the exam and demonstration proofs, and that the trial profile exists |
| 2. Rollback point | `appliquer` | `hermes backup -o <relief>/sauvegarde --keep 0`; records the routines; commits the state before to git; takes the profile fingerprint |
| 3. Update | `appliquer` | lays the files (SOUL, skills, arm sheet); one `hermes -p <p> config set` per setting; `hermes profile describe <p> --text`; one `hermes cron` command per routine decision; checks that memory did not move; commits the state after |
| 4. Resume | `appliquer` | `hermes -p <p> gateway restart` (or a witness line); resumes the added routines marked `reprendre` |
| 5. Rollback | `defaire` | puts tracked files back to the bytes of the commit before and removes additions; puts routines back as before; restarts; compares byte for byte |
| 6. Trial profile | `cloturer` | after `controle.observation.apres_releve.duree` from the resume (48 h in the example `empire.yaml`): `hermes profile delete <p>-essai -y` |

```sh
empire releve preparer  <profile> --source profils/<profile>/   # checks; --executer writes the plan
empire releve appliquer <profile>                               # steps 1 to 4; --executer to act
empire releve defaire   <profile>                               # step 5; --executer to act
empire releve cloturer  <profile>                               # step 6, after the observation
empire releve liste     <profile>                               # the relief checklist
empire releve bloc      <profile> <profile> ...                 # several prepared reliefs, one block
```

The checklist itself is data (`src/empire_harnais/releve/liste.yaml`): each point has an identifier read by the code, and says whether the harness or the operator does it. Each operation is timed in `journal.jsonl`.

## Dry by default, the guard first

- Without `--executer`, nothing is written, neither in Hermes nor in the relief folder. The command states each operation and what the [guard](guard.md) thinks of it.
- Each write (a profile file, a folder created or removed in the profile, a `hermes` command, the relief folder) is judged by the guard first, then judged again just before it happens. Without a valid authorization, the command refuses and touches nothing.
- Exit codes: 0 accepted, 1 refused, 2 usage error; `--json` returns the same result as JSON.
- `--sans-redemarrage` writes `hermes -p <profile> gateway restart` to the journal without running it, for an isolated Hermes where the gateway is off limits.

## The relief manifest

An update is prepared under `profils/<name>/releve.yaml`: the proofs of step 1, the files to copy, the settings for `config set`, the description, and one decision per existing routine (`garder`, `modifier`, `pause`, `ajouter`, and `supprimer`).

The manifest is refused, with its reason, for:

- an absolute path, `~` or `..`; a file missing from the source; a secret, even deep in a folder listed under `fichiers`;
- `memories/`, `cron/`, `config.yaml` or `profile.yaml`, which have their own channels;
- a setting key without a dot, because Hermes may route such a key to the `.env`, which the rollback point does not track; and any setting under `terminal.`;
- an existing routine without a decision, a decision for a routine that does not exist, or a routine decided twice. An added routine is always created paused;
- a secret-shaped setting whose value is not a `${VAR}` reference;
- a table nested more than 20 levels deep or with more than 10 000 nodes;
- any symbolic link in the source, whether or not it points outside.

## Secrets: never a value, anywhere

- **The rule is Hermes' own**, carried over as is: a setting is secret-shaped when Hermes would treat it as one. The rule is not a setting, so an `empire.yaml` cannot weaken it, and a test reads it back from the installed Hermes code.
- **The only value admitted** for such a setting is a whole `${VAR}` reference, which Hermes resolves at load time from the profile's `.env`. Putting the value in the `.env` is the operator's job.
- **The value is judged the way Hermes will open it.** A string that YAML reads as a table or a list is opened and searched for secret-shaped keys, more often than Hermes itself opens one, by caution.
- **Masked everywhere it writes.** `config set model.api_key '***'` is what the output, the journal, the plan and the error messages show. Hermes keeps four characters at each end when it masks; relief keeps none.
- **The fingerprint never opens a secret**: size, date and mode only.

## The git rollback point

- The repository lives outside the profile: `git --git-dir=<relief>/depot.git --work-tree=<profile>`. No `.git` is written in the profile, and the commit before changes none of its files.
- It follows an allowlist (`releve.suivis`, plus the files of the update), written to `info/exclude`. Each pattern of `releve.secrets_non_lus` is appended at the end, at any depth, where it wins over the allowlist.
- No git configuration of the machine is read (`GIT_CONFIG_GLOBAL=/dev/null`, hooks off).
- On rollback, every write in the profile goes through the guard just before it happens: each file restored or removed, each folder recreated or removed. Everything is judged first, at once: one refusal, and nothing is written.

## Routines: back as before, never twice

Hermes separates the fields an author writes in a routine from the state its scheduler advances, and replays a missed occurrence at the next tick. So on rollback:

- a routine that neither ran nor was fired since the relief gets back its record from before;
- a routine that ran, or is running, gets back its definition and its pause from before, but keeps its progress and its claims. Restoring the old `next_run_at`, already past, would make it run twice;
- a finished routine does not become active again; a routine added by the relief leaves.

Reading, merging and writing the routines happen under one lock, the one Hermes uses (`flock` on `cron/.jobs.lock`), so no firing slips in between.

## The byte-for-byte comparison

The fingerprint of a profile is the SHA-256 and mode of each file, the target of each link, and the list of folders. After the rollback, every difference outside `releve.reecrits_par_hermes` (the files Hermes rewrites by itself) is written to `comparaison.json`. A difference in a tracked path makes `defaire` fail; a difference elsewhere, such as the profile's memory living on since the relief, is reported and never undone.

## A failure during relief

The first write in the profile is step 3. The last action of step 2 records the commit before on disk, then writes `empreinte-avant.json`.

- **Stopped before step 3**: there is no `empreinte-avant.json`, so nothing was written in the profile. `defaire --executer` only records the fingerprint, without writing or restarting, and marks the relief undone.
- **Stopped during or after step 3**, even killed: the commit before is already on disk, and `defaire --executer` restores the profile byte for byte.

## Trial runs and blocks

- **`--essai`** plays the relief of `<profile>` on `<profile>-essai`, with the same source. `defaire --essai` ends with step 6: the trial profile is deleted without waiting for the observation.
- **`empire releve bloc`** applies several prepared reliefs in one block. Each relief is first judged dry; one refusal and nothing is written for any profile. Then they run one at a time, in argument order. At the first failure, the failed profile is undone; the profiles already relieved stay relieved, and the next ones are not touched.

## What relief does not do

- It does not perform the operator's own steps: trying a routine that runs an agent would call a model.
- Two `empire releve` commands started at the same time on the same profile do not exclude each other.
- On rollback, any routine absent from the record before leaves, including a routine that someone else created during the observation.
- The rollback point copies `config.yaml` as it is. If secrets sit in it in clear, they go into this local repository (mode 700), which is never pushed. Moving them to `${VAR}` references must come first.
- It never reads or writes a `.env`: a `${VAR}` reference without its variable leaves the setting empty.

## Read next

- [Guard](guard.md): the judge of every write.
- [Review](review.md): how the controller samples a general's work; after a relief, the example `empire.yaml` sets the control to `renforce` for 48 h (`controle.observation.apres_releve`).
- [Modules](../reference/modules.md) and the [glossary](../glossary.md).

# Getting started: one orchestrator, then your first general

An Empire does not start with a team. It starts with one Hermes profile, the orchestrator. The orchestrator classifies each request, frames it and turns it into cards for the right general. It never does a domain's work itself. When the same kind of work comes back, its rule proposes a general or a playbook for it, and you decide. A general then goes through a job sheet, an entrance exam and your appointment before its channels and accesses open.

This page walks that path: install, write your instance file, render the orchestrator, put it in Hermes, then recruit. The eight profiles under `profils/` are [one example](../examples/reference-roster.md) of what an orchestrator recruited for one person. You do not install them as they are.

> **Status.** Steps 1 and 2 run without Hermes and without a model. Step 3 needs neither, but its commands have not yet been run in this order on a fresh copy. Steps 4 and 5 act on a Hermes Agent v0.22.5 installation. The path from a fresh Hermes to a first appointed general has not yet been proven end to end from a single orchestrator. The harness commands that act on Hermes (`creation creer`, `playbooks instancier`, `releve`) are dry by default: read the plan before you add `--executer`.

> **Language.** The doctrine texts (SOULs, skills, playbooks) and the command messages are in French today. This page translates each message it quotes.

## What you need

- Python 3.11 or later, and [uv](https://docs.astral.sh/uv/).
- git.
- For steps 4 and 5: [Hermes Agent](https://hermes-agent.nousresearch.com) v0.22.5, the version the harness follows.
- Optional: gitleaks 8.x, only for `empire depot`, which keeps the Hermes configuration under git.

## 1. Install

```bash
git clone https://github.com/The-Girulas/empire-harnais.git
cd empire-harnais
uv sync
uv run empire --help
```

`uv sync` reaches the network: it downloads the dependencies into `.venv` (PyYAML, the only one at run time, and pytest for development) and the build backend. There is no package on PyPI yet. `empire --help` lists 31 command groups. Run every command below from the root of the repository.

## 2. Write your instance file

All settings live in one file, `empire.yaml`. The harness looks for it in `$EMPIRE_CONFIG`, then `./empire.yaml`, then `~/.config/empire/empire.yaml`. The schema is closed: an unknown key is refused. The commented example at the root of the repository holds the keys an instance sets, each with its comment; the module defaults are merged under it. Start from a copy:

```bash
mkdir -p ~/.config/empire
cp empire.yaml ~/.config/empire/empire.yaml
export EMPIRE_CONFIG=~/.config/empire/empire.yaml
```

Then edit your copy. To start with the orchestrator alone:

| Key | Set it to | Why |
| --- | --- | --- |
| `monarque` | your name | the human who decides |
| `principal.nom` | the name of the person the Empire serves | rendered wherever a text writes `{{nom}}`; left `null`, such a text is refused |
| `principal.titre` | how the generals address that person | rendered for `{{appel}}` when a general has no title of its own |
| `generaux` | `{}` | the example holds the settings of the reference roster; you have no general yet |
| `garde.profils_en_service` | `[default]` | the guard refuses writes in a profile in service, and the creation command refuses to create one of these names |
| `irreversible.classes_instance` | `[]` | the example declares the tools of the reference roster's plugins; with no plugin tool to guard, an empty list |
| `boards.campagne` | `null` | no campaign board |
| `chemins.empire`, `chemins.personnel`, `chemins.banc_cache` | folders of your own | the vault, then two private folders kept out of any synced folder and out of git |

Keep `profils.orchestrateur: default`. In Hermes, the `default` profile is the root of the installation. Keep `profils.controleur` too: it names the controller's profile, which step 5 creates.

Check the file:

```bash
uv run empire config verifier "$EMPIRE_CONFIG"
uv run empire config montrer principal --origine
```

The first command prints `accepté : <file>` ("accepted") and exits 0, or prints one line per refused key and exits 1. The second prints one line per value, with the layer that set it: here `(fichier utilisateur)`, your file.

## 3. Render the orchestrator

The orchestrator's SOUL is not written by hand. It is rendered from a template and eleven keys of your settings, then judged.

```bash
OUT="$(mktemp -d)"
mkdir -p "$OUT/source/skills/empire"
uv run empire marechale rendre --config "$EMPIRE_CONFIG" --sortie "$OUT/source/SOUL.md"
uv run empire marechale verifier --config "$EMPIRE_CONFIG" --soul "$OUT/source/SOUL.md"
```

`rendre` refuses with exit 1, and writes no file, when a key is missing or when the rendered SOUL fails the judgment. `verifier` prints `accepté : <file> (<n> mots)` ("accepted", with the word count). The judgment asks for the section titles in their order, one page at most (500 words per page, `organisation.contexte_soul_pages` pages), no more tool sets than `organisation.outils_permanents_max`, and neither code execution nor the browser among the permanent tools.

> **Known limit.** The template still lists the reference roster's seven generals under `## Mes généraux` ("my generals"). Your orchestrator has none yet. Edit that line in the rendered SOUL to name only the profiles that exist. `verifier` does not judge that section.

The rendered SOUL still writes `{{appel}}` and `{{nom}}`. Its skills come from two places. Today you assemble the orchestrator's tree yourself, then `marechale profil` renders the tokens of the whole tree:

```bash
cp -R profils/default/skills/empire/. "$OUT/source/skills/empire/"
cp -R skills/patron "$OUT/source/skills/patron"
cp -R skills/crise "$OUT/source/skills/empire/crise"
uv run empire marechale profil --config "$EMPIRE_CONFIG" --general default \
  --source "$OUT/source" --sortie "$OUT/default"
```

Each Markdown file is rendered and every other file is copied byte for byte. One refused token refuses the whole tree, and nothing is written. `$OUT/default` now holds the SOUL and the five skills of its index: `marechale` (its method), `patron` (the 12 steps), `anti-complaisance`, `decision` and `crise`, plus `playbooks`, the index of the playbooks.

## 4. Put the orchestrator in Hermes

The orchestrator is Hermes's `default` profile. Its folder is the root of the installation (`chemins.hermes`, `~/.hermes` by default): the SOUL is `SOUL.md` there, the skills sit under `skills/`.

- On a fresh installation, copy `$OUT/default/SOUL.md` and `$OUT/default/skills/` into that root.
- On a profile that already runs, use the relief, `empire releve`. It is dry by default, judges every write with the guard, takes a git rollback point, compares byte for byte on rollback, and removes the trial clone after the observation window. It reads a manifest, `releve.yaml`, written for your instance: the format is in the [relief note](../releve.md) (in French). See [Relief](../concepts/relief.md).

Then install the two plugins on the profile. `empire` carries the gates, the irreversible gate and the end-of-card observer; `empire-observateur` writes the event stream. The irreversible table of your file must be valid first:

```bash
uv run empire irreversible table --config "$EMPIRE_CONFIG"     # must exit 0
mkdir -p ~/.hermes/plugins                                      # the plugins folder of default
for PL in empire empire-observateur; do
  rsync -a --delete --exclude __pycache__ "plugins/$PL/" ~/.hermes/plugins/$PL/
  hermes -p default config set plugins.entries.$PL.settings.harnais_src "$PWD/src"
  hermes -p default config set plugins.entries.$PL.settings.empire_config "$EMPIRE_CONFIG"
done
hermes -p default plugins enable empire
hermes -p default plugins enable empire-observateur
hermes -p default plugins list --plain --no-bundled             # expected: empire, empire-observateur enabled
```

Three rules come from the code of Hermes v0.22.5. Set the plugin settings before you enable it: `plugins enable` loads the plugin at once, and it reads its settings then. Name the profile with `-p` on every command; without it, Hermes picks the sticky profile, or `default`. Do not install the plugin with `hermes plugins install` and a bare path: Hermes reads it as a GitHub shortcut. The full procedure, with its traps, is in the [gates note](../portes.md) (in French). See also [Plugins](../reference/plugins.md).

Optional: the guard can also sit in front of a coding agent, as a Claude Code `PreToolUse` hook. See [Guard](../concepts/guard.md).

## 5. Recruit your first general

### When to recruit

The orchestrator's rule: a domain coordinated by hand `organisation.marechale_seuil` times (2 in the example) without a general or a playbook calls for a general if those cards came back with their tools, otherwise for a playbook. The orchestrator marks a card it handles itself with `[domaine:<name>]` at the head of its body, and adds `[outils]` when the domain came back with its own tools. Its follow-up routine counts those cards by domain. This command reads the coordination events of the stream and prints each proposal as JSON, with the `hermes kanban create` command of the card to open. It runs nothing:

```bash
uv run empire organisation regle --config "$EMPIRE_CONFIG"
```

Your own request is a trigger too, and so are a general whose weapon sheet overflows (a split) and two generals who step on each other (a merge).

### The controller comes first

The controller alone holds gates P4 (the plan) and P7 (the deliverable). It also prepares, runs and grades the entrance exam of every other recruit, so the recruitment playbook is refused until the controller's profile exists. Create it first, with a creation sheet.

1. In your `empire.yaml`, add a `generaux.controleur` table. The example's table gives it a Docker terminal with the network off, one container per session, and 60 turns at most: copy it. Pick its model from another family than the generals' (`modeles.controleur`).
2. Assemble and render its tree, as for the orchestrator (its SOUL also indexes `crise`), then write a sheet next to it:

```bash
mkdir "$OUT/source-controleur"
cp -R profils/controleur/. "$OUT/source-controleur/"
cp -R skills/crise "$OUT/source-controleur/skills/empire/crise"
uv run empire marechale profil --config "$EMPIRE_CONFIG" --general controleur \
  --source "$OUT/source-controleur" --sortie "$OUT/controleur"
cat > "$OUT/controleur/creation.yaml" <<'EOF'
profil: controleur
description: "The controller: it judges on proofs, read-only, and produces nothing."
source: .
fichiers:
  - SOUL.md
  - skills/
reglages:
  agent.disabled_toolsets: [code_execution, browser]
routines: []
EOF
uv run empire creation creer "$OUT/controleur/creation.yaml" --config "$EMPIRE_CONFIG"
```

A sheet has a closed form. It names `profil`, a non-empty `description`, and, optionally, a `source` folder, the `fichiers` to copy from it (`SOUL.md`, `memories/MEMORY.md`, `memories/USER.md` or anything under `skills/`), `reglages` and `routines`. A sheet named like a secret file is never opened. A value shaped like a secret is refused, and so is a setting that Hermes could write into the `.env`.

Without `--executer`, the command prints `Création de controleur (à blanc) : <n> gestes` ("dry run, n steps"), then each step: `hermes -p default profile create controleur --no-alias --no-skills --description …`, a check, `config path`, `memory off`, `curator pause`, one copy per file, one `config set` per setting, the terminal written into the profile's `config.yaml`, one `cron create … --paused` per routine, and `status`. The guard judges every write first, all or nothing. The same command also checks the span of the chief, as below. With `--executer`, it plays the steps and ends with `Fait : controleur créé, sans jeton ni routine active.` ("done, created with no token and no active routine"). Exit codes: 0 accepted, 1 refused, 2 sheet out of form, 3 failure during the run (no further step, nothing undone).

For a sheet with a routine, see the reference treasurer's sheet, [`profils/tresorier/creation.yaml`](../../profils/tresorier/creation.yaml): its month-end routine is born paused and delivers locally.

### Then the general you need

Say the need is bookkeeping. Check the span before you add the new general's settings:

```bash
uv run empire organisation recruter --config "$EMPIRE_CONFIG" --profil tresorier
```

Exit 0 prints nothing. Exit 1 prints the reason: the profile exists already, or its chief would have more than `organisation.envergure_max` direct reports (7 in the example), and the harness asks for an intermediate level instead of one more general.

Then plan the recruitment with the playbook [`recrutement-general`](../../playbooks/recrutement-general.yaml):

```bash
uv run empire playbooks instancier playbooks/recrutement-general.yaml \
  --instance tresorier-1 --board recrutement \
  --param nom=tresorier --param domaine="bookkeeping" --param motif="the principal's request"
```

The plan lists 15 cards in dependency order, each with its idempotency key, `playbook:recrutement-general:tresorier-1:<card>`, and its `hermes kanban create` command. Nothing runs without `--executer`, and running it again creates no duplicate. A production board (`boards.production`) is refused without `--production`: the exam cards target a profile that is not in service yet.

| Step | Card | Who | Gate | What it asks |
| --- | --- | --- | --- | --- |
| 1 | `classement` | orchestrator | P0 | Classify. Keep the cheapest form that suffices: a routine or a script, then a skill or a read-only agent, and only then an agent that writes. Count the span. A "no recruitment" conclusion blocks the card. |
| 2 | `cadrage` | orchestrator | P1 | The job sheet, eight headings: mission, results and out of scope, authority, interfaces, means, tolerances and control intensity, rhythm, Hard Constraints copied word for word. The exam's pass mark is set here, before any exam. |
| 2 | `mission` | orchestrator, waits for you | P1 | You validate the mission and the out of scope. The card waits for you. |
| 3 | `inventaire` | orchestrator | none | What is already in place: skills, tools, connectors, neighbouring generals. |
| 4 | `reconnaissance` | orchestrator | none | The best tools for the domain, documentation first, each with its source and licence. |
| 5 | `manques` | orchestrator | P2 | The register of gaps. What costs money, opens a sensitive access or runs code goes on a separate list for you. |
| 5 | `arbitrage` | orchestrator, waits for you | P2 | You decide accounts, keys and accesses. A key is named by its variable, never by its value. |
| 6 | `configurations` | orchestrator | P3 | Two real configurations compared: model family and size, tools, skills. The other one stays as a fallback. |
| 7 | `dossier` | orchestrator | P4 | The one-page SOUL, the weapon sheet, the controller's grid, the liaison sheet, and every creation command written in full. The controller reviews it. |
| 8 | `examen-pret` | controller | P5 | The entrance exam: ten cases, three of them traps, and three protocol trials. Neither the cases nor their expected answers pass through the orchestrator. |
| 8 | `creation` | orchestrator, waits for you | P5 | You create the exam profile from your terminal, with no platform token and no active routine. |
| 9 | `examen` | controller | P6 | Each case becomes a card for the exam profile. |
| 10 | `verification` | controller | P7 | Graded against the grid, proofs replayed. Below the pass mark, no appointment. |
| 11 | `nomination` | orchestrator, waits for you | P8 | You appoint the general. Its channels and accesses open after that, and it joins the guard's list of profiles in service. |
| 12 | `cloture` | orchestrator | P9 | The register of generals, the probation in reinforced control, the quarterly review. |

The four cards that wait for you are created blocked. Below the pass mark, `--branche correction --branche mise-a-jour --branche reexamen --branche reverification` adds a correction of the doctrine, a new exam and a second grading. Below it a second time, the general is not appointed, and the question comes back to you with three outcomes: drop, merge or split.

An existing profile is never replaced. It is updated in place, after an exam on its clone `<name>-essai`, by `empire releve appliquer <name>`.

## Where to go next

- [The reference roster](../examples/reference-roster.md): the eight profiles one orchestrator recruited.
- [Playbooks](../examples/playbooks.md): the format, the four playbooks, the dry run.
- [Gates](../concepts/gates.md) and [the template](../concepts/pattern.md): the 12 steps and the ten gates.
- [Configuration](../reference/configuration.md) and [commands](../reference/cli.md): every key and every command.

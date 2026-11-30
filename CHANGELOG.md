# Changelog

Each version lists what it adds, changes, fixes or removes. The newest version comes first.

## Unreleased

### Added

- **The foundations page.** `docs/foundations.md` lists where each mechanism comes from: military doctrine, project management and quality, decision science, crisis management, research on LLM agents and review, and the agent frameworks the harness learned from, each with its source. The README's Inspirations section now points to it.

## 0.1.0 (not released yet)

The first public version. It is published as a single commit, drawn from the private repository where the harness was built, with personal data removed.

### Added

- **The `empire` command**, with 31 subcommands. Exit codes 0 accepted, 1 refused, 2 usage error; `--json` on most of them.
- **The template.** One contract file, `contrats.yaml`, holds 12 steps in 5 movements, 10 gates, 4 levels and the toolbox. The `patron` skill and its output templates are generated from it; `empire patron controle-etape` checks a step output against its contract.
- **The Marshal.** Its SOUL is rendered from a template and checked (`empire marechale`); its skill carries its method; its agent-less routines follow the board, watch the alerts and write the briefings.
- **Recruitment.** The `recrutement-general` playbook takes a general from classification to appointment: job sheet, your go on the mission and on access, recruitment file, entrance exam scored by the controller, appointment, probation. `empire creation creer` creates a profile with no platform token, dry by default. `empire organisation recruter` refuses a recruitment beyond the span.
- **The relief.** `empire releve` upgrades a profile in service in place, in six steps, dry by default, with a git rollback point and a rollback.
- **The Hermes plugins.** `empire` holds the gates, the irreversible gate, the orchestrator's write hook and the end-of-card observer. `empire-observateur` writes the event stream. `orion` serves a dashboard.
- **The guard.** One judge of writes and commands, behind a Claude Code hook, a `hermes` wrapper and a card check, with time-boxed authorizations.
- **Control and review.** Review intensity, sampling, the review packet, the verdict grid, blind selection, adversarial review of sensitive cards, the probation of each general, and a bench with a hidden part.
- **Records.** Registers with anchored writes and a single writer, problem records, lessons, the logbook, and the decision protocol with gate P3.
- **Operations.** The event stream, the observer, Pulse, crisis mode, the cost evaluator, the configuration repository and the plugin dependency checks.
- **Settings.** One layered file, `empire.yaml`, checked against a closed JSON schema.
- **The reference roster.** Eight profiles of one installation, published as an example of what a Marshal can recruit.
- **Documentation.** English pages: the README, a guide, concepts, examples and a reference. The 24 French module notes, each under an English banner.

### Known limits

See [Status](README.md#status) in the README.

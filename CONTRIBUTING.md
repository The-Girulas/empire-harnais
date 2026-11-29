# Contributing

Thank you for your interest. This file says how to set up, how to run the tests, and the rules the code follows. To report a vulnerability, do not open an issue: read [SECURITY.md](SECURITY.md).

## Set up

You need macOS, Python 3.11 or later, [uv](https://docs.astral.sh/uv/), `git` and `gitleaks`. Some tests also need `node`.

```sh
git clone https://github.com/The-Girulas/empire-harnais.git && cd empire-harnais && uv sync
uv run pytest
```

`uv sync` installs the package and the `dev` group, which holds pytest.

## The tests

- **The suite has a guard.** `tests/conftest.py` records the real Empire folders of your home before the session and again at its end: the default Empire folder and `~/.config/empire`. Any entry created, changed or removed fails the session, by name. Every test writes in a temporary folder.
- **Some tests skip on purpose.** Tests that need an installed Hermes, `sandbox-exec`, `git` or `gitleaks` skip without them, and say why.
- **Some tests close the doors.** Several test folders replace `subprocess.Popen` and `socket.socket` with a refusal, so that a test that starts a process or opens a connection fails.
- **The dashboard tests need `node`.**
- **The CI** runs on macOS, with Python 3.11 and 3.14: `uv sync --frozen`, then the suite, with `node` and the `gitleaks` binary installed. A second job scans the whole history with `gitleaks git`. The CI leaves out the test files listed in `ci/exclusions.txt`.

## The rules of the code

- **Tests first.** Write the acceptance test, see it fail, then write the code. The template asks the same of every general: tests written and seen red before the work, and a proof seen red then green.
- **One key per value.** A value lives under one key. A value that several modules read lives in the core (`config.SOCLE`), and each module reads it from there.
- **Every key is in the schema.** A key absent from `src/empire_harnais/schema/empire.schema.json` is refused. A new key comes with its type, its bounds and `additionalProperties: false` at each level, in the same change. `empire config verifier empire.yaml` must return 0.
- **One `defauts.yaml` per module.** A module's defaults live in `src/empire_harnais/<module>/defauts.yaml`, under its own root key only.
- **A new module** adds its line to `docs/INTERFACES.md`, its root key to the schema and, if it has a command, its name to `MODULES` in `src/empire_harnais/cli.py`. A missing `cli.py` makes `empire` fail.
- **Standard library and PyYAML only** at run time. The code loads inside the Hermes gateway, on Python 3.14.
- **Exit codes.** 0 accepted, 1 refused, 2 usage error, and `--json` for the same result as JSON. A command that needs another code says so in its help: `empire garde crochet-claude` returns 2 on a refusal, the code Claude Code reads as a block.
- **A fact about Hermes cites its source.** Write the file and line of the installed Hermes v0.22.5, or of its docs, next to the rule that depends on it.
- **No secret in the repository.** Run `gitleaks git --pre-commit --staged --no-banner` before each commit; commit only if it returns 0. There is no allowlist file: if a test needs a fake secret that gitleaks would flag, build it at run time.
- **Names.** The code, its commands and its messages keep their French names. The public pages are in English; add each new name to [docs/glossary.md](docs/glossary.md).
- **Commits** start with a conventional type: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf` or `ci`.

## Pull requests

- One change per pull request, with its tests.
- Say what the tests prove, and paste the command and its result.
- A change to a gate, the guard or the irreversible gate comes with a test that makes it refuse.

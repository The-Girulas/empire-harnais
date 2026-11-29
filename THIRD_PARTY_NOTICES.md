# Third-party notices

empire-harnais is released under the MIT License (see [LICENSE](LICENSE)). This file lists the third-party material the repository contains, the packages it installs, the container images it can build, and the projects whose ideas it credits.

## 1. Material included in this repository

### Hermes Agent

empire-harnais is a harness for [Hermes Agent](https://hermes-agent.nousresearch.com), by Nous Research, released under the MIT License. It follows Hermes Agent v0.22.5. Its tests carry extracts of Hermes Agent v0.22.5 (commit `bf0203a794a07aac3ff764972ab9087baa4e4f4e`), used as test data:

- `tests/pulse/donnees/machine/hermes-agent/`: 22 extract files (`*.py.txt`). Each keeps, at their original line numbers, the lines that the Pulse module reads; every other line is left blank.
- `tests/releve/donnees_j2/goals-v0.22.5-extrait.py.txt`: an extract of the goals module.
- `tests/garde/donnees/hermes_aides_v0.22.5.txt`: the subcommands that `hermes <command> --help` lists.

Some modules and test doubles also reproduce Hermes Agent interfaces (command names, table columns, configuration keys) and cite the Hermes Agent source lines they follow, for example `src/empire_harnais/garde/hermes_vocabulaire.py`, `tests/portes/kanban_hermes.py` and `tests/irreversible/kanban_hermes.py`.

The following notice covers every portion of Hermes Agent that this repository reproduces.

```text
MIT License

Copyright (c) 2025 Nous Research

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Harness²

The skill `profils/juriste/skills/empire/fiche-arme-juriste/SKILL.md` carries a French translation of the legal levers of the LAB bench of Harness², by Google Cloud AI Research, released under the Apache License, Version 2.0. The translation is the two list items under the heading "Les leviers de méthode et de métier"; the line above them says that they are translated and names their source and license. These two items are distributed under the Apache License, Version 2.0, whose full text is in [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). The rest of the skill is under the MIT License of empire-harnais.

## 2. Python packages (installed, not included)

No package is vendored in this repository. They are installed from PyPI, at the versions pinned in `uv.lock`.

| Package | Version | Use | License |
| --- | --- | --- | --- |
| PyYAML | 6.0.3 | runtime | MIT |
| pytest | 9.2.0 | development | MIT |
| iniconfig | 2.3.1 | development, required by pytest | MIT |
| packaging | 26.3 | development, required by pytest | Apache-2.0 OR BSD-2-Clause |
| pluggy | 1.7.0 | development, required by pytest | MIT |
| Pygments | 2.21.0 | development, required by pytest | BSD-2-Clause |
| colorama | 0.4.6 | development, required by pytest on Windows only | BSD |
| hatchling | not pinned | build backend | MIT |

## 3. Container images (recipes only)

`docker/juriste/Dockerfile` and `docker/tresorier/Dockerfile` are build recipes. This repository ships no built image. Building an image fetches software that keeps its own license:

- Both images start from the official `python:3.13.9-slim` image.
- `docker/tresorier` downloads hledger 1.52.3 from its GitHub releases at build time. hledger is licensed under the GNU GPL, version 3 or later.
- `docker/juriste` installs PyMuPDF 1.28.2 with pip. PyMuPDF is licensed under the GNU AGPL, version 3, or under a commercial license from Artifex.

An image that you build and distribute carries these licenses. The MIT License of empire-harnais does not change them.

## 4. Credits

These projects inspired parts of empire-harnais. No code is copied from them. Where text is quoted or translated, it is named here.

- **Harness²** (Google Cloud AI Research). The legal levers of its LAB bench inspired the method and craft levers of the legal general (`profils/juriste/skills/empire/fiche-arme-juriste/SKILL.md`). Their French translation is part of this repository, under the Apache License, Version 2.0 (section 1). The bench defaults quote its rule "never write the grader expects" (`src/empire_harnais/banc/defauts.yaml`).
- **The research engine of the `eclaireur` general** (`profils/eclaireur/plugins/deep-research-engine/`). Its method is synthesized from dzhng/deep-research (the breadth and depth loop, atomic learnings), GPT Researcher (planner prompts), DeerFlow (goal state, blockers and budgets), Weizhena (state as an artifact, coverage validation, the `[uncertain]` mark), HyperResearch (the cite-check gate, critics), Orchestra (rigor review) and Wayfinder (the fog of war). Its prompts are written anew.
- **Wayfinder** (source of the idea: the `mattpocock/skills` repository). The question map of the `wayfinder-questions` skill (`profils/juriste/skills/wayfinder-questions/`) and the `wayfinder` tool of the template (`skills/patron/references/outils.md`) take up its idea. The text is written anew.

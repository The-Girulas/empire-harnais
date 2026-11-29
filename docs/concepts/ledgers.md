# Ledgers

Agents that share records need two guarantees: nobody overwrites a version they have not read, and each record has one writer. The harness gives both to the shared records of an instance, its ledgers (`registres`, also called registers), and adds three kinds of record on top: problem records that only close with a treated cause, a lessons ledger that refuses a lesson without a verdict and a proof, and a logbook per card that lets a fresh executor take over.

The detailed notes, in French: [`docs/INTERFACES.md`](../INTERFACES.md) (section 5, the ledgers) and [`docs/lecons.md`](../lecons.md).

## A ledger is a Markdown file with one writer

A ledger is a Markdown file of the instance's shared folder. Its YAML header is required:

```yaml
---
registre: decisions          # short name, unique
redacteur: default           # the only profile allowed to write
relecture: hebdomadaire      # review cadence: quotidienne, hebdomadaire, fin-d-etape, jalon
lecteurs: [tous]             # or a list of profiles
---
```

The writer is a Hermes profile name, with the same syntax as Hermes profile identifiers, `default` included. A deliverable that is not a ledger only needs `redacteur`.

## The anchored write

The fingerprint of a version is the SHA-256 of the bytes of the whole file. Every write gives the fingerprint it read. `ecrire(chemin, contenu, empreinte_lue, auteur)` writes only if:

- the file has not changed since that read, and
- the author is the writer declared in the header of the file in place.

Otherwise the write is refused and the agent reads again. The comparison and the replacement happen under a lock shared between processes (`flock` on the folder), and the replacement is atomic (a temporary file in the same folder, `fsync`, `os.replace`): a reader sees the old version or the new one, never a mix.

Hermes' own `write_file` already refuses to overwrite a file the task has not read in full or that changed since, but its `patch` only warns, its lock covers one process, and it has no notion of a declared writer. The anchored write adds the content fingerprint, the cross-process lock and the single writer.

## Anchoring is mandatory in the Library

In the Library (`registres.ecriture_ancree.racines`, by default `chemins.empire`), a declared ledger or deliverable, that is a file whose header names its writer, is written only through the anchored write. The writer gate of the `empire` plugin refuses `write_file` and `patch` on such a file, on a new file that declares a writer, and on a move that brings one in.

The editing format stays free: the agent prepares the whole content in a working file outside the Library, with any tool, then the anchored write checks the fingerprint it read at the moment of writing.

```sh
empire registre lire <file>                                  # the fingerprint, then the content
empire registre ecrire <file> --empreinte <E> --auteur <profile> --depuis <new content>
empire registre ecrire <file> --nouveau --auteur <profile> --depuis <content>
empire registre verifier <files or folders>                  # headers and uniqueness
empire registre gabarit <name>                               # an entry or record template
```

`registres` is accepted as an alias of `registre`.

## Problem records: no patch over a cause

A problem record closes only with the cause treated, similar cases searched, the effectiveness observed after the correction, and the closure made by a declared closer (`registres.probleme.fermeurs`, `[default]` in the defaults).

Mitigation and correction are separate fields. A "correction" that treats no cause, copies a mitigation or calls itself one (a word starting with one of `registres.probleme.racines_attenuation`, such as *provisoire* or *workaround*) is refused, whether the record is open or closed. With `registres.probleme.boucle_double`, at least one correction must bear on the rule that produced the gap, not only on the action.

The check is on the form, by code; it does not judge whether a cause is right. `empire registre controle-probleme <record>` runs it, and every anchored write to a problems ledger runs it on the records added or changed.

The end-of-card observer opens such a record by itself when an agent closes a templated card without its artefact (see [gates](gates.md)).

## Lessons: a verdict and a proof

A lessons ledger is a ledger whose `registre` is `lecons` or ends with `-lecons`. Each entry has five fields: `id`, `mission`, `lecon` (one sentence), `verdict` (one of `lecons.verdicts`; the example has `[aide, nui, sans_effet, confondu]`) and `preuve` (a report, a command, a file and line). A lesson without a verdict or without a proof is refused.

- A mission carries at most `lecons.max_par_mission` lessons, or a single entry whose `lecon` is exactly `pas de leçon`, which needs neither verdict nor proof.
- The two keys have no default in code: without them, the check fails with exit code 2 and names the missing key.
- Three paths judge the same rules: the function `empire_harnais.lecons.verifier_texte`, the command `empire registre controle-lecons <ledger>`, and the anchored write, which judges only the entries added or changed.

The module judges the form, not whether a lesson is right or a proof true. It does not write a lesson into a skill: that step goes through Hermes.

## The logbook: one file per card

The logbook (`carnet`, *carnet de marche*) is one self-contained JSON file per card. It carries the objective, the end criteria, the status rewritten in one piece, the handover, the logs and the facts. A fresh executor takes the card over from that file alone: its head says everything needed before acting. A verified fact is written as such; a reported fact stays marked as a hypothesis until its proof.

- Its write is anchored too: the whole file is replaced through a temporary file, a stale version is refused by the fingerprint read, and the logs are append-only. A past entry is never removed, changed or moved; a fact never disappears, its statement never changes, and a verified fact never goes back to reported.
- After a Hermes context compaction, the `empire` plugin adds a short reminder of the logbook once, to the next tool result or the next turn's context, within `carnet.rappel_max` characters.
- The stream records each write or refusal (`carnet_ecrit`, `carnet_refuse`), never a text of the logbook.

```sh
empire carnet gabarit                      # the template
empire carnet controler <file> [--base D]  # refuses a logbook out of shape
empire carnet reprise <file>               # the takeover sheet of an accepted logbook
empire carnet lire <file>                  # the fingerprint, then the JSON
empire carnet ecrire <file> --depuis <json> --empreinte <hex|neuf>
```

## Traceability and replay

`empire tracabilite` links the work to the acceptance ledger of an instance, and starts no agent:

- `ecarts`: the cards that cite no requirement, and the requirements without a test. No card text appears in the report; the boards are read with `mode=ro`.
- `rejeu`: the state recomputed from zero, from the board and the stream files, compared with the state kept; `tenir` writes the computed state.
- `revue`: the limited packet of a cold intent review, made of the named excerpts and their fingerprints.

## Read next

- [Review](review.md): where findings come from.
- [Event stream](event-stream.md): the content-free record that traceability replays.
- [Modules](../reference/modules.md): `registres`, `lecons`, `carnet`, `tracabilite`.

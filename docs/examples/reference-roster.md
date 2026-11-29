# The reference roster

The harness ships one orchestrator and the machinery to recruit generals: a job sheet, an entrance exam, an appointment, and the relief that updates a profile in place. It does not ship a team. The eight profiles under `profils/` are one example: what one orchestrator, Amadeus, recruited for one person. Read them as worked examples of SOULs, weapon sheets and liaison sheets. To build your own Empire, start from [Getting started](../guide/getting-started.md).

> **Language.** The profiles are written in French, like the rest of the doctrine. This page describes them in English.

## The organization

Amadeus is the orchestrator. Its Hermes profile is `default`, the root of the Hermes installation, and its SOUL calls it la Maréchale, the marshal. Seven generals report to it directly: `poste`, `chasseur`, `juriste`, `forge`, `tresorier`, `eclaireur` and `controleur`. Seven is also the span bound of the example (`organisation.envergure_max`): an eighth direct report would be refused, and the harness would ask for an intermediate level.

| Profile | Role | Mission | Never |
| --- | --- | --- | --- |
| [`default`](../../profils/default/description.md) | the orchestrator | Classifies each request, frames it and assigns it as cards to the right general, follows the cards, briefs, learns from feedback, and recruits or widens a general through the harness's commands. Manages the host through a local terminal, under three safeguards. Holds gate P3. | Produces a domain's work; decides the irreversible. |
| [`controleur`](../../profils/controleur/description.md) | the controller | Judges read-only, on another model family than the generals: sampled review cards, plans at gate P4, deliverables at gate P7, the adversarial review of a sensitive card before the go. Replays the proofs itself in its Docker container and returns `passe`, `ecarts` or `humain_requis`. | Produces anything; sees the author's reasoning. |
| [`poste`](../../profils/poste/description.md) | the mail clerk | Reads the principal's mailboxes without losing anything, sorts each new mail and routes it as one card to the general of its domain or to the orchestrator; flags a near deadline. | Sends, deletes or replies. On request, it prepares a draft to paste. |
| [`chasseur`](../../profils/chasseur/description.md) | the job hunter | Watches freelance missions, judges the fit of each offer (strong, possible or no, with its reason), drafts and submits the application itself, under its guards and daily caps, and reports the applications with their proofs. | Reads mailboxes, follows up, creates an account without a go. |
| [`juriste`](../../profils/juriste/description.md) | the lawyer | Keeps the legal files and their sourced chronology, checks each rule of law at official sources during the session, announces fatal deadlines first, answers the other side's argument, prepares draft letters and the strategy. | Sends anything; pleads. |
| [`tresorier`](../../profils/tresorier/description.md) | the treasurer | Keeps the principal's books in double entry, in `hledger` format, each entry backed by its document: the journal, the monthly reconciliation, the statements, the 30-day schedule, the figures another general needs. Each figure comes with its `hledger` command, which anyone can replay. | Pays, files, signs or sends. It prepares; the principal acts. |
| [`forge`](../../profils/forge/description.md) | the forge | Runs, in its Docker container, the code of the other generals and what must run for the mail clerk (which has no terminal), the orchestrator and the principal. Returns each result with its proof first, the command and its output. Writes the principal's project code on a branch, tests included, up to a prepared merge request. | Manages the host; searches, reads or summarizes for others; publishes, sends, pushes or merges without a go. |
| [`eclaireur`](../../profils/eclaireur/description.md) | the scout | A support general: reads each week the sources each general entrusts to it and files one brief per general; maps the state of the art when a campaign opens; gives the base rates of a decision; checks whether an idea is new. Each fact carries the exact quote of its source, checked word for word. | Decides, installs or buys. |

Each link opens the profile's description, the text the relief gives Hermes for that profile. The scout is a support general: its clients are the other generals, not the principal.

## How each one is set

The settings of a general live in `empire.yaml`, under `generaux.<profile>`: the actions it may take without the principal's gate (`actions_sans_porte`), its daily caps (`plafonds_jour`), its turn limit (`max_turns`), its chief (`chef`, the orchestrator when empty), how it addresses the principal (`appel`), and its terminal. In the example:

- Six generals get a Docker terminal, network off by default, one container per session. The lawyer keeps the network for its case-law client. The mail clerk has no terminal at all.
- The job hunter is the only one with actions outside the gate: three ways to submit an application, under daily caps of 15 applications and 10 emails.
- The lawyer's fatal deadlines raise an alert seven days ahead. The treasurer has no review threshold, so every entry is reviewed. The scout's weekly watch runs on Monday. The lawyer's and the scout's texts name their setting by its key instead of copying the value, so each value lives in one place.
- The mail clerk reads the mailboxes every five minutes and reports at 08:30 and 17:30. Its scripts are the only code of the harness that reads a mailbox, read-only.
- The orchestrator's routines run without an agent: the board follow-up every 15 minutes, the watch, the briefings and two relays. Another routine without an agent, every hour, draws the cards the controller reviews.

## What every profile shares

- **A one-page SOUL.** A page is 500 words, and the example allows one page (`organisation.contexte_soul_pages`). The eight SOULs hold between 465 and 492 words. `empire generaux soul` checks that each SOUL fits and that the rest lives in skills.
- **The seven Hard Constraints**, copied word for word from a single reference file into each SOUL, under the same title. `empire marechale contraintes` compares them line by line, byte for byte.
- **Tokens instead of names.** A profile never names the person it serves. It writes `{{appel}}` (how it addresses that person) and `{{nom}}` (their name), rendered from `empire.yaml` by `empire marechale profil`. A closed list of four domain tokens reads a general's own setting; the mail clerk's SOUL uses one, `{{intervalle_releve}}`, for its reading interval.
- **A weapon sheet**, the skill `skills/empire/fiche-arme-<profile>/`. It says what each of the 12 steps of the template means in the domain.
- **A grid on the controller's side**, `profils/controleur/skills/empire/armes/grille-<profile>/`, next to the controller's common grid.
- **A liaison sheet**, `liaison.md`, for six of the generals: what it provides, how to call it, what to expect from it. See the [treasurer's](../../profils/tresorier/liaison.md).

Three generals carry a creation sheet, the closed form `empire creation creer` reads: `forge`, `eclaireur` and `tresorier`. Four profiles are in service in the example settings (`garde.profils_en_service`): `default`, `chasseur`, `juriste` and `poste`. The guard refuses any write in their folders without an authorization.

## What is not here

The reference instance keeps its own values in its own `empire.yaml`, outside the repository. Its relief manifests, its operating notes and the connector that linked the job hunter to a private repository are not published either. The job hunter's texts therefore name tools you will not find here.

## Build your own

You do not copy this roster. You start with the orchestrator alone and recruit what your work needs, through the recruitment playbook: a job sheet with eight headings, the Hard Constraints copied word for word, an exam of ten cases and three protocol trials set and graded by the controller, and your appointment. A profile folder here can still serve as a starting point: it is a source tree that `empire marechale profil` renders for your instance.

- [Getting started](../guide/getting-started.md): the orchestrator alone, then the controller, then the general you need.
- [Playbooks](playbooks.md): the recruitment playbook and three others.
- [Review](../concepts/review.md): the controller, its packet and its verdict grid.
- [Relief](../concepts/relief.md): how a profile in service is updated in place.

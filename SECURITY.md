# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | yes |

The harness follows Hermes Agent v0.22.5. A report about another Hermes version is welcome, but the fix targets v0.22.5 first.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting: open the repository's **Security** tab, then **Report a vulnerability**. Do not open a public issue, and do not put the details in a pull request.

Please include:

- the version or commit, and the Hermes version;
- what you did, as a command or a tool call that reproduces it;
- what the harness let through, or what it wrote, and what its docs say it should have done.

A report about Hermes Agent itself belongs to its maintainers, Nous Research.

## What the harness holds

- **The gates.** They run inside Hermes as `pre_tool_call` hooks of the `empire` plugin, on each profile where the plugin is enabled. A refusal blocks the tool call and names what is missing. They fail closed: unreadable settings, an unreadable board or a harness error refuse the guarded call. The one exception is the closure of a card outside the template, which never blocks.
- **The irreversible gate.** The tools of guarded classes are blocked until a go: the profile's declared exception under its caps, an authorization file, or a card that you unblocked. An authorization counts only if its file is owned by another Unix user than the agents' and cannot be changed by group or others: the kernel holds that rule, not a text. Any failure of the judgement blocks.
- **The guard.** It refuses writes to profiles in service, to the root Hermes configuration, to the startup services and to the crontab, unless a time-boxed authorization allows them. It refuses any `hermes` write command that does not name its profile, and any write to its own authorization folder.
- **The event stream.** It accepts only short identifiers and numbers in sixteen fields, and refuses a secret-shaped value. It never carries a prompt, a tool argument, a path or a file content.
- **The review packet.** A secret-shaped value refuses the packet, by field, and nothing is written.
- **Profile creation and relief.** `empire creation creer` creates a profile with no platform token, and does not use the native clone, which would copy its source's secrets. The relief writes a secret-shaped setting only as a `${VAR}` reference, never its value.

## What it does not hold

These limits are known and written in the module notes, the playbooks or the code. A report that only restates one of them is not a vulnerability; a way around a refusal that the notes do not list is.

- **The guard is a net against mistakes, not a sandbox.** It reads shell text statically. It does not see the content of a script run by an interpreter, the user's shell aliases, or a variable set in another tool call. It does not protect its own settings or its own code.
- **Closures outside a worker session are not gated.** A card closed from a terminal, by a script, a routine, the HTTP API or a direct SQL write passes no gate. The observer catches some of these closures after the fact.
- **A profile does not isolate files.** On a local terminal, an agent keeps the rights of its Unix user. Hermes says its own list of refused reads is "not a security boundary". The harness adds a read gate for the tools that take a path.
- **Authorizations assume that no agent has sudo.** Hermes gives sudo to its agents when a sudo password is set in a profile's environment.
- **The checks judge form, not substance.** Whether a cause, a lesson or a review is right is left to the controller and to you.

<p align="center">
  <img src=".github/foundry.png" alt="Foundry" />
</p>

# Foundry

**A Claude Code plugin that challenges ideas before you build them, checks work before you
trust it, and checks releases before they go out.**

There's nothing to activate and no commands to learn. Install it once and work as you
normally do.

| When | What Foundry does |
|---|---|
| You float an idea | Gives the strongest objection, a recommendation, and one yes/no question |
| Claude finishes a substantial change | Has a fresh reviewer, who didn't write the code, run it against what you asked for |
| You're about to tag, publish or migrate production | Checks versions, build, changelog and project-specific risks first |

Small fixes, bug reports and detailed specs go straight to work.

## Install

```bash
claude plugin marketplace add ~/Projects/foundry
```

```bash
claude plugin install foundry@foundry
```

Use the path to your own copy. It applies to every project from your next session. It needs
`python3` and `git`.

The plugin runs straight from that folder, so whichever branch is checked out there is the
version you get.

## Asking for it directly

Plain words work: "poke holes in this", "run the advisor board on this", "check this
properly", "is this ready to release". The skills are also available as
`/foundry:challenge`, `/foundry:verify` and `/foundry:release`.

The advisor board runs two or three of six lenses (Strategist, Devil's Advocate, Evidence
Broker, Operator, Humanist, First Principles) as separate agents, for decisions that are
expensive or hard to reverse.

## What it remembers

Foundry adds these files to a project only when there's something worth keeping:

- `.foundry/decisions.md`: decisions you've settled, including things you chose not to build
- `.foundry/release.md`: checks learned from releases that went wrong

## How it works

Three skills hold the judgment, and Claude decides when to use them. Hooks cover what
shouldn't depend on Claude remembering:

- **Session start:** a short policy, the project's test commands, and settled decisions.
- **When Claude finishes:** 10 or more changed lines of code need a passing test or build.
  150 or more lines, or five or more files, need the independent reviewer. It asks once, then
  gets out of the way.
- **Before a release command:** pauses once per commit so the release check can run.

These are reminders, not locks. The hooks never call a model or the network, and they do
nothing if they fail. Finished-work checks need a git repository, and only watch the project
the session started in.

## Is it earning its place?

See how often each check has stepped in, by project:

```bash
python3 ~/Projects/foundry/scripts/foundry.py stats
```

Turn it off for one project by creating an empty `.foundry/off` file, or everywhere with
`claude plugin disable foundry@foundry`.

## Version 1

The original Forge and Anvil command system is in the git history before version 2.

## License

MIT

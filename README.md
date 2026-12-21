# Claude Harness Kit

A small set of guides, templates and scripts for setting up a project so that Claude Code agents can work
in it for long stretches without supervision: machine-level safety rules, a settings file per repository,
a short always-loaded contract (`CLAUDE.md`), a way of handing work over and reporting it, an audit
script, and a wiki that is checked against the code.

The kit is used once, at the start of a project or when adopting an existing one, and it stays outside the
project. What remains in the project are its outputs: `CLAUDE.md`, `WORKING-WITH-THE-OWNER.md`,
`.claude/settings.json`, `scripts/audit.sh`, `wiki/`, `README.md`, the spec, and where needed `RUNBOOK.md`
and `TOOL_INVENTORY.md`.

## How to start

Give a session one file and let it open the rest as each step calls for it:

- A new project: `claude-project-kickoff.md`.
- A repository that already works: `claude-project-adoption.md`.
- A project that already has this setup: neither. Work from the project's own `CLAUDE.md` and wiki.

Or install the kit once as a skill: clone or symlink this repository to `~/.claude/skills/harness-kit`.
`SKILL.md` then routes "kick off a new project" or "adopt the kit" to the right guide. Either way the kit
never enters the project it sets up.

One step cannot be done by an agent: the machine-level settings file is owned by root, and the owner
places it by hand (kickoff, Step 0).

## What is in it

Guides:

| File | What it is |
|---|---|
| `claude-project-kickoff.md` | The path for a new project, in order. Short; points into `REFERENCE.md` |
| `claude-project-adoption.md` | The path for an existing repository |
| `llm-wiki-kickoff.md` | Setting up and maintaining the project wiki |
| `REFERENCE.md` | Every rule and procedure by topic, read when a step needs it |
| `SKILL.md` | The entry point when the kit is installed as a skill |

Templates, copied into a project:

| File | Becomes |
|---|---|
| `templates/managed-settings.template.json` | the machine-level settings file, placed by the owner once per computer |
| `templates/project.settings.json` | `.claude/settings.json` |
| `templates/project.settings.local.json.example` | `.claude/settings.local.json` (optional, per computer) |
| `templates/CLAUDE.md` | `CLAUDE.md` |
| `templates/WORKING-WITH-THE-OWNER.md` | `WORKING-WITH-THE-OWNER.md` at the repository root, pulled into `CLAUDE.md` by one `@` line: how agents write to the owner, keep going, keep records and use the machine |
| `templates/BRIEF.md` | `BRIEF.md` at the repository root, unchanged: used whenever work is handed to an agent |
| `templates/preauthorised-action-example.py`, `templates/push-run-branch.py` | a project's own tools in `scripts/`, when the owner pre-authorises an action, or pushing the run's branch, for an unattended run |
| `templates/ci-audit.yml` | `.github/workflows/audit.yml` |
| `templates/pretool_guard.py` and its self-test | `hooks/`, only for a project that handles credentials |
| `templates/review-page/review.py` | run from the kit, to render a document for the owner's review |
| `readme-template.md`, `prd-template.md` | `README.md` and the spec |
| `RUNBOOK.md`, `TOOL_INVENTORY.md` | the same names, when the agent can touch a live system or outside tools |

`templates/README.md` says where each template goes.

Scripts, copied into a project:

| File | Becomes | Run as |
|---|---|---|
| `claude-audit-base.sh` | `scripts/audit.sh` | `bash scripts/audit.sh` |
| `claude-wiki-base.py` | `wiki/wiki.py` | `python3 wiki/wiki.py lint` |
| `claude-worktree-cleanup.py` | `scripts/worktree-cleanup.py` | `python3 scripts/worktree-cleanup.py` |
| `claude-machine-state.py` | `scripts/machine-state.py` | `python3 scripts/machine-state.py` (read-only: what the computer has free, and a starting suggestion for how much to run at once) |

Each script has a self-test beside it (`*.selftest.sh`), and so do the guard and the review page. The kit's
own CI (`.github/workflows/selftest.yml`) runs all of them. `wiki/` is the kit's own wiki: the sources behind its
claims and the record of its decisions, including the July 2026 credential incident. Optional parts that
exist but are not set up by default are listed in `REFERENCE.md`, "Other".

## How it works, in brief

- **Safety is enforced in layers, and only some are hard.** The operating system's sandbox and the
  root-owned machine-level settings are the boundary on the computer. Rules on GitHub's side are the
  boundary for merges. Settings committed in a repository can be edited by anyone who can edit the
  repository. Text in `CLAUDE.md` or in chat is advice. A rule that must hold goes in a hard layer.
- **A prompt is a pause, not a control.** It covers the command forms it names and nothing else.
- **One real loop comes first.** After the safety setup, the first session makes one real user action work
  end to end on the intended target. The contract, the audit, the wiki and any parallel work come after.
- **Work is handed over with a check written first** (`templates/BRIEF.md`), by a different session from
  the one that builds, and frozen for the run.
- **Every claim carries an evidence level:** MEASURED, REPRODUCED, INFERRED or UNVERIFIED. A check that
  could not run is unverified. "I don't know" is an allowed result.
- **An unattended run ends at "change ready", or at delivery where the owner pre-authorised it.** When the
  owner has not answered, the agent decides what can be undone, records it as its own decision, and
  continues. Anything that cannot be undone, spends money, leaves the computer, involves secrets or
  sign-ins, or is the owner's product choice waits.
- **A long run keeps its state in one hand-off file** and sets its own limits for the computer from what
  the computer actually has free (`REFERENCE.md`, "Runs that outlast one session" and "Machine limits").
- **Knowledge lives in the repository,** in `CLAUDE.md`, the wiki, the spec and commit bodies, and is
  checked against the code. The code wins over a stale document.
- **Nothing in a project's setup needs the owner's regular attention.** That is the aim, and nothing here
  is on a schedule for the owner. Some things do need the owner when an event happens: placing the
  machine-level file, pre-authorising an action and removing it afterwards, and the safety tests again
  after a Claude Code upgrade. Where a review calls for the owner to know the intent, they are told in
  the hand-over message; the work does not wait for a reply unless it is on the stop list.

## What has been tried, and what has not

- The brief has the most evidence behind it. In December 2026 three real past failures (a phone-only app
  bug, a wrong number in a data pipeline, a wrong fact on a published page) were replayed through it. In
  each, an agent that knew only the complaint wrote a check that failed on the broken version and passed
  on the real fix, and a second agent repaired it against that check. One run each, all with models from
  one family, each starting from a clear complaint: it does not show the problems would have been noticed.
- The deny rules were fired with harmless canary commands on one computer on 2026-07-08, in the main
  session and in a subagent, and were denied in all four contexts. The result holds for that Claude Code
  version and that computer; the kickoff says when to run the canaries again.
- Two short trials in December 2026, on a made-up project with a stand-in service: a planned restart, and
  two sessions stopped on purpose. No entry was made twice, and one unclear amount was held and asked
  about instead of guessed. The trial sessions ran under another session's permissions, so the project's
  own `ask` and `allow` rules, and with them the wiring of a pre-authorisation, were not exercised.
- Not exercised with this kit: a long unattended run; a crash in the middle of a write, or an action
  outside git whose outcome is unknown; a session that dies with nobody to restart it (nothing in the kit
  restarts one); the GitHub levels for who may merge; the Windows guidance (read from documentation in
  December 2026); the commands for placing the machine-level file; the guard's own canary in a live
  session; the thin-worktree settings; installation by someone other than the
  owner; the long-run and machine-limit rules and `claude-machine-state.py` over a real run; the
  recurring check-in prompt (`/loop`); whether the `@WORKING-WITH-THE-OWNER.md` line loads in the main
  session and in helpers without an approval prompt.

## What it leaves out on purpose

- **No automatic commits.** The agent commits its own work and reports what is left uncommitted.
- **No log or index that every change must edit.** History is read from git (`python3 wiki/wiki.py log`).
- **No scheduled review, rotation or status page for the owner to keep up.**
- **No rule that every fix must leave a check behind** (see below).
- **No behavioural evals, manifest or hand-kept change log by default.** They exist as optional parts.
- **No search index, embeddings or scoring for the wiki.**
- **No installer, background service or hosted workers.** The kit is files.
- **Review by a second model provider** is decided but not built. It needs an exception to the safety rules
  that only the owner can make.
- **The deployed system's operations.** The kit protects the development session. How the running product
  loads its secrets, is monitored and is rolled back belongs in the project's spec.

## How a check is added and retired

1. Fix the cause. Test the outcome a user would see.
2. Add a check only where it would catch the mistake coming back.
3. Every check records, beside it, the reason it exists: the failure it came from.
4. A check is retired when replaying the original failure without it shows the failure does not return,
   or when something stronger replaces it. A fix that removes a whole class of bug retires the checks it
   makes redundant; that is proposed to the owner, not applied automatically.
5. Instructions for stopping a job, revoking access and restoring data are never retired for lack of use.

The same test applies to the guides and to a project's `CLAUDE.md`: a line stays if removing it would cause
mistakes, tested on the weakest model that reads it. After a model upgrade, reread the prose with that
question. After a Claude Code upgrade, rerun
items 5 to 7 of the kickoff's Step 0.

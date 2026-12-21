---
name: harness-kit
description: >
  Set up a project for long, mostly unattended Claude Code work: machine-level and repository safety
  settings, a short CLAUDE.md contract, a brief for handing work over, an audit script and a wiki checked
  against the code. Two flows: KICKOFF for a new project ("run the kickoff", "kick off this project",
  "scaffold a new project") and ADOPTION for an existing repository ("adopt the kit", "retrofit the
  harness", "bring this project up to the kit's standard"). Not for day-to-day work in a project that
  already has this setup.
---

# Harness kit

The kit's files are in this directory. Open one guide and follow it; open other files only when a step
names them.

## Which file first

- **New project:** `claude-project-kickoff.md`. Read it top to bottom, then do it in order.
- **Existing, working repository:** `claude-project-adoption.md`. Nothing is edited until the owner
  approves a written proposal.
- **A project that already has this setup:** this skill does not apply. Work from the project's own
  `CLAUDE.md` and `wiki/`, and open a `REFERENCE.md` heading only when that `CLAUDE.md` names it.

## Files opened when a step calls for them

| When | File |
|---|---|
| A step names a heading for its procedure | `REFERENCE.md`, that heading only |
| Machine-level settings (the owner places the file) | `templates/managed-settings.template.json` |
| The repository's settings | `templates/project.settings.json` |
| Writing the project's contract | `templates/CLAUDE.md` |
| Handing a fix, feature or correction to an agent | `templates/BRIEF.md`, copied unchanged to the project root |
| The owner pre-authorises an action for an unattended run | `templates/preauthorised-action-example.py`, adapted into `scripts/`; `templates/push-run-branch.py` for the run's branch |
| A document the owner must review or decide on | `templates/review-page/review.py` |
| The audit | `claude-audit-base.sh`, copied to `scripts/audit.sh` |
| The wiki | `llm-wiki-kickoff.md`; `claude-wiki-base.py`, copied to `wiki/wiki.py` |
| How agents work with the owner | `templates/WORKING-WITH-THE-OWNER.md`, copied to the project root |
| Before a run, and at each check-in: the state of the computer | `claude-machine-state.py`, copied to `scripts/machine-state.py` |
| Work will run in parallel | `claude-worktree-cleanup.py`, copied to `scripts/worktree-cleanup.py` |
| Someone else commits | `templates/ci-audit.yml`, copied to `.github/workflows/audit.yml` |
| The project handles credentials | `templates/pretool_guard.py` and `templates/pretool_guard.selftest.sh`, copied to `hooks/` |
| The human README and the spec | `readme-template.md`, `prd-template.md` |
| The agent can touch a live system or outside tools | `RUNBOOK.md`, `TOOL_INVENTORY.md` |

`templates/README.md` lists every template and where it goes.

## Limits

- The kit's guides are never committed into the project, imported from its `CLAUDE.md` or pasted there.
  The files copied above are the exception: they become the project's own.
- This skill cannot install the machine-level settings file. It is owned by root on purpose; walk the
  owner through the kickoff's Step 0.
- Do not report the setup as complete. Show the audit's `RESULT:` line and the results of the blocking
  attempts the guides ask for.

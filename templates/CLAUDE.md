# <Project name>

<One sentence: what this is and who uses it.> Stack: <language and runtime versions, framework, key dependencies>.
Harness seeded from claude-harness-kit at commit <kit commit> on <YYYY-MM-DD>.

@WORKING-WITH-THE-OWNER.md

## Intended target
<The real device or service this must work on, its OS and version, and the data it runs with.>
First end-to-end loop: <the user action> ran on <device or service, OS and version, data used> on <YYYY-MM-DD>.
A simulator, a mock or an in-process test client is a stand-in, not the target.
Dev and production data: <what is synthetic, what is real, whether real data or credentials ever reach the agent>.
Written for: <one sentence naming who reads the product's words, for example "someone who knows nothing technical and has just been handed this">.
Cost of the main actions at real size: <action: requests, writes, records read, with data of real size, counted on YYYY-MM-DD; "not counted yet" until then. Say where the size comes from (real figures, or an assumption). Timings too, where the owner has set a budget.>

## Hard rules <!-- action-risk -->
Each rule names what enforces it. "Nothing yet" means the rule is advice only. A settings rule quoted in
the table must appear word for word under `ask` or `deny` in `.claude/settings.json`; `scripts/audit.sh` fails if not.

| Rule | Enforced by |
|---|---|
| Never read or write secrets (`.env`, `secrets/`) | deny `Read(./.env)`, `Read(./secrets/**)`; sandbox `denyWrite` |
| A push or a merge needs the owner's yes | ask `Bash(git push *)`, `Bash(gh pr merge *)`; GitHub level <1, 2 or 3> |
| <path that must never be overwritten> | <settings rule, or "nothing yet"> |
| <action that leaves the repository: deploy, send, vendor write, spend> | <ask or deny rule, or "nothing yet"> |
| <invariant from the spec> | <name of the check in `scripts/audit.sh`, or "nothing yet"> |
- Stop and ask before anything that cannot be undone, spends money, leaves the computer, involves secrets or sign-ins, or is a product choice of the owner's, unless it is already allowed. A prompt is a pause, not a control.
  A choice that can be undone is yours to make and record; see `WORKING-WITH-THE-OWNER.md`, "Keep going".
- A denied action that touches credentials is reported, never rephrased or routed around. Never print a secret or test with a real one.

## Pre-authorised for unattended runs
- None. <Only the owner adds one, in this form: Pre-authorised until YYYY-MM-DD: `Bash(python3 scripts/<tool>.py <exact arguments, no wildcard>)` — <what it may act on; the approval file under approvals/ that the tool checks>. The command is the project's own tool, which no ask or deny rule may match, under allow; the tool refuses without the owner's approval file. For the run's branch: `Bash(python3 scripts/push-run-branch.py)`. Remove the line when the run is over; the owner removes the approval file.>

## How we build here
- Small logical commits with real messages, staging named paths; nothing commits automatically; report work left uncommitted. Branch once anyone else shares the repository. A push is a separate, explicit gate.
- Derive computed values in the API or service layer, not the client.
- After about two failed tries at one idea, stop: instrument, find the cause, change approach.
- Check any external API against the installed version, not memory; pin versions.
- Before a change to state outside git (a database, a deploy, hosted configuration), snapshot a way back.

## How work is run here
<The owner's decision | Agent's recommendation, not yet confirmed by the owner>, <YYYY-MM-DD>: work here is
<done in one sitting with the owner present | left unwatched, or carried across sessions, for up to about half a day | left unwatched for longer than about half a day>.
- Kept ready for it: <the hand-off and waiting files under "Where knowledge lives" (every project). For work left unwatched, also `scripts/machine-state.py`. For longer than half a day, also the check-in's steps at `<path>`.>
- Each unwatched run is still prepared when it starts, with the owner present: kit `REFERENCE.md`,
  "Preparing an unattended run"; for longer than half a day, "The first hour" under "Runs that outlast one session".
- When the owner asks for a longer or less watched run than this line says, do it: first put in place what
  that kind of run needs (the two headings above), then correct this section.
- Not used here yet, and what would bring each in. When one is met, tell the owner; do not set it up unasked.
  - Several builders at once: the first real loop works and the pieces are independent.
  - A merge queue: several branches finishing an hour, and one full test run taking too long to run for each.
  - A helper kept running for one duty: one kind of judgement call arriving in a steady stream.
  - <anything else left out, and its trigger>

## Done means
- <the check that decides done: the command and the result it must give>
- `bash scripts/audit.sh` ends with a `RESULT:` line and exit code 0 <delete until the audit exists>.
- Every document the change made untrue (wiki page, README, spec, user-facing copy, this file) is corrected in the same commit.
- "Fixed" is said only of what was seen working on the intended target, starting from the state it failed in. Short of that, say how far it got: merged, delivered, opened by an agent on the target.
- Stages of done here: <this project's own stages if they differ, for example a phone build or a published page; otherwise delete>.
- After a release: a walk of the screens it changed, by `<path to the copy of the kit's templates/walk.md>` <delete where the product has no screens>.
- Strongest-tier areas: <one line naming where a mistake is hard to undo here, for example saved data formats, sign-in, money>.
- Known traps: <the faults reviews keep finding here, one line each; a builder tests for them before handing back and a reviewer checks them first. Delete until there is one.>
- Review: a change in a strongest-tier area, a first build of something new, privacy, deleting data or low-level platform code gets a separate review; a small fix goes build, self-check, automated check.

## Checks in an emergency
<Delete this section where the agent cannot merge and GitHub requires the checks: there is nothing to skip.>
The owner's lists, made before any emergency. `scripts/audit.sh` warns while a skip is in force and fails once its date has passed.
- May be skipped for a while: <checks, by the names used here, for example `full end-to-end suite`>.
- Never skipped: `secret scan`, `tests for what changed`, <the checks on the strongest-tier areas>.
- A skip is one line, removed when the check is back; moving the date is the owner's decision:
  Skipped until YYYY-MM-DD: `<check>` — <why>; restore: <what brings it back>.

## Evidence levels (every report: what changed, what it ran on, one level, what it does not cover)
- MEASURED: observed on the real thing (the device, production data, the published page).
- REPRODUCED: the failure and its disappearance were both shown, on a stand-in.
- INFERRED: reasoned from reading; nothing was run. A figure computed from assumptions is inferred: name them.
- UNVERIFIED: could not be established; say what is missing. A check that could not run is unverified, never
  passed. A failure followed by a pass on rerun, with nothing changed, has not passed.

## Where knowledge lives
- Where a description and the code disagree, the code wins: correct the document in the same commit. A rule
  in this file is not a description: it binds until it is changed here, whatever the code does.
- Rules a session must always hold: this file. Why, history and dead ends: `wiki/` (read `wiki/index.md` and
  the relevant page before working on a subsystem). Intended behaviour: the spec. Reasons for one change: its
  commit body. Nothing about this project goes in `~/.claude` memory.
- Hand-off file (what is in flight, what the owner was told, this run's limits, the next step): `<HANDOFF.md>` on branch
  `<the run's branch>`, written and committed by the main session only. Read it first after a compaction or a fresh
  start (`git show <the run's branch>:<HANDOFF.md>` from another checkout). Waiting on the owner: `<WAITING-ON-OWNER.md>`.
- Handing work to an agent: `BRIEF.md` (copied from the kit unchanged).

## When to open the kit's reference
The kit is at `<path to the kit on this computer>` and stays outside this repository; a cloud session and
another person's clone do not have it, and work from this file alone. At each moment below, open the
heading in the kit's `REFERENCE.md` and read its "In short" list first, where it has one.

| When | Heading |
|---|---|
| The owner hands over work and leaves; any run nobody will watch | "Unattended running and reporting" |
| An action outside git while the owner is away | "Pre-authorised actions" |
| Work that will outlast this session; a fresh session finds a hand-off file with work in flight | "Runs that outlast one session" |
| Starting a helper or a second builder | "Parallel work and subagents" |
| Before starting agents or heavy jobs, and at every check-in | "Machine limits", inside "Runs that outlast one session" |
| A document the owner must review or decide from; a new version handed to the owner | "Evidence levels and reports"; "Stages of done", inside "Runs that outlast one session" |
| A review rejected twice; a fix that failed; about to add a watcher, a gate, a queue or a timer | "Models and review", "Bugs" and "What not to adopt early", inside "Runs that outlast one session" |
| After a Claude Code upgrade | "Wall test" and "Canaries": run the machine-level proofs again |

## Commands and quirks
- test: `<command>`; lint: `<command>`; run: `<command>`
- <One line for each thing about this machine, mount or target that a new session would trip on.>

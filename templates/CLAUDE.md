# <Project name>

<One sentence: what this is and who uses it.> Stack: <language and runtime versions, framework, key dependencies>.
Harness seeded from claude-harness-kit at commit <kit commit> on <YYYY-MM-DD>.

## Intended target
<The real device or service this must work on, its OS and version, and the data it runs with.>
First end-to-end loop: <the user action> ran on <device or service, OS and version, data used> on <YYYY-MM-DD>.
A simulator, a mock or an in-process test client is a stand-in, not the target.
Dev and production data: <what is synthetic, what is real, whether real data or credentials ever reach the agent>.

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
- Stop and ask before any action that cannot be undone and is not already allowed. A prompt is a pause, not a control.
- A denied action that touches credentials is reported, never rephrased or routed around. Never print a secret or test with a real one.

## Pre-authorised for unattended runs
- None. <Only the owner adds one, in this form: Pre-authorised until YYYY-MM-DD: `Bash(<exact command, no wildcard>)` — <what it may act on; the limit the tool enforces>. Remove it when the run is over.>

## How we build here
- Small logical commits with real messages, staging named paths; nothing commits automatically; report work left uncommitted. Branch once anyone else shares the repository. A push is a separate, explicit gate.
- Derive computed values in the API or service layer, not the client.
- After about two failed tries at one idea, stop: instrument, find the cause, change approach.
- Check any external API against the installed version, not memory; pin versions.
- Before a change to state outside git (a database, a deploy, hosted configuration), snapshot a way back.

## Done means
- <the check that decides done: the command and the result it must give>
- `bash scripts/audit.sh` ends with a `RESULT:` line and exit code 0 <delete until the audit exists>.

## Evidence levels (every report: what changed, what it ran on, one level, what it does not cover)
- MEASURED: observed on the real thing (the device, production data, the published page).
- REPRODUCED: the failure and its disappearance were both shown, on a stand-in.
- INFERRED: reasoned from reading; nothing was run.
- UNVERIFIED: could not be established; say what is missing. A check that could not run is unverified, never
  passed. A failure followed by a pass on rerun, with nothing changed, has not passed.

## Where knowledge lives
- The code wins over a stale document. Correct the document in the same commit.
- Rules a session must always hold: this file. Why, history and dead ends: `wiki/` (read `wiki/index.md` and
  the relevant page before working on a subsystem). Intended behaviour: the spec. Reasons for one change: its
  commit body. Nothing about this project goes in `~/.claude` memory.

## Commands and quirks
- test: `<command>`; lint: `<command>`; run: `<command>`
- <One line for each thing about this machine, mount or target that a new session would trip on.>

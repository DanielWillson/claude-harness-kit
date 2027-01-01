# Templates

An index of the files in this folder and where each one goes. The rules behind them are in
`../REFERENCE.md`; the heading to open is named beside each file.

The settings files are strict JSON. One `//` comment makes Claude Code silently ignore the whole
file, with no error. Notes belong here or in the project's `CLAUDE.md`, never in the JSON.

## Settings

| File | Goes to | Notes |
|---|---|---|
| `managed-settings.template.json` | `/Library/Application Support/ClaudeCode/managed-settings.json` (macOS), placed by hand, owned by root | The machine-level file: sandbox, locks, the hard deny list, the two canaries. One per computer, no project names. A repository can carry this template but can never activate it. See "Machine-level safety". |
| `project.settings.json` | `<repo>/.claude/settings.json`, committed | The project's `allow` and `ask` rules, its hosts, its secret denies and a small copy of the deny list for cloud sessions and computers without the machine-level file. Replace the example commands with the project's own. See "Project settings and permissions". |
| `project.settings.local.json.example` | `<repo>/.claude/settings.local.json`, gitignored, per machine | Optional. The advisory `autoMode` policy, as strict JSON (it no longer contains comments; its notes are below). `scripts/audit.sh` warns if the copy is not strict JSON, on this machine only. |

Notes on the local file (they used to be comments inside it):

- It is per machine and per repository, and does not travel to teammates.
- `autoMode` is natural-language policy that tunes the auto-mode classifier. It is advisory and can be
  talked round, so it is a backstop and never a boundary; the boundaries are the `deny` and `ask` rules
  and the OS sandbox. Each list starts with `"$defaults"`, which extends the built-in policy instead of
  replacing it. Add entries after it, for example `"Source control: github.com/your-org only."` under
  `environment`, or `"Never send repository contents to a third-party API."` under `hard_deny` (and make
  a true non-negotiable a `deny` rule as well).
- To switch the sandbox on for this repository only (when the machine-level file does not already do it),
  add this beside `autoMode`, then restart:
  `"sandbox": { "enabled": true, "failIfUnavailable": true, "allowUnsandboxedCommands": false }`

After installing or changing any of these: run `claude doctor` and `/status`, restart, then run the
wall test and the canaries in "Machine-level safety" and the push-path test in "Git and GitHub".

## Hooks

| File | Goes to | Notes |
|---|---|---|
| `pretool_guard.py` | `<repo>/hooks/pretool_guard.py` | Optional. Only for a project that handles credentials. Its settings entry needs `"onFailure": "block"`. Its own canary is `kit-canary-guard --probe`, which no deny rule names. See "Hooks and guards". |
| `pretool_guard.selftest.sh` | `<repo>/hooks/pretool_guard.selftest.sh` | Run with `bash hooks/pretool_guard.selftest.sh`; wire it into CI. |

## Pre-authorised actions

| File | Goes to | Notes |
|---|---|---|
| `preauthorised-action-example.py` | `<repo>/scripts/`, renamed, only when the owner will pre-authorise an action | The pattern for a tool safe to pre-authorise: it enforces the exact input, a cap, an end date and its own digest, and skips what is already done. Replace its marked stand-in. Allowed by its exact command, which no `ask` or `deny` rule may match. See "Pre-authorised actions". |
| `preauthorised-action-example.selftest.sh` | beside the copy | Run with `bash <selftest> <tool>`; adapt it to the real action and wire it into CI. |
| `push-run-branch.py` | `<repo>/scripts/push-run-branch.py`, only when the owner will let a run push its own branch | No arguments. Pushes exactly the branch named in the owner's `approvals/push-run-branch.json`, never forced, never the default branch. Allowed as `Bash(python3 scripts/push-run-branch.py)`; the `ask` on `Bash(git push *)` stays. |
| `push-run-branch.selftest.sh` | beside the copy | Run with `bash <selftest> <tool>`; it uses a local bare repository as the remote. |

The approval files go in `approvals/` at the root of the main checkout, written by the owner and denied
to the agent (`Edit` and `Write` denies and `sandbox.filesystem.denyWrite`; the fragment is in
"Pre-authorised actions").

## GitHub level and outside review

| File | Goes to | Notes |
|---|---|---|
| `github-level.py` | `<repo>/scripts/github-level.py` | `show` and `plan 1\|2\|3` read only; `set` is the owner's (`--i-am-the-owner`) and changes one ruleset of its own. Deny `Bash(python3 scripts/github-level.py set*)` to the agent. See "GitHub levels". |
| `github-level.selftest.sh` | beside the copy | Run with `bash <selftest> <tool>`; it uses a fake `gh`, nothing reaches GitHub. |
| `outside-review.py` | the owner's `~/.local/bin/outside-review`, only where the owner allows code to go to another provider | Sends `git diff BASE...HEAD` and a requirements file to another company's model in its read-only mode; saves the answer as a claim to check. Needs the settings exception in "Outside review". |
| `outside-review.selftest.sh` | used from the kit | Run with `bash <selftest> <tool>`; it uses a fake reviewer, nothing is sent. |
| `OUTSIDE-REVIEW.md` | read from the kit | The guide to the wrapper: set-up steps for the owner, running a review, handling the answer, known limits. |
| `outside-review-prove-live.py` | run by the owner from the kit | One small real call showing a live review obeys the file limits. Once per upgrade of the reviewer's tool. |
| `contract-no-loss.py` | used from the kit | Adoption of a repository with a long contract: `python3 contract-no-loss.py OLD NEW [PAGE ...]` fails unless every sentence of the old contract is present word for word in the new one or in a page it names. It does not prove a moved rule is still read. |
| `contract-no-loss.selftest.sh` | used from the kit | Run with `bash <selftest> <tool>`. |

## CI

| File | Goes to | Notes |
|---|---|---|
| `ci-audit.yml` | `<repo>/.github/workflows/audit.yml` | Runs `scripts/audit.sh`. Fails on the audit's exit code, and also if the audit never printed its `RESULT:` line. Warnings do not fail it. See "Checks, audit and CI". |

## Handing work over

| File | Goes to | Notes |
|---|---|---|
| `BRIEF.md` | `<repo>/BRIEF.md`, copied unchanged at setup | The brief: a check written first by a different session from the builder, frozen during the run. Copied so later sessions can read it. See "Checks, audit and CI". |
| `check-in.md` | `<repo>`, only for runs left unwatched for longer than about half a day | The steps of the hourly check-in. See "The check-in and the context marks". |
| `walk.md` | `<repo>`, only for a product with screens whose owner wants walks | Using the released product as a person would, and what happens to each finding. From one project's practice; not yet tried with this kit. See "Optional parts that exist". |
| `CLAUDE.md` | `<repo>/CLAUDE.md` | The starter contract file for a project. See "Wiki and knowledge". |
| `WORKING-WITH-THE-OWNER.md` | `<repo>/WORKING-WITH-THE-OWNER.md` | How agents write to the owner, keep going, keep records and check work. The project's `CLAUDE.md` pulls it in with one line, `@WORKING-WITH-THE-OWNER.md`. Fill in who the owner is. |
| `review-page/review.py` | Used from the kit; not copied | Renders Markdown into one HTML page for the owner's review. `review-page/template.html` is its page template and `review-page/selftest.sh` its self-test. |

```sh
python3 templates/review-page/review.py DECISIONS.md REPORT.md -o report.review.html --title "Title"
```

## Thin worktrees

The `worktree.symlinkDirectories` and `worktree.sparsePaths` example is in `../REFERENCE.md`,
"Parallel work and subagents". The key names were read from documentation in December 2026 and
have not been exercised here.

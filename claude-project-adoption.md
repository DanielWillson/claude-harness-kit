# Adopting the kit in an existing repository

For the agent bringing a working project up to the kit's standard. The first job is not to break what
works. Read `claude-project-kickoff.md` first: its "Rules that hold throughout" apply here unchanged, and
this guide points at its steps. Procedures are in `REFERENCE.md` under the headings named; the fuller
version of this path is under "Adoption of an existing repository".

The kit stays outside the project. Copy the files a step names; do not commit the kit's guides.

## Order

Evaluate (read only), interview (one batch), propose (approved), settings and secret triage, baseline and
audit, `CLAUDE.md`, wiki, then go on incrementally. Nothing is edited until the owner approves the written
proposal in step 3.

## 1. Evaluate, read only

- **What already does the kit's jobs under another name:** an `AGENTS.md` or `CLAUDE.md`, a docs folder, a
  Makefile or CI pipeline, lint configuration, git hooks, tests. The kit adapts to these. Never replace a
  check that already fires with the kit's version of it.
- **Safety facts:** is a secret tracked in git, in history and not only in the working tree? Is there a
  `.claude/settings.json`, and what does it allow? Who else commits? What are the real sensitive paths?
- **Evidence:** what does `git log` show breaks repeatedly? Where do the tests exercise real behaviour?
  What conventions does the code follow in practice? Which documents contradict the code or each other?

## 2. Interview, one batch

Confirm from the repository what it already states (stack, daily commands, deploy target). Ask only what
the owner alone knows, each with your recommended default where one exists:

- Which tests are trusted, and which module people are afraid to touch.
- What has gone wrong repeatedly.
- What is about to change: a migration, a rewrite, a new committer.
- How much process the people here will keep up. A gate people switch off is worse than none.
- Anything you inferred or could not settle, such as a convention or a document that contradicts the
  code. Ask; do not guess. A wrong line in `CLAUDE.md` is followed with confidence.
- The kickoff's intake questions 2 and 5 (the intended target; what ships or acts outside git), if the
  repository does not answer them.

## 3. Propose

Write the proposal: the gaps; what would be added or changed, in what order and why; what will not be
done (the existing checks that stay, the kit parts this project does not need); and the risk each change
carries to current behaviour. Have a fresh session attack it, then put it to the owner. The owner reads
one or two screens: what is wrong today that matters, what you would do, and the decisions, each able to be
answered without the rest. The inventory, the comparisons and the method go in files the page links to,
not in the page. A decision the owner cannot answer from its own paragraph is not ready to ask. Render it with
`python3 templates/review-page/review.py PROPOSAL.md -o proposal.review.html` if it holds decisions for
the owner. Edits begin after a yes. No answer is not a yes: what changes in a working repository is the
owner's choice. Once it is approved, kickoff rule 5 applies inside it: a choice that can be undone you
make and record; anything else waits.

## 3a. When the repository already has a developed contract

Some repositories have more rules than the kit does. There the work is reorganising without loss, not
adding. Do these before the proposal, and put their results in it.

- **Inventory first.** List every rule in the existing contract and settings, and what enforces each (a
  settings rule, a named test, a check, or nothing). After the change every one is accounted for: kept,
  moved (where), or dropped (why). Have a fresh session check the list against the result.
- **Nothing that enforces gets weaker.** This covers settings and written rules as well as checks. Where
  the repository is stricter than a kit template, the repository's version stays. Where the kit is
  stricter, propose it.
- **Shortening the always-loaded file:** move, do not delete. Keep in it only what every session needs:
  the hard rules and what enforces them, what needs the owner, how to run and test, and a table of
  "before doing X, read Y". Everything else goes under stable headings read one at a time. Remove real
  people's and accounts' details on the way. List anything dropped, and why, at the end.
  A rule on a page an agent must choose to open is weaker than one it is handed, so prefer moves the
  tool makes for it: a file in `.claude/rules/` with `paths:` at its top is loaded when a session reads
  or edits a matching file, which suits rules about one part of the code (check the current Claude Code
  documentation for how subagents and worktrees load them, and test that it loads). Rules with no such
  moment stay. And stop the growth: every new line names what enforces it or the line it replaces.
- **Test it with questions.** Write about twenty questions from the repository's own incidents, each with
  the right answer and where it is written. Have a weaker model answer them from the old contract and
  from the new one, and have a third agent grade both without knowing which is which. A wrong answer
  that appears only after the change is a lost rule. A question both get wrong is a rule neither states.

## 4. Settings, and any tracked secret

The repository's settings are the same as for a new project and are not optional: kickoff Steps 0, 2 and
3 (the machine-level rules, the committed `.claude/settings.json` with its secret denies and `ask` rules
on push and merge, and the choice of who may merge). Two things differ here:

- **Find out which settings are really in force.** Compare the contract's list of gated commands with
  the settings file by script, and try each gate with a harmless form of the command. In the desktop app
  a session in a worktree reads the main checkout's settings: check that checkout is current
  (`REFERENCE.md`, "Changing settings").

- **A secret already tracked in git is an incident, handled before anything else.** If it may still be
  usable, tell the owner at once to revoke or rotate it (their step, and the first one). Add the file to
  `.gitignore` and run `git rm --cached` on it. History still holds the old value, and purging history
  is a separate, risky operation. Then make sure `scripts/audit.sh` fails on a tracked
  secret. See `REFERENCE.md`, "Recovery and incident".
- **If other people commit,** the new `ask` and `deny` rules arrive as a pull request with a one-line
  reason each, not as a silent change.

## 5. Pin the baseline before improving anything

- Copy `claude-audit-base.sh` to `scripts/audit.sh` and point its TOOLING section at the commands the
  team already runs. Its first job is to make the existing checks runnable with one command.
- If there is a calculation or aggregation layer whose outputs must reconcile, capture its current
  outputs as a committed test before any refactor.
- If there is no test the team trusts, build one end-to-end test through the core path first, on the
  intended target or as close as this machine allows, and say what stands in for what. This is the
  existing project's version of the kickoff's first real loop.

## 6. `CLAUDE.md` from evidence

- Start from `templates/CLAUDE.md`. If an `AGENTS.md` or `CLAUDE.md` exists, edit it in place towards the
  template: one physical file, the other name a symlink.
- Every line is checked against the code when it is written. If you cannot point at the file that makes
  it true, it does not go in. Delete what the code contradicts.
- Keep the template's "Where knowledge lives" section as it is.
- If the repository has no rules for how agents work with the owner, propose
  `templates/WORKING-WITH-THE-OWNER.md` and its one `@` line in `CLAUDE.md` (kickoff, Step 5). Where it
  has such rules, they stay.
- Record the kit commit and date in the template's "Harness seeded from" line. It records the original
  seeding and is not updated on a later review.

## 7. The wiki, from history

Follow `llm-wiki-kickoff.md`. An existing project has real incidents and decisions: take the first three
to five pages from `git log`, the issue tracker and post-mortem threads. Move good existing documents in
and add frontmatter; do not regenerate them. A small, stable project may stop at detailed commit bodies
and audit checks, and say so.

## 8. From here on

The rest arrives when a real event calls for it, not as one large change:

- A bug is fixed at its cause and the outcome a user would see is tested. A line in `CLAUDE.md`, an audit
  check or a wiki page is added only where it would stop the failure coming back, and a check records why
  it exists.
- The first real credential brings `REFERENCE.md`, "Secrets". A second committer brings branch protection,
  CODEOWNERS and the audit in CI (`REFERENCE.md`, "Git and GitHub").
- Work is handed over with the brief and reported with evidence levels, as in the kickoff. Copy
  `templates/BRIEF.md` unchanged to the repository root the first time, so later sessions can read it.
- Parallel, unattended and long-running work come last. The kickoff's sections on them ("Unattended
  running", "Long runs", "Parallel work", "Machine load") apply unchanged.

## Done enough

- The committed settings are proven to block: an attempt to read a throwaway `.env` is refused.
- `bash scripts/audit.sh` runs the team's real checks and fails on a tracked secret.
- `CLAUDE.md` holds only lines backed by the code, plus "Where knowledge lives".
- The wiki has at least three real incident or decision pages, or has been put off on purpose.
- The next bug is fixed at its cause with the user-visible outcome tested.

Show this with the audit's `RESULT:` line and the results of the blocking attempts, not by reading this
list back.

## When the kit has moved on

If the owner has asked for other work in the same breath, and it will outlast one session, do two things
before that work and before the rest of this section: create the hand-off file, and copy
`templates/WORKING-WITH-THE-OWNER.md` into the project with its `@` line in `CLAUDE.md` (kickoff, "Long
runs"). They take minutes, and without them an interrupted run has nothing to resume from. In a trial, two
sessions in a row were stopped with no hand-off file because bringing the project up to date was last on
the owner's list.

Only when the owner asks; never on a schedule. Compare the kit as it is now with the commit recorded in
the "Harness seeded from" line of `CLAUDE.md` (`git -C <kit directory> log <that commit>..HEAD`). For each
change, judge whether it fits this repository, and propose: what to take, what to skip and why. Nothing is
applied without the owner's yes. Declining is a valid outcome; record declined items and their reasons in
the commit body of the change that applies the accepted ones, and do not raise them again unless the reason
no longer holds. The "Harness seeded from" line stays as it is.

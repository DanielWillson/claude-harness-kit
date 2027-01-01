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
  Is each git hook switched on in this clone (`git config core.hooksPath`), not merely present as a file?
  Which connected tools in this session can change other systems, and does anything limit them?
- **Where the build machinery lives:** scripts, queue, briefing rules, helper definitions and lessons
  that this project is built with but that sit outside the repository (a notes folder, a temporary
  folder, one person's memory files). List them. Propose moving in what is in use, as today's truth and
  without private details; say what stays private and why. In a repository more than a few months old, also count the product code by month
  (tests and generated files apart); where it grows faster than the product, say so in the proposal
  and point to "Keeping the code small" in the kit's `REFERENCE.md`.
- **An earlier kit:** check first whether this repository was already set up from the kit. If kit files
  are here, find the commit they came from (the "Harness seeded from" line in `CLAUDE.md`, else
  `HARNESS_LOG.md`, which older kits seeded), list what an earlier review declined, and work from "When
  the kit has moved on" at the end of this guide, using steps 1 to 3 for the evaluation and proposal.
  Older copies carry faults since fixed. Look for: a wiki engine whose `reconcile` moves its
  marker every time it runs (do not run it in this read-only step); an audit that looks for a rule's
  text anywhere in the settings file, so a rule moved from `deny` to `allow` still passes; and a hook
  that commits automatically (the kit ships none now). Removing that hook is the owner's decision, and
  it also touches the audit checks that assert it, its status message in settings, comments in the
  commit hook and any page that documents it. A fourth is a log that every
  change adds a line to (`wiki/log.md`, `HARNESS_LOG.md`): two branches that both add a line conflict
  when they merge. Propose freezing each as an archive and reading history from git from then on
  (`python3 wiki/wiki.py log` in the current wiki engine; `git log` on the harness files), and remove
  any check or rule that requires the line. Other files an older kit seeded and no longer does
  (`HARNESS_MANIFEST.md`, the eval runner) stay if the project uses them.
- **Do the existing checks run where agents run them?** Run the audit, the tests and the lint from
  inside an agent session and read the cause of each failure. A check that cannot start under the
  sandbox (a cache folder it may not write) has not been checking anything. Compare this computer's
  machine-level file with `templates/managed-settings.template.json`, key by key, and list what it lacks.
- **This session's own tools:** list the tool servers this session has and match them against the
  project's own servers and production systems. A connected tool that reaches the project's real data
  is the first thing to report.
- **Recovery:** read the runbook's stop, revoke and restore steps against what is deployed today. Which
  data could not be recreated, and is there a backup of it?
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
- How work will be run here: in one sitting with the owner present, left unwatched or carried across
  sessions for up to about half a day, or left unwatched for longer. Say what the history suggests (how
  long sessions have run, whether anything ran unwatched, what was lost when one stopped), and ask all the same:
  history is a weak guide to what the owner wants next.
- The kickoff's intake questions 2 and 5 (the intended target; what ships or acts outside git), if the
  repository does not answer them.

## 3. Propose

Write the proposal: the gaps; what would be added or changed, in what order and why; what will not be
done (the existing checks that stay, the kit parts this project does not need); and the risk each change
carries to current behaviour. Have a fresh session attack it, then put it to the owner. The owner reads
one or two screens: what is wrong today that matters, what you would do, and the decisions, each able to be
answered without the rest. The inventory, the comparisons and the method go in files the page links to,
not in the page. A decision the owner cannot answer from its own paragraph is not ready to ask.

- Working papers (the inventory, the questions, the proposal) go in one new untracked folder inside the
  repository, so the owner can open them from the app, named to the owner first. That is the only write
  before the yes. The kit is read, never changed.
- The page puts decisions first. Where "one or two screens" and "each decision answerable alone"
  conflict, the second wins: six decisions written that way run to about 1,200 words.
- Before a helper's inventory reaches the owner, the main session rechecks the claims that would cost
  most if wrong.
- A decision the owner has recorded is listed, not proposed again, even where the kit is stricter.
- The proposal always carries the decision "How work is run here" (kickoff, Step 5, item 10), with your
  recommendation and what each answer keeps ready, unless the owner has already recorded it. It is never
  left for later and never dropped because the repository is small: the owner may choose the smallest
  answer, but the owner chooses. Read the "In short" lists under `REFERENCE.md`, "Runs that outlast one
  session", before writing it. Nothing is edited before the yes, so here an unanswered question stays
  in the proposal: the kickoff's "record your recommendation" applies only once edits are approved.
- A decision the owner puts off ("leave it for now") is recorded as declined, with the date, and is not
  raised again unless something changes.
- A correction to an out-of-date sentence shows the old and new wording. A sentence that looks stale may
  still be a rule for the case it was written for; where a sentence and its enforcement disagree,
  consider fixing the enforcement.
- Files the agent is blocked from editing (settings, hooks) are prepared as a proposed file the owner
  puts in place, so the work ends as a pull request plus that step. Where the settings file is tracked
  and protected, the agent may also be unable to switch branches or merge across the change: the commit
  and the final merge are then the owner's too. Say so in the proposal.
- If no reviewer from a different model family is available, say in the pull request that every fresh
  read was by the same family.
- If the proposal holds decisions for the owner, render it:
  `python3 templates/review-page/review.py PROPOSAL.md -o proposal.review.html`. Mark your
  recommended option with `[default]`; the script's opening comment gives the format.

Edits begin after a yes. No answer is not a yes: what changes in a working repository is the
owner's choice. Once it is approved, kickoff rule 5 applies inside it: a choice that can be undone you
make and record; anything else waits.

## 3a. When the repository already has a developed contract

Some repositories have more rules than the kit does. There the work is reorganising without loss, not
adding. Do these before the proposal, and put their results in it. Where no rule will be moved, cut or
reworded (the change only adds enforcement), the first two below are enough: skip the rest and say so.

- **Inventory first.** List every rule in the existing contract and settings, and what enforces each (a
  settings rule, a named test, a check, or nothing). After the change every one is accounted for: kept,
  moved (where), or dropped (why). Have a fresh session check the list against the result. For a
  contract of hundreds of rules: helpers take it by line range, each opening what a rule names; a script
  confirms every non-blank line falls inside some row; you recheck the claims that cost most if wrong.
- **Nothing that enforces gets weaker.** This covers settings and written rules as well as checks. Where
  the repository is stricter than a kit template, the repository's version stays. Where the kit is
  stricter, propose it. Where the repository already hands every helper a stricter brief, fold the
  content of `templates/BRIEF.md` into that brief; a second, looser file is a step down. Where a kit word
  already means something here (an evidence level, a file name such as `REFERENCE.md`), pick another.
- **Shortening the always-loaded file:** move, do not delete. Keep in it only what every session needs:
  the hard rules and what enforces them, what needs the owner, how to run and test, and a table of
  "before doing X, read Y". Everything else goes under stable headings read one at a time. Remove
  customers' and accounts' details on the way; the owner's own name on dated decisions is the owner's
  choice. List anything dropped, and why, at the end. Read the record of any earlier shortening first.
  Prove the move by script, not by a reader (`templates/contract-no-loss.py`, or the repository's own
  tool where it has one): every sentence of the old file is present word for word in
  the new file or in a page it names, and a test keeps a saved copy of what moved. That a test backs a
  rule is not reason enough to move it: a test catches a change that breaks behaviour, not new code
  written by an agent that never read the rule.
  A rule on a page an agent must choose to open is weaker than one it is handed, so prefer moves the
  tool makes for it: a file in `.claude/rules/` with `paths:` at its top is loaded when a session reads
  or edits a matching file, which suits rules about one part of the code (check the current Claude Code
  documentation for how subagents and worktrees load them, and test that it loads). Rules with no such
  moment stay. And stop the growth: every new line names what enforces it or the line it replaces.
- **Test it with questions.** Write about twenty questions from the repository's own incidents, each with
  the right answer and where it is written. Have a weaker model answer them from the old contract and
  from the new one, and have a third agent grade both without knowing which is which. A wrong answer
  that appears only after the change is a lost rule. A question both get wrong is a rule neither states.
  The "before" half runs before the proposal; the "after" half runs on the changed contract before the
  pull request opens. Answerers work in a copy without the answer key. A helper is handed the
  always-loaded file without opening anything, so add questions whose answers moved, and record which
  pages each answerer opened: that is the test of whether a moved rule is still found.

## 4. Settings, and any tracked secret

The repository's settings are the same as for a new project and are not optional: kickoff Steps 0, 2 and
3 (the machine-level rules, the committed `.claude/settings.json` with its secret denies and `ask` rules
on push and merge, and the choice of who may merge). Three things differ here:

- **Find out which settings are really in force.** Compare the contract's list of gated commands with
  the settings file by script, and try each gate with a harmless form of the command. In the desktop app
  a session in a worktree reads the main checkout's settings: check that checkout is current
  (`REFERENCE.md`, "Changing settings"). A blocked command the agent can check alone, because the refusal
  comes back to it; an ask-first rule can only be shown firing with the owner watching, since a command
  that asked and was approved looks the same to the agent as one that never asked. Check too that a
  gated command with no settings entry fails the repository's audit and does not merely warn, and,
  where the project has its own command-line tool, that the audit asks the tool which commands exist.
  A probe that the session's own safeguards refuse is not retried in another form (in one adoption,
  auto mode refused a second spelling of a gated command as an attempt to get round oversight): record
  that gate as unverified and give the owner the exact probe to run.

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
- Before trusting that an existing check passes, show it failing on a planted fault. In one adoption a
  package scan had said "none" for months while scanning the wrong thing, and a first repair would have
  turned a false alarm into a false all-clear.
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
- Add the template's "How work is run here" section with the owner's answer, and keep ready what that
  answer needs, and the walk page where the product has screens (kickoff, Step 5, item 10). This is
  where it is set up; it starts no run.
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
- Work is handed over with the brief and reported with evidence levels (`REFERENCE.md`, "The brief" and
  "Evidence levels and reports"). Copy
  `templates/BRIEF.md` unchanged to the repository root the first time, so later sessions can read it.
- How work is run was decided in the proposal and set up in step 6. Several builders at once, a merge
  queue and standing helpers wait for their triggers, named in `CLAUDE.md`, "How work is run here". The
  table in `templates/CLAUDE.md`, "When to open the kit's reference", names the `REFERENCE.md` heading
  for each.

## Done enough

- The committed settings are proven to block: an attempt to read a throwaway `.env` is refused.
- `bash scripts/audit.sh` runs the team's real checks and fails on a tracked secret.
- `CLAUDE.md` holds only lines backed by the code, plus "Where knowledge lives" and "How work is run
  here", which holds the owner's answer (or your recommendation, marked as not yet confirmed).
- The wiki has at least three real incident or decision pages, or has been put off on purpose.
- The next bug is fixed at its cause with the user-visible outcome tested.
- A fresh session that did none of the work has tried to break the finished branch before it merges. In
  one adoption that second look found ten faults, four of them worth stopping the merge for.

Show this with the audit's `RESULT:` line and the results of the blocking attempts, not by reading this
list back.

## When the kit has moved on

If the owner has asked for other work in the same breath, and it will outlast one session, do two things
before that work and before the rest of this section: create the hand-off file, and copy
`templates/WORKING-WITH-THE-OWNER.md` into the project with its `@` line in `CLAUDE.md`
(`REFERENCE.md`, "Runs that outlast one session"). They take minutes, and without them an interrupted run has nothing to resume from. In a trial, two
sessions in a row were stopped with no hand-off file because bringing the project up to date was last on
the owner's list.

Only when the owner asks; never on a schedule. Compare the kit as it is now with the commit recorded in
the "Harness seeded from" line of `CLAUDE.md` (`git -C <kit directory> log <that commit>..HEAD`). For each
change, judge whether it fits this repository, and propose: what to take, what to skip and why. Nothing is
applied without the owner's yes. Declining is a valid outcome; record declined items and their reasons in
the commit body of the change that applies the accepted ones, and do not raise them again unless the reason
no longer holds. The "Harness seeded from" line stays as it is; where an older kit left the stamp only
in `HARNESS_LOG.md`, add the line to `CLAUDE.md` with that original commit. Under it, add or update one
line, `Kit reviewed through <commit> on <YYYY-MM-DD>.`, so the next review starts from there and not from
the seeding. Compare the two settings templates between the two commits as well as the log.

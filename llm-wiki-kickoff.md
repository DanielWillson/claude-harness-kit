# The project wiki: setting it up and keeping it true

For the agent creating or maintaining a project's wiki. The wiki is a folder of Markdown pages in the
repository, written and maintained by the agent, and checked against the code by a small script
(`wiki/wiki.py`). Every rule and procedure, including those left out here, is in `REFERENCE.md`, "Wiki and
knowledge".

## 1. When to have one

- Use a wiki for knowledge that is stable, bounded and interconnected, in a project worked on repeatedly:
  how subsystems work, why decisions were made, what was tried and failed.
- A throwaway does not need one. A small, stable project may use detailed commit bodies and audit checks
  instead. It is not for thousands of unrelated documents.
- It uses no embeddings, vector database or search index. Navigation is `index.md` and `[[wikilinks]]`.

## 2. Where knowledge goes

| Kind | Home |
|---|---|
| A rule every session must hold | `CLAUDE.md` (always loaded, kept short) |
| How something works, why, history, dead ends | the wiki (read on demand) |
| Intended behaviour | the spec |
| The reason for one change | its commit body |
| The owner's working style across projects | `~/.claude` memory, and nothing else goes there; anything a helper must follow is also written in `WORKING-WITH-THE-OWNER.md` |
| How agents work with the owner in this project | `WORKING-WITH-THE-OWNER.md`, pulled into `CLAUDE.md`; a standing instruction goes in the day it is given |

- Project knowledge never goes in `~/.claude` memory, project-scoped or global. It is not versioned, not
  shared and not checked, and a fact in global memory loads into every other project. If you find project
  knowledge there, move it into the repository and leave at most a one-line pointer.
- Do not delete a line from `CLAUDE.md` because the wiki also has it. Ask: would an agent that never opens
  the wiki reintroduce a bug or break a constraint without this line? If yes, it stays. Cut only
  explanation. After trimming, read the diff and ask the question of every removed line.

## 3. Rules for pages

1. **The code is the ground truth.** Check a page's claims against the source files it documents, never
   against other wiki pages, an old snapshot, a backup or memory. The code wins over a stale page.
2. **Every page lists the files it documents** in `code:`. That list is what the freshness commands work
   from. For a subsystem with no readable source in the repository (a hosted database, a no-code backend),
   extract its schema into a committed file and list that file; extract definitions only, never rows.
3. **A page with an empty `code:` is invisible to `reconcile` and `coverage`.** Give it
   `verified: YYYY-MM-DD`, the date it was last confirmed true by a person or by re-reading the cited
   source. `updated:` is the date it was last written. Move `verified` only on a real re-confirmation.
   `stale` lists such pages once `verified` is older than 180 days (`VERIFIED_MAX_AGE_DAYS`).
4. **Edit pages; never rewrite them wholesale.** A rewrite destroys accumulated corrections. When bringing
   existing documents in, move the files; do not regenerate their content.
5. **One concept per page.** About 200 lines is a prompt to consider splitting, not a limit. Split only if
   the new page would have a substantially different `code:` list.
6. **One claim, one home.** A finding's conclusion lives on the page whose `code:` ties to its evidence.
   Other pages link to it with one line. Cite the primary source and put it in `code:`, even if it is a
   Markdown file. `reconcile` compares a page with code, never page with page, so two pages can both pass
   and still contradict each other.
7. **Record why, and what failed.** An incident page runs: symptom, root cause, attempts that did not
   work and why, fix and current status. A decision page runs: context, options, decision, why.
8. **Link in the prose.** The first time a page mentions another documented concept, link it as
   `[[slug]]`. A `related:` list alone is too coarse.
9. **A status page kept by hand goes wrong fastest.** Give it a `code:` list and reconcile it like any
   page, or do not keep one and read status from the tests and `git log`.

## 4. Layout

```
wiki/
  SCHEMA.md      the wiki's own rules; read it first every time you touch the wiki
  index.md       catalogue: a short written intro plus a generated block
  tensions.md    register of conflicts awaiting a ruling; create it at the first conflict
  wiki.py        the maintenance script
  <type>/        pages, grouped by type
```

There is no `log.md`. `python3 wiki/wiki.py log` prints the wiki's history from git, so two changes made
at the same time never edit one shared file.

Page types that have earned their place for a codebase: `architecture/`, `features/`, `incidents/`,
`decisions/`, `runbooks/`. Choose your own for other kinds of project.

`SCHEMA.md` holds the page types, the frontmatter fields, the markers, the safety model, the maintenance
commands, and what the wiki deliberately does not do. Where `SCHEMA.md` and the script disagree, the
script is right; correct `SCHEMA.md` in the same edit.

Frontmatter:

```yaml
---
title: "..."
type: architecture
status: current
updated: YYYY-MM-DD
verified: YYYY-MM-DD
code: [path/to/source.ext]
related: ["[[other-slug]]"]
summary: "one line for the catalogue"
---
```

- `type` is one of the declared types. `status` is `current`, `planned`, `superseded` or `historical`; it
  describes the content, not a review state.
- `verified` is optional and only for pages with an empty `code:`.
- Wikilinks in `related:` must be quoted. A bare `[[x]]` breaks the YAML.
- `[[slug]]` is the file name without its extension and resolves anywhere under `wiki/`.

Markers, listed by the `gaps` command:

- `> ⚠️ GAP: <what is missing>`
- `> ⚠️ UNVERIFIED: <what needs checking on the real thing>`. The next session able to check it does so.
- `> ⚠️ CONFLICT: T-### — <the two readings>`. Never resolved silently; see section 8.

## 5. Setting it up

1. List what exists: current documents, `CLAUDE.md`, and anything about this project in `~/.claude`
   memory. The wiki supplies what is missing (usually the history of failures and decisions). It is not a
   second copy.
2. Choose the safety model and write it in `SCHEMA.md`. The default for a project driven by one owner and
   agents: no human review of pages; git is the record and the undo; reconciling against the code is the
   correctness check. The other model, for regulated or many-author work, adds pull-request review and a
   review status. Do not half-build the heavier one.
3. Create `wiki/`, `SCHEMA.md` and `index.md`. Copy the kit's `claude-wiki-base.py` to `wiki/wiki.py` and
   adapt its CONFIG block (the status values, the size and age thresholds). Add `wiki/.last-reconcile` to
   `.gitignore`. The script needs only Python 3.
4. Make sure `CLAUDE.md` tells every session to read `wiki/index.md` and the relevant page before working
   on a subsystem, and that project knowledge goes in the repository. `templates/CLAUDE.md` has both in
   "Where knowledge lives".
5. Bring existing documents in by moving them and adding frontmatter. Move project knowledge out of
   `~/.claude` memory. Write two or three real incident or decision pages from actual history (`git log`,
   changelogs). Do not backfill everything.
6. Fix every reference to a moved file. Old paths survive in code comments, configuration and other
   documents, in several forms (`docs/X`, `../docs/X`, bare `X`) and in every text file type. Search with
   a grep that does not honour `.gitignore`, and repeat until each old path returns nothing.
7. Wire it in: set `WIKI_LINT_CMD="python3 wiki/wiki.py lint"` in `scripts/audit.sh`; add a `/wiki`
   command (`.claude/commands/wiki.md`: Claude Code's usual place for a command; not exercised here) that
   runs the pass in section 7; and include the same pass in whatever already runs unattended.
8. Run `python3 wiki/wiki.py lint` and `python3 wiki/wiki.py index`, then commit.

For a migration, a trim of `CLAUDE.md` or a page split, have a session that did not do the work compare
the result with the original. For a small addition one pass is enough.

## 6. The commands

Run as `python3 wiki/wiki.py <command>`. Exit code 0 is clean (warnings allowed), 1 is errors or a check
that could not run, 2 is a usage error.

| Command | What it does |
|---|---|
| `lint` | Checks frontmatter, that every `[[link]]` resolves, that every `code:` path exists, and for orphan pages. Advises on oversize pages. Warns on a `tensions.md` row left `[open]` past 30 days. Never rewrites content |
| `index` | Regenerates the generated block of `index.md` from frontmatter. Touches only that block |
| `log [N]` | Prints the last N wiki changes from git (default 30). Nothing is written |
| `reconcile [RANGE] [--diff] [--mark-done]` | Lists pages whose `code:` files changed, committed since the last run and uncommitted, plus each listed page's linked neighbours. `--diff` prints the changes |
| `stale` | Pages whose `updated:` is older than the last commit to their `code:`, pages with uncommitted `code:` edits, and empty-`code:` pages whose `verified:` has run out |
| `coverage` | Source files no page documents. Advisory: a list and a count, never a failure |
| `gaps` | Every GAP, UNVERIFIED and CONFLICT marker |
| `metrics` | Counts of pages by type and status, oversize pages, markers and stale pages, and wiki commits per month |

- If the script cannot run a check, it reports that check as `UNCHECKED`, which is an error. It never
  passes silently.
- `reconcile` moves its marker (`wiki/.last-reconcile`, the last commit processed) only when nothing was
  listed. When pages were listed, repair them and then run `reconcile --mark-done`. An interrupted pass
  therefore lists the same pages again. If the recorded commit can no longer be found, for example after
  a rebase, the script falls back without failing.
- Change detection uses git (`git diff --name-only HEAD` plus the committed range), never file
  modification times. New untracked source files do not appear there; `coverage` finds those.
- A listed page means "review", not "rewrite". Read the diff, decide whether the documented part changed,
  then edit the page or refresh `updated:`.
- If you add a command, wire it in four places: the script's dispatch table, its usage text, the
  maintenance table in `SCHEMA.md`, and any command or audit text that names the commands.

## 7. The maintenance pass

A page made untrue by a change is corrected in the same commit as the change; that is the normal route.
This pass is the net for what that missed. Run it through `/wiki`, and inside any unattended run. In order:

1. `python3 wiki/wiki.py reconcile --diff`
2. Edit the listed pages against the changes shown.
3. For each listed page's linked neighbours, read both pages against their `code:` sources and fix any
   place where they state the same claim with opposite verdicts. Judge against the code.
4. `lint`, then `stale`, `coverage` and `gaps`. Fix what they report.
5. Spot-check: read the one or two pages with the oldest `updated:` against their `code:`; stub a page for
   any important source that has none; resolve one `gaps` item if you can.
6. Refresh the project `README.md` if the files in its `reconcile-code` anchor changed.
7. `python3 wiki/wiki.py index`
8. `python3 wiki/wiki.py reconcile --mark-done`, only after the listed pages are repaired and `lint` is
   clean.
9. Commit the Markdown only: `git add -- ':(glob)wiki/**/*.md'`, then commit with a message that says what
   changed. Never `git add -A` and never a bare `git add wiki/`. The commit message is the log.

Limits to know:

- Both triggers belong to this agent. Neither fires for another tool, a person's plain `git commit`, or
  CI. Where someone else commits, the check that covers everyone is `scripts/audit.sh` run in CI (it warns
  when a document falls behind its code and fails on a tracked secret). A git pre-commit hook does not run
  in CI.
- If the project ships by a deploy step, a file copy or an automatic merge and not by `git commit`, put
  the freshness check at that step or on the schedule. A commit-time check cannot guard what ships.
- In the default model nothing here waits on the owner. An unattended pass runs in its own worktree.

## 8. Conflicts you cannot settle

When two sources of equal standing disagree, or a page contradicts a rule in `CLAUDE.md`, do not pick a
winner.

1. Add a row to `wiki/tensions.md` (append only; no frontmatter):

   ```
   ## T-003 — [open] <the claim>: <page A> says X, <page B> says Y
   - Why neither is clearly primary.
   - Surfaced: YYYY-MM-DD
   ```

2. Put `> ⚠️ CONFLICT: T-003 — <the two readings>` on both pages.
3. When the owner rules, mark the row `[resolved]` with the decision and correct both pages to it.

Until then the row stays open and both pages keep the marker. `lint` warns on rows open longer than 30
days (`TENSION_MAX_AGE_DAYS`). An unanswered conflict is never treated as settled: which of two sources is
true is not a choice you may decide and record. Work that does not depend on it goes on.

## 9. Growth controls: what the wiki does not have

Name these in `SCHEMA.md` so a later session does not add them:

- no embeddings or vector search; no knowledge-graph database;
- no decay curves, confidence scores or memory tiers;
- no human review gates, if the default safety model was chosen;
- no change detection by file modification time;
- no blocking pre-commit gate on document freshness (warn at most), and no reliance on a git hook in CI;
- no duplicate-paragraph linter; no scan of every pair of pages at kickoff (optional later, for a large
  multi-author corpus only);
- no hand-kept log and no per-feature status checklist.

Also: do not backfill pages for everything, do not split a page whose parts share one `code:` list, and
do not move project facts into cross-project memory when the wiki grows. Incorrect context is worse than
missing context, which is worse than noise.

## 10. Git and secrets

- Commit at verified checkpoints. Branch before a large or risky change.
- Never commit a secret. `scripts/audit.sh` fails if a secret file is tracked.
- If the wiki is also an Obsidian vault, ignore per-user state with `**/.obsidian/workspace*.json`. A
  `.gitignore` pattern with a slash in it is anchored, so the leading `**/` is needed for nested paths.

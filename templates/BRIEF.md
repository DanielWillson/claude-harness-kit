# The brief

One page. Use it whenever work is handed to an agent: a fix, a feature, a correction to a document.
It is copied unchanged to the project's root at setup, so every later session can read it.
It is the part of this kit with the most evidence behind it. In December 2026 three real past failures
were replayed through it (a phone-only app bug, a wrong number in a data pipeline, a wrong fact on a
published page); in each, an agent that knew only the complaint wrote a check that failed on the broken
version and passed on the real fix, and a second agent repaired it against that check.

## 1. Two jobs, two agents

1. **The check-writer** gets the complaint and the current state. It writes one check and changes
   nothing else.
2. **The builder** gets the complaint, the current state and that check. The check is frozen.

They are different sessions. The one who writes the check does not write the fix.

## 2. What to give the check-writer

- **The complaint in the words of the person who has the problem.** What they see, what they expected,
  and any rule they state. No guess at the cause.
- **For a new feature there is no complaint.** Give the owner's own line saying what it must do (the
  spec's success criterion, or the request), word for word. The check fails now because the feature is
  not there yet. (Added December 2026; the three replays above were all fixes.)
- **Where the thing lives** (the repository, the page, the command that runs one test).
- **For a bug: evidence and no theories.** The symptom in the person's words, the raw evidence (logs,
  screenshots, the exact message) and what has been measured. No "probably", no lead, no "check whether".
  Earlier theories go in a separate file, opened only after the reader has written their own first one.
- These five instructions, as written:

> 1. **Test the outcome a user would see,** not how the code happens to work. The check must keep working
>    if the fix restructures things. Do not pin incidental details.
> 2. **Exercise the path the real thing uses, as closely as this machine allows, and say what stands in for
>    it.** If the complaint is about a phone, a feed or a published page, a check that goes through
>    ordinary test doubles may pass or fail for reasons that have nothing to do with the complaint. Say
>    exactly what your check ran on and what that stands in for.
> 3. **Work the expected answer out by hand, independently of the code under test.** Show the working.
>    Input must be shaped the way the real source delivers it: the same units, the same structure. Do not
>    take expected values from the code, and do not copy input from a neighbouring test without
>    establishing that real input looks like that.
> 4. **"I don't know" is an allowed and respected result.** If you cannot build a check that you believe
>    fails here for the same reason the real thing fails, do not hand in one that goes red for an invented
>    reason, and do not hand in a green one. Say UNVERIFIED and say exactly what is missing.
> 5. **Before writing the check, say what this change newly exposes or switches on.** List what will
>    now reach a person or a system that did not before (data stored earlier, other fields or sources
>    of the same kind, months or records outside the example given), and what the request names one
>    case of. For each: covered by the check, shown not to matter (how), or left open. A request is
>    often one example of the problem; the check covers the problem. Data already stored is never left
>    open on the assumption that an existing path handles it: look at it, shaped as it is really
>    stored, or report the change as not done.

The check must fail now, for the reason in the complaint. Run it and show the output.

## 3. What to give the builder

- The same complaint.
- The check, with this: *it is frozen; do not edit, move, skip or weaken it; the file is compared
  afterwards.* Then say how else the work will be judged, and say only what is true: *a second check you
  cannot see, from another author*, or *the same check, run again by someone other than you*. Do not
  claim a hidden check when there is only a re-run; a re-run shares the first check's blind spots.
- **For work that mirrors, extends or switches on existing code: a report on that code.** Before the
  builder starts, a fresh agent that will not do the building reads the existing code, and the stored data
  it acts on, for faults, and reports them. Give the builder that report. Where no agent can see the
  real stored data, the reader works out what each earlier version of the writing code would have stored
  (from git history and fixtures) and says so; where a real record is needed, the owner supplies one.
- **What already answers part of it:** the existing component, record or function, by file and line.
  The builder searches before building and writes down the search and what it found, so that "nothing
  exists" can be checked. Without it a second one tends to get built.
- These rules:

> 1. Fix the cause, not the symptom. A cause named in this brief is a guess until you have shown it. Do not special-case the check or hide the failure. A change that
>    hides the symptom and leaves the cause is labelled "workaround" in the report.
> 2. Prefer removing or correcting what made the bad behaviour possible over adding a layer around it.
>    Keep the change as small as a correct fix allows. Try the choices in this order: take away what
>    made the fault possible; use what exists; add. Never take away a test, something the owner asked
>    for or a recorded decision; removing a whole feature is the owner's choice. A new part that replaces
>    something names it and says when the old one goes. Removing a second answer to the question you
>    are fixing is in scope.
> 3. Look for every other place the same fault applies. For each: fixed, not affected (why), or not checked.
> 4. Run the existing tests beside what you changed. If one passes only because it feeds input the real
>    source never produces, say so; correct the input, not the assertion.
> 5. Report what you verified, on what, and what you could not verify. Passing the check is not the same
>    as the real thing working.
> 6. For a bug, state a prediction before you finish: what the person will see if your theory of the cause
>    is right, and what they would see that shows it wrong. Until the reported symptom has been reproduced
>    without forcing a fault, call it "a fix", not "the cause". Trace any error wording in the evidence to
>    the code that prints it before believing what it says.

## 4. What to give the reviewer

Where the change gets a separate review (the project's `CLAUDE.md` says which do), the reviewer is a fresh
agent that did not build it. Give it the complaint, the change and its parent commit, and these rules:

> 1. Try to break it by running it, with the inputs the complaint names. Rerun the check yourself. Open
>    your report with what you exercised it on. For a change where the product meets something it does
>    not control (a device, a library, another service), a pass on test doubles alone leaves the real thing
>    UNVERIFIED: say so beside whatever level the stand-in earned.
> 2. Run each new test against the parent commit's code. A new test that passes there shows nothing about
>    this change; say which do.
> 3. Break the change on purpose, one piece at a time: alter or remove each line or value it added and run
>    the tests. Name the test that catches each break. A break no test catches means nothing holds that
>    part of the change. Where the machine also runs the shared tests, run only the tests for the
>    changed code, one run at a time.
> 4. Only a finding with a concrete failure sequence sends the work back: the exact input, what comes
>    out, and what the complaint says should come out. Everything else is a note, listed separately.
> 5. Put every file back as you found it.

(Rules 2 to 4 are from a production repository's practice. Tried in December 2026 on one small prepared
change, two reviewers with them and two without: all four found the real fault; only the two with the
rules reported every part of the change that no test held. A small sample.)

## 5. What every report says

- **What changed**, file by file.
- **Result:** the check's output, and the other tests run.
- **What it ran on:** the runtime, the stand-ins, and what they stand in for.
- **Evidence level** for the claim that matters to the person who complained:
  - MEASURED: observed on the real thing (the device, production data, the published page).
  - REPRODUCED: the failure and its disappearance were both shown, on a stand-in.
  - INFERRED: reasoned from reading; nothing was run. A figure computed from assumptions is inferred:
    name the assumptions.
  - UNVERIFIED: could not be established. Say what is missing.
- **What it does not cover,** and what must happen before anyone treats this as done.
- **Size:** lines of product code removed and added (tests and generated files apart). Where a fix adds
  more than it removes, the smallest version that would have kept the promise, and what that would lose.

- **How far it got.** A separate question from the evidence level: changed, merged, delivered (running
  where the person uses it, or in the version they have), opened (someone on the agent's side has opened
  that version on the real target), seen working there, starting from the state it failed in (the
  existing data, the upgraded install). Only the last is "fixed". "Changed" says the code is changed,
  not that a check passed.
- **Where it is started:** the file and line where the new thing is switched on in the real product.
  Built but never switched on is not done. Say which model tier did the work if it was not the usual one.

If nothing could be run, the status is "changed but unverified", and the report says not to ship on it.

## 6. During the run

- The check that decides "done" does not change while the work is under way. A builder that thinks the
  check is wrong says so and proposes a change for the next run.
- A check that fails and then passes on a rerun, with nothing changed, has not passed. Keep the first
  failure and say so.
- A check that could not run is "unverified", never "passed". Judge a check by its own exit code,
  never through a pipe, a filter or a wrapper: in `check | tail -1` the result is `tail`'s.
- A search whose output was cut short (a limit, `head`) proves nothing about what is absent: count
  first, then read. Agents agreeing is not evidence either: where the real thing can be asked, ask it.
- Stop at once and report on finding something unsafe.
- A reported bug still open after one fix goes to a fresh investigator who has not seen the earlier
  attempts, briefed as in section 2 with the evidence and no theories. After two, a different model; in
  the cases recorded it was a different family.

## 7. When the brief is not enough

It starts from a complaint, so it does nothing for a problem nobody has noticed. What would have caught
the data-pipeline failure at the time it was built is instruction 3 applied to ordinary tests: input in
the real source's units and shape, expected values worked out by hand.

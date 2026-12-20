#!/usr/bin/env python3
"""A worked example of a tool that is safe to pre-authorise for an unattended run.

Copy it into the project (for example to scripts/), keep the checks, and replace the two
functions in the STAND-IN section with the project's real action and the real look-up of
whether that action already happened. Python 3, standard library only.

The tool itself enforces what the owner approved, so a line in CLAUDE.md and an allow entry
are not the only things standing between the agent and the action:

  (a) the exact input: the input file's SHA-256 must match the digest in the approval file;
  (b) a cap: at most `max_count` actions and at most `max_total` in all, checked before
      anything is done;
  (c) an end date: `until` in the approval file, read against the system clock;
  (d) safe to repeat: before each action it looks up whether that action already happened,
      by its reference, and skips it, so a run stopped halfway can simply be run again;
  (e) the tool's own SHA-256 is in the approval file, so editing the tool ends the approval;
  (f) --dry-run prints what would happen and changes nothing;
  (g) the exit code and one final line `RESULT: ...` say done, refused (why) or partly done.

The approval file is written by the owner. `--print-approval` prints the JSON for the owner
to review and save themselves; this tool never writes it.

Wiring (REFERENCE.md, "Pre-authorised actions"). Claude Code evaluates deny, then ask, then allow,
and the first match decides, so an allow entry beside a broader ask rule still prompts. The tool's
command must therefore be one that no ask or deny rule matches, allowed exactly, for example
`Bash(python3 scripts/ledger-entry.py --approval approvals/ledger-entry.json input/ledger-entry.csv)`.
The ask rules stay on the raw service commands. The allow entry may be permanent: the approval file,
kept in approvals/ where the agent cannot write (deny Edit/Write and sandbox denyWrite), is what the
owner grants and withdraws, and without it the tool refuses.

  python3 preauthorised-action-example.py --print-approval INPUT --until YYYY-MM-DD --target LEDGER
          [--max-count N] [--max-total X]
  python3 preauthorised-action-example.py --approval APPROVAL.json INPUT [--dry-run]

Input: a CSV file with a header line `ref,amount` and one action per row. `ref` names the
action (it is how a repeat is recognised); `amount` is a positive number.

Exit codes: 0 done (including "nothing left to do") and dry run; 1 refused, nothing done;
2 partly done (some actions done, then one failed: run the same command again).
"""
import argparse
import csv
import datetime
import decimal
import hashlib
import json
import os
import sys

EXIT_DONE, EXIT_REFUSED, EXIT_PARTLY = 0, 1, 2
APPROVAL_KEYS = ("tool_sha256", "input_sha256", "target", "max_count", "max_total", "until")


# ── STAND-IN: replace both functions with the project's real action ──────────────────────
# Here the "action" is appending one line to a local ledger file, and the look-up reads it.
# A real project looks the reference up in the real system (an order number, an idempotency
# key, a search for the sent message), never in a local note that could disagree with it.

def already_done(target, ref):
    """True if the action named `ref` has already happened at `target`."""
    try:
        with open(target, encoding="utf-8") as f:
            return any(line.split("\t", 1)[0] == ref for line in f if line.endswith("\n"))
    except FileNotFoundError:
        return False


def perform(target, ref, amount):
    """Do the action once. Raise on failure; return only once it has happened."""
    if os.environ.get("EXAMPLE_FAIL_REF") == ref:  # self-test seam; goes with the stand-in
        raise RuntimeError("stand-in failure requested for " + ref)
    with open(target, "a", encoding="utf-8") as f:
        f.write("%s\t%s\n" % (ref, amount))
        f.flush()
        os.fsync(f.fileno())

# ── end of STAND-IN ───────────────────────────────────────────────────────────────────────


class Refused(Exception):
    pass


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def tool_path():
    return os.path.realpath(__file__)


def read_input(path):
    """Return [(ref, Decimal amount)], refusing anything ambiguous."""
    rows, seen = [], set()
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None or [h.strip() for h in header] != ["ref", "amount"]:
            raise Refused("input's first line is not the header ref,amount")
        for n, row in enumerate(reader, start=2):
            if not row or all(not c.strip() for c in row):
                continue
            if len(row) != 2:
                raise Refused("input line %d does not have exactly two fields" % n)
            ref, raw = row[0].strip(), row[1].strip()
            if not ref or any(c in ref for c in "\t\r\n"):
                raise Refused("input line %d has an empty or unusable ref" % n)
            if ref in seen:
                raise Refused("input line %d repeats ref %s, so a repeat could not be told apart" % (n, ref))
            try:
                amount = decimal.Decimal(raw)
            except decimal.InvalidOperation:
                raise Refused("input line %d has an amount that is not a number" % n)
            if not amount.is_finite() or amount <= 0:
                raise Refused("input line %d has an amount that is not positive" % n)
            seen.add(ref)
            rows.append((ref, amount))
    return rows


def load_approval(path):
    if not os.path.isfile(path):
        raise Refused("no approval file at %s; the owner writes it (see --print-approval)" % path)
    try:
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
    except (ValueError, OSError) as e:
        raise Refused("approval file cannot be read as JSON: %s" % e.__class__.__name__)
    if not isinstance(a, dict) or any(k not in a for k in APPROVAL_KEYS):
        raise Refused("approval file must have these keys: " + ", ".join(APPROVAL_KEYS))
    try:
        a["max_count"] = int(a["max_count"])
        a["max_total"] = decimal.Decimal(str(a["max_total"]))
        a["until"] = datetime.date.fromisoformat(str(a["until"]))
    except (ValueError, TypeError, decimal.InvalidOperation):
        raise Refused("approval file has a cap or date that cannot be read")
    return a


def check(approval_path, input_path):
    """Every refusal happens here, before anything is done. Returns (approval, rows)."""
    a = load_approval(approval_path)
    if sha256_of(tool_path()) != a["tool_sha256"]:
        raise Refused("this tool has changed since the owner approved it, so the approval has ended")
    if not os.path.isfile(input_path):
        raise Refused("no input file at %s" % input_path)
    if sha256_of(input_path) != a["input_sha256"]:
        raise Refused("input file is not the one the owner approved (its SHA-256 differs)")
    today = datetime.date.today()
    if today > a["until"]:
        raise Refused("the approval ended on %s (today is %s)" % (a["until"], today))
    rows = read_input(input_path)
    if len(rows) > a["max_count"]:
        raise Refused("input has %d actions, over the approved maximum of %d" % (len(rows), a["max_count"]))
    total = sum((amt for _, amt in rows), decimal.Decimal(0))
    if total > a["max_total"]:
        raise Refused("input totals %s, over the approved maximum of %s" % (total, a["max_total"]))
    return a, rows


def run(args):
    a, rows = check(args.approval, args.input)
    target = a["target"]
    done = skipped = 0
    for ref, amount in rows:
        try:
            if already_done(target, ref):
                print("skip  %s (already done)" % ref)
                skipped += 1
                continue
            if args.dry_run:
                print("would %s %s" % (ref, amount))
                done += 1
                continue
            perform(target, ref, amount)
        except Exception as e:
            # Stop at the first outcome that cannot be established; a rerun looks each one up again.
            print("FAILED %s: %s" % (ref, e))
            print("RESULT: PARTLY DONE — %d done this run, %d already done, stopped at %s; "
                  "find out why, then run the same command again" % (done, skipped, ref))
            return EXIT_PARTLY
        print("done  %s %s" % (ref, amount))
        done += 1
    if args.dry_run:
        print("RESULT: DRY RUN — would do %d, %d already done; nothing changed" % (done, skipped))
    else:
        print("RESULT: DONE — %d done this run, %d already done" % (done, skipped))
    return EXIT_DONE


def print_approval(args):
    rows = read_input(args.print_approval)
    total = sum((amt for _, amt in rows), decimal.Decimal(0))
    until = datetime.date.fromisoformat(args.until)
    approval = {
        "tool_sha256": sha256_of(tool_path()),
        "input_sha256": sha256_of(args.print_approval),
        "target": args.target,
        "max_count": args.max_count if args.max_count is not None else len(rows),
        "max_total": args.max_total if args.max_total is not None else str(total),
        "until": until.isoformat(),
    }
    print(json.dumps(approval, indent=2))
    print("Input: %d actions, totalling %s. Review the JSON above; if it is what you approve, save it "
          "yourself where the agent cannot write. This tool does not save it." % (len(rows), total),
          file=sys.stderr)
    return EXIT_DONE


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print("RESULT: REFUSED — %s" % message)
        sys.exit(EXIT_REFUSED)


def main(argv=None):
    p = Parser(description="Example of a tool safe to pre-authorise (see the top of this file).")
    p.add_argument("input", nargs="?", help="the input file (CSV with header ref,amount)")
    p.add_argument("--approval", help="the approval file the owner wrote")
    p.add_argument("--dry-run", action="store_true", help="print what would happen; change nothing")
    p.add_argument("--print-approval", metavar="INPUT", help="print an approval for INPUT for the owner to review")
    p.add_argument("--until", help="with --print-approval: last day the approval holds (YYYY-MM-DD)")
    p.add_argument("--target", help="with --print-approval: what the action acts on (here, the ledger file)")
    p.add_argument("--max-count", type=int, help="with --print-approval: default, the input's count")
    p.add_argument("--max-total", help="with --print-approval: default, the input's total")
    args = p.parse_args(argv)
    try:
        if args.print_approval:
            if not args.until or not args.target:
                p.error("--print-approval needs --until and --target")
            return print_approval(args)
        if not args.input or not args.approval:
            p.error("give the input file and --approval")
        return run(args)
    except Refused as e:
        print("RESULT: REFUSED — %s; nothing was done" % e)
        return EXIT_REFUSED
    except (OSError, ValueError) as e:
        print("RESULT: REFUSED — %s: %s; nothing was done" % (e.__class__.__name__, e))
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main())

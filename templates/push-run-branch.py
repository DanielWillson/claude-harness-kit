#!/usr/bin/env python3
"""Push the unattended run's own branch, and nothing else, if the owner has approved it.

Copy to scripts/push-run-branch.py. Python 3, standard library only. Same pattern as
preauthorised-action-example.py: the tool itself enforces what the owner approved.

  python3 scripts/push-run-branch.py
      Takes no arguments. Reads the owner's approval file, approvals/push-run-branch.json, in the
      main checkout (so a run working in a worktree reads the same file). Refuses if the file is
      missing or unreadable, if this tool has changed since it was approved, if the end date has
      passed, if the branch is the default branch, if the current branch is not the named one, or
      if any argument is given. Then runs exactly `git push origin <branch>`: never --force, no
      refspec, so a branch that has moved on at the remote is refused by git, not overwritten.
      Pushing again when nothing changed is a no-op.

  python3 scripts/push-run-branch.py --print-approval BRANCH --until YYYY-MM-DD
      Prints the approval JSON for the owner to review and save themselves. Never writes it.

Wiring: allow `Bash(python3 scripts/push-run-branch.py)` exactly. The `ask` rule on
`Bash(git push *)` stays and does not match this command. Permission rules apply to the command
the agent issues, not to what a script then runs; whether the sandbox lets the script reach the
remote depends on the machine's network allowlist and credentials (kickoff, Step 0, item 7).

Exit codes: 0 pushed or already up to date; 1 refused, nothing done; 2 the push itself failed.
The last line is always `RESULT: ...`.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

APPROVAL = os.path.join("approvals", "push-run-branch.json")
KEYS = ("tool_sha256", "branch", "until")
EXIT_DONE, EXIT_REFUSED, EXIT_FAILED = 0, 1, 2
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._/-]*$")


class Refused(Exception):
    pass


def git(*args):
    r = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def tool_sha256():
    with open(os.path.realpath(__file__), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main_checkout():
    rc, common, _ = git("rev-parse", "--git-common-dir")
    if rc != 0:
        raise Refused("not inside a git repository")
    return os.path.dirname(os.path.abspath(common))


def default_branches():
    names = {"main", "master", "HEAD"}
    rc, out, _ = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if rc == 0 and out.startswith("origin/"):
        names.add(out[len("origin/"):])
    rc, out, _ = git("config", "init.defaultBranch")
    if rc == 0 and out:
        names.add(out)
    return names


def check():
    path = os.path.join(main_checkout(), APPROVAL)
    if not os.path.isfile(path):
        raise Refused("no approval file at %s; the owner writes it (see --print-approval)" % APPROVAL)
    try:
        with open(path, encoding="utf-8") as f:
            a = json.load(f)
        if not isinstance(a, dict) or any(k not in a for k in KEYS):
            raise ValueError
        until = datetime.date.fromisoformat(str(a["until"]))
    except (ValueError, OSError):
        raise Refused("approval file must be JSON with these keys: " + ", ".join(KEYS))
    if a["tool_sha256"] != tool_sha256():
        raise Refused("this tool has changed since the owner approved it, so the approval has ended")
    today = datetime.date.today()
    if today > until:
        raise Refused("the approval ended on %s (today is %s)" % (until, today))
    branch = str(a["branch"])
    if not NAME.match(branch) or branch.startswith("refs/") or ".." in branch:
        raise Refused("approved branch name %r is not a plain branch name" % branch)
    if branch in default_branches():
        raise Refused("%s is the default branch; only the run's own branch may be pushed" % branch)
    rc, current, _ = git("symbolic-ref", "--quiet", "--short", "HEAD")
    if rc != 0 or current != branch:
        raise Refused("the current branch is %s, not the approved %s" % (current or "(detached)", branch))
    return branch


def push(branch):
    r = subprocess.run(["git", "push", "origin", branch], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print(out)
    if r.returncode != 0:
        print("RESULT: FAILED — git push origin %s failed (exit %d); nothing was forced" % (branch, r.returncode))
        return EXIT_FAILED
    if "Everything up-to-date" in out:
        print("RESULT: DONE — origin/%s was already up to date" % branch)
    else:
        print("RESULT: DONE — pushed %s to origin" % branch)
    return EXIT_DONE


def main(argv):
    try:
        if argv[:1] == ["--print-approval"]:
            if len(argv) != 4 or argv[2] != "--until":
                raise Refused("usage: --print-approval BRANCH --until YYYY-MM-DD")
            approval = {"tool_sha256": tool_sha256(), "branch": argv[1],
                        "until": datetime.date.fromisoformat(argv[3]).isoformat()}
            print(json.dumps(approval, indent=2))
            print("Review it; if it is what you approve, save it yourself as %s in the main checkout, "
                  "where the agent cannot write. This tool does not save it." % APPROVAL, file=sys.stderr)
            return EXIT_DONE
        if argv:
            raise Refused("this command takes no arguments (got: %s)" % " ".join(argv))
        return push(check())
    except Refused as e:
        print("RESULT: REFUSED — %s; nothing was pushed" % e)
        return EXIT_REFUSED
    except ValueError as e:
        print("RESULT: REFUSED — %s; nothing was pushed" % e)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

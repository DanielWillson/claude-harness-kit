#!/usr/bin/env python3
"""Read, plan or set the GitHub level of this repository (REFERENCE.md, "GitHub levels").

Copy to scripts/github-level.py. Python 3, standard library only. Talks to GitHub only through
the `gh` command, signed in on this computer. Run it inside a clone of the repository.

  python3 scripts/github-level.py show
      Read-only. Says which level is actually in force on the default branch, what is missing for
      the next level, and anything that stops a level being enforced here. Last line:
      `RESULT: level N in force` or `RESULT: could not tell (why)`.

  python3 scripts/github-level.py plan 1|2|3 [--check NAME ...]
      Read-only. Prints exactly what `set` would change: the API call, its JSON body, and what it
      leaves alone. Level 3 needs the names of the checks that must pass (--check, repeatable).

  python3 scripts/github-level.py set 1|2|3 [--check NAME ...] --i-am-the-owner
      FOR THE OWNER ONLY. The agent never runs `set`: cover it with an `ask` or `deny` rule, for
      example deny `Bash(python3 scripts/github-level.py set*)`. Prints what it will do, makes ONE
      `gh api` call that creates or updates one ruleset named "harness-kit-github-level" (set 1
      deletes only that ruleset), then reads the level back. It never changes a ruleset it did
      not create, classic branch protection, or any other repository setting.

The levels: 1, the agent may merge (private pre-release work). 2, the owner holds the merge: the
default branch takes changes only through a pull request that the agent's identity cannot approve
or merge, with no force push and no deletion. 3, as 2, plus named checks that must pass.

The most important caveat: a rule restrains only an identity that is not an administrator of the
repository. If the agent uses the owner's own sign-in, no rule holds it, at any level.

Exit codes: 0 done (shown, planned, or set and read back as asked); 1 refused, nothing changed;
2 could not tell, or the change failed or did not read back as asked.
"""
import json
import subprocess
import sys

KIT_RULESET = "harness-kit-github-level"
EXIT_DONE, EXIT_REFUSED, EXIT_FAILED = 0, 1, 2
UPGRADE_HINTS = ("Upgrade to GitHub Pro", "make this repository public")

# The ruleset body, from GitHub's REST documentation for repository rulesets ("Create a repository
# ruleset", POST /repos/{owner}/{repo}/rulesets) as known in December 2026. Not yet sent to a real
# repository. Least sure, in order:
#   1. bypass_actors actor_id 5 for the built-in "admin" repository role (RepositoryRole ids are
#      believed to be 1 read, 2 triage, 3 write, 4 maintain, 5 admin);
#   2. that the "update" rule (restrict updates) also blocks a non-bypass user from MERGING a pull
#      request, which is what keeps the merge with the owner, and its required parameter
#      update_allows_fetch_and_merge;
#   3. bypass_mode "pull_request" (the owner may bypass only when merging a pull request);
#   4. which pull_request parameters are required (all five are sent).
# `set` reads the level back after the call, so a field GitHub ignores shows up as a lower level.
ADMIN_ROLE_ID = 5


def ruleset_body(level, checks):
    rules = [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {"type": "update", "parameters": {"update_allows_fetch_and_merge": False}},
        {"type": "pull_request", "parameters": {
            "required_approving_review_count": 1,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": False,
            "require_last_push_approval": True,
            "required_review_thread_resolution": False}},
    ]
    if level == 3:
        rules.append({"type": "required_status_checks", "parameters": {
            "strict_required_status_checks_policy": False,
            "required_status_checks": [{"context": c} for c in checks]}})
    return {
        "name": KIT_RULESET,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [{"actor_id": ADMIN_ROLE_ID, "actor_type": "RepositoryRole",
                           "bypass_mode": "pull_request"}],
        "rules": rules,
    }


class Refused(Exception):
    pass


class CannotTell(Exception):
    pass


class GhError(Exception):
    def __init__(self, rc, err):
        Exception.__init__(self, err)
        self.rc, self.err = rc, err


def gh(args, body=None):
    try:
        r = subprocess.run(["gh"] + args, input=None if body is None else json.dumps(body),
                           capture_output=True, text=True)
    except FileNotFoundError:
        raise CannotTell("the gh command is not installed on this computer")
    if r.returncode != 0:
        raise GhError(r.returncode, (r.stderr or r.stdout).strip())
    out = r.stdout.strip()
    return json.loads(out) if out else None


def gh_read(path):
    return gh(["api", path])


# ---------------------------------------------------------------- reading what is there

def signed_in_user():
    try:
        return gh_read("user")
    except GhError as e:
        if "auth login" in e.err or "not logged" in e.err.lower() or "401" in e.err:
            raise CannotTell("gh is not signed in to GitHub on this computer (the owner runs `gh auth login`)")
        raise CannotTell("could not reach GitHub through gh: %s" % first_line(e.err))


def first_line(s):
    return (s.splitlines() or [""])[0][:200]


def read_state():
    """Everything `show`, `plan` and `set` need. Reads only."""
    user = signed_in_user()
    try:
        repo = gh_read("repos/{owner}/{repo}")
    except GhError as e:
        raise CannotTell("could not read this repository on GitHub (is this a clone of a GitHub repository?): %s"
                         % first_line(e.err))
    full = repo["full_name"]
    branch = repo.get("default_branch") or "main"
    s = {"user": user, "repo": repo, "full": full, "branch": branch,
         "rulesets": [], "rulesets_blocked": None, "active": [], "classic": None}
    try:
        s["rulesets"] = gh_read("repos/%s/rulesets?includes_parents=true" % full) or []
        s["active"] = gh_read("repos/%s/rules/branches/%s" % (full, branch)) or []
    except GhError as e:
        if any(h in e.err for h in UPGRADE_HINTS) or "403" in e.err:
            s["rulesets_blocked"] = first_line(e.err)
        else:
            raise CannotTell("could not read the rules on %s: %s" % (branch, first_line(e.err)))
    try:
        s["classic"] = gh_read("repos/%s/branches/%s/protection" % (full, branch))
    except GhError as e:
        s["classic"] = None  # 404 "Branch not protected", or no right to read it; noted in show
        s["classic_unread"] = "404" not in e.err and "not protected" not in e.err.lower()
    owner = repo.get("owner") or {}
    s["plan"] = None
    if owner.get("login") == user.get("login"):
        s["plan"] = (user.get("plan") or {}).get("name")
    elif owner.get("type") == "Organization":
        try:
            s["plan"] = ((gh_read("orgs/%s" % owner["login"]) or {}).get("plan") or {}).get("name")
        except GhError:
            pass
    return s


def kit_ruleset(s):
    for r in s["rulesets"]:
        if r.get("name") == KIT_RULESET and r.get("source_type", "Repository") == "Repository" \
                and r.get("source", s["full"]) == s["full"]:
            return r
    return None


def what_is_in_force(s):
    """Which of the parts of levels 2 and 3 GitHub reports as enforced on the default branch."""
    have = {"pull_request": False, "non_fast_forward": False, "deletion": False, "update": False}
    checks = []
    for rule in s["active"]:
        t, p = rule.get("type"), rule.get("parameters") or {}
        if t == "pull_request" and int(p.get("required_approving_review_count", 0)) >= 1:
            have["pull_request"] = True
        elif t in ("non_fast_forward", "deletion", "update"):
            have[t] = True
        elif t == "required_status_checks":
            checks += [c.get("context") for c in p.get("required_status_checks", []) if c.get("context")]
    c = s["classic"]
    if c:
        if int((c.get("required_pull_request_reviews") or {}).get("required_approving_review_count", 0)) >= 1:
            have["pull_request"] = True
        if not (c.get("allow_force_pushes") or {}).get("enabled", False):
            have["non_fast_forward"] = True
        if not (c.get("allow_deletions") or {}).get("enabled", False):
            have["deletion"] = True
        if c.get("restrictions"):
            have["update"] = True
        checks += (c.get("required_status_checks") or {}).get("contexts", [])
    level = 1
    if all(have.values()):
        level = 3 if checks else 2
    return level, have, sorted(set(checks))


PART_WORDS = {
    "pull_request": "changes reach {b} only through a pull request that someone other than its author approves",
    "non_fast_forward": "nobody can force-push {b} (rewrite its history)",
    "deletion": "{b} cannot be deleted",
    "update": "only an administrator (the owner) can merge into {b}",
}


def show(s, out=print):
    """Prints the report; returns (level or None, result line)."""
    b, repo, user = s["branch"], s["repo"], s["user"]
    vis = repo.get("visibility") or ("private" if repo.get("private") else "public")
    admin = bool((repo.get("permissions") or {}).get("admin"))
    out("Repository: %s (%s), default branch %s" % (s["full"], vis, b))
    out("GitHub plan: %s" % (s["plan"] or "not readable with this sign-in"))
    out("This computer's gh is signed in as %s, %s." % (
        user.get("login", "?"), "an ADMINISTRATOR of this repository" if admin else "without administrator rights here"))
    if admin:
        out("")
        out("MOST IMPORTANT: an administrator can change or remove any rule, so no rule restrains this sign-in.")
        out("If the agent works under it, the level below does not hold for the agent. Levels 2 and 3 need the")
        out("agent on its own GitHub identity without administrator rights. (If this is the owner, that is expected.)")
    out("")
    if s["rulesets_blocked"]:
        out("GitHub refused to show or apply rulesets here: %s" % s["rulesets_blocked"])
        out("On this repository and plan GitHub does not enforce the rules levels 2 and 3 need. Until the")
        out("repository is public or on a paid plan, the agent hands over a patch and never holds merge rights.")
        out("")
        out("Level 1 in force: nothing stops the agent's identity from merging.")
        return 1, "RESULT: level 1 in force (GitHub does not enforce rules on this repository and plan)"
    level, have, checks = what_is_in_force(s)
    out("Rules GitHub reports as in force on %s:" % b)
    for k, words in PART_WORDS.items():
        out("  %-4s %s" % ("yes" if have[k] else "NO", words.format(b=b)))
    out("  %-4s %s" % ("yes" if checks else "NO", "named checks must pass before a merge" +
                       (" (%s)" % ", ".join(checks) if checks else "")))
    if s["rulesets"]:
        out("Rulesets on this repository:")
        for r in s["rulesets"]:
            mine = r is kit_ruleset(s)
            out("  - %s: %s, %s" % (r.get("name"), r.get("enforcement", "?"),
                                    "made by this tool" if mine else "not made by this tool; it never changes it"))
    if s["classic"]:
        out("Classic branch protection is also set on %s; it is counted above and this tool never changes it." % b)
    elif s.get("classic_unread"):
        out("Classic branch protection could not be read with this sign-in; only rulesets are counted.")
    mine = kit_ruleset(s)
    if vis == "private" and not s["active"] and any(r.get("enforcement") == "active" for r in s["rulesets"]):
        out("")
        out("A ruleset is switched on but GitHub enforces no rule on %s. On a private repository this almost" % b)
        out("always means the plan does not enforce rulesets. Until the repository is public or on a paid plan,")
        out("the agent hands over a patch and never holds merge rights.")
        why = " (a ruleset exists but GitHub does not enforce it on this private repository and plan)"
    else:
        why = ""
    out("")
    names = {1: "the agent's identity may merge", 2: "the owner holds the merge",
             3: "the owner holds the merge and named checks must pass"}
    if level == 1 and have["update"]:
        # Rules made outside this tool can hold the merge without requiring an approval.
        out("Level 1 by this tool's count, because GitHub does not require an approving review. But the")
        out("merge is already held: only an administrator can update %s, so an identity without" % b)
        out("administrator rights cannot merge. Still open: an administrator can push to %s without a" % b)
        out("pull request.")
    else:
        out("Level %d in force: %s." % (level, names[level]))
    if level < 3:
        missing = [PART_WORDS[k].format(b=b) for k in PART_WORDS if not have[k]]
        if level == 2 or not missing:
            missing.append("named checks that must pass before a merge")
        out("Missing for level %d: %s." % (level + 1, "; ".join(missing)))
    if mine and mine.get("enforcement") != "active":
        out("This tool's ruleset is present but not active (%s), so it enforces nothing." % mine.get("enforcement"))
    tail = " (but see MOST IMPORTANT above: this sign-in is an administrator)" if admin and level > 1 else ""
    if level == 1 and have["update"]:
        why += " (merge held for administrators by other rules; no approving review required)"
    return level, "RESULT: level %d in force%s%s" % (level, why, tail)


# ---------------------------------------------------------------- planning and setting

def make_plan(s, level, checks):
    """Returns (description lines, gh args or None, body or None)."""
    mine = kit_ruleset(s)
    full = s["full"]
    others = [r.get("name") for r in s["rulesets"] if r is not mine]
    leave = ["every other ruleset (%s)" % (", ".join(others) if others else "there are none"),
             "classic branch protection", "every other repository setting", "who has access"]
    if level == 1:
        if not mine:
            return (["Level 1: this tool's ruleset is not there, so there is nothing to remove. No call."], None, None,
                    leave)
        args = ["api", "-X", "DELETE", "repos/%s/rulesets/%s" % (full, mine["id"])]
        return (["Level 1: DELETE this tool's ruleset \"%s\" (id %s), and nothing else." % (KIT_RULESET, mine["id"])],
                args, None, leave)
    body = ruleset_body(level, checks)
    if mine:
        args = ["api", "-X", "PUT", "repos/%s/rulesets/%s" % (full, mine["id"]), "--input", "-"]
        what = "UPDATE this tool's ruleset \"%s\" (id %s)" % (KIT_RULESET, mine["id"])
    else:
        args = ["api", "-X", "POST", "repos/%s/rulesets" % full, "--input", "-"]
        what = "CREATE one ruleset named \"%s\"" % KIT_RULESET
    return (["Level %d: %s on the default branch (%s), with the body below." % (level, what, s["branch"])],
            args, body, leave)


def print_plan(s, level, checks):
    lines, args, body, leave = make_plan(s, level, checks)
    print("Plan for %s:" % s["full"])
    for l in lines:
        print("  " + l)
    if args:
        print("The call:")
        print("  gh " + " ".join(args))
    if body is not None:
        print("Its JSON body:")
        print(json.dumps(body, indent=2))
    print("It leaves alone: " + "; ".join(leave) + ".")
    return args, body


def parse(argv):
    if not argv or argv[0] not in ("show", "plan", "set"):
        raise Refused("say what to do: show, plan 1|2|3, or set 1|2|3 --i-am-the-owner")
    cmd, rest = argv[0], argv[1:]
    if cmd == "show":
        if rest:
            raise Refused("show takes nothing more (got: %s)" % " ".join(rest))
        return cmd, None, [], False
    if not rest or rest[0] not in ("1", "2", "3"):
        raise Refused("%s needs a level: 1, 2 or 3" % cmd)
    level, rest = int(rest[0]), rest[1:]
    checks, owner = [], False
    while rest:
        a = rest.pop(0)
        if a == "--check" and rest:
            checks.append(rest.pop(0))
        elif a == "--i-am-the-owner" and cmd == "set":
            owner = True
        else:
            raise Refused("did not understand %r" % a)
    if level == 3 and not checks:
        raise Refused("level 3 needs the names of the checks that must pass, for example --check selftest "
                      "(the names appear under a pull request's checks)")
    if level != 3 and checks:
        raise Refused("--check is only for level 3")
    return cmd, level, checks, owner


def main(argv):
    try:
        cmd, level, checks, owner = parse(argv)
        if cmd == "set" and not owner:
            raise Refused("set changes GitHub's rules and is for the owner only; the agent never runs it. "
                          "The owner adds --i-am-the-owner after reading `plan %d`" % level)
        s = read_state()
        if cmd == "show":
            lvl, result = show(s)
            print(result)
            return EXIT_DONE
        if cmd == "plan":
            print_plan(s, level, checks)
            print("RESULT: plan printed for level %d; nothing was changed" % level)
            return EXIT_DONE
        if s["rulesets_blocked"] and level > 1:
            print_plan(s, level, checks)
            raise Refused("GitHub does not offer rulesets on this repository and plan (%s), so level %d cannot "
                          "be set here" % (s["rulesets_blocked"], level))
        print("This is what will be done:")
        args, body = print_plan(s, level, checks)
        if args:
            print("Doing it now.")
            try:
                gh(args, body)
            except GhError as e:
                print("RESULT: FAILED — GitHub refused the change: %s; read `show` for what is in force now"
                      % first_line(e.err))
                return EXIT_FAILED
        print("")
        print("Reading the level back from GitHub:")
        lvl, result = show(read_state())
        print("")
        if lvl == level:
            print("RESULT: set level %d; read back: %s" % (level, result[len("RESULT: "):]))
            return EXIT_DONE
        print("RESULT: FAILED — asked for level %d but GitHub reports level %s in force" % (level, lvl))
        return EXIT_FAILED
    except Refused as e:
        print("RESULT: REFUSED — %s; nothing was changed" % e)
        return EXIT_REFUSED
    except CannotTell as e:
        print("RESULT: could not tell (%s)" % e)
        return EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

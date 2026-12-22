#!/usr/bin/env python3
"""Remove git worktrees that are finished, and only those.

    python3 scripts/worktree-cleanup.py                 # list what would be removed; changes nothing
    python3 scripts/worktree-cleanup.py --apply         # remove them
    python3 scripts/worktree-cleanup.py --apply --delete-branches
    python3 scripts/worktree-cleanup.py --apply PATH [PATH ...]   # consider only the worktrees named

Why this exists: parallel agents each work in their own worktree, and nothing takes the
worktrees away afterwards. They pile up until the disk is full, and then something deletes in a
hurry. This runs calmly instead, by state, never by age alone.

It does NOT know which session made a worktree. With no PATH it considers every extra worktree of
the repository, so on a computer where another session or person also works in this repository,
name your own worktrees: anything not named is then kept. (An earlier version of this text said
"by ownership"; there was no ownership test. Outside review, 2026-12-19.)

A worktree is removed only if ALL of these hold. Anything else is kept, with the reason printed:
  - its commit is already contained in the base branch (merged by ancestry);
  - it has no modified, staged or untracked files;
  - every ignored file in it sits in a known build-output folder (DISPOSABLE below);
  - no other worktree has a symlink pointing into it (a shared dependency folder);
  - it is not locked, is not the main worktree, and is not where this command is running;
  - nothing in it has been touched for --min-idle-hours (default 12).
    (This is also what protects a worktree just created: a new branch started from the base branch is
    "merged by ancestry" too, until its first commit.)

Known limits, stated plainly:
  - A squash or rebase merge leaves no ancestry, so such a worktree is KEPT and reported as
    "not merged". Confirm it by hand, or merge with a merge commit.
  - "Idle" is judged from the modification times of the worktree's top-level entries and its git
    state. A process that only reads is not seen, and neither is a build writing deep inside an
    ignored build folder. Lock a worktree you want kept: `git worktree lock <path>`.
  - Ignored files inside a build-output folder (DISPOSABLE below) are treated as rebuildable and
    go with the worktree. Do not keep anything by hand under a folder with one of those names.
  - The search for links from other worktrees goes two levels deep.
  - It cleans worktrees. It does not touch build caches, branches (unless asked) or other repos.
"""
import argparse, os, subprocess, sys, time

DISPOSABLE = {"node_modules", "dist", "build", "out", "target", ".next", ".turbo", ".venv", "venv",
              "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".gradle", "DerivedData",
              "coverage", ".cache", ".parcel-cache", "Pods"}


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def worktrees():
    _, out = git("worktree", "list", "--porcelain")
    items, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line:
            if cur:
                items.append(cur)
            cur = {}
        elif line.startswith("worktree "):
            cur["path"] = line[9:]
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "", 1)
        elif line.startswith("locked"):
            cur["locked"] = True
        elif line == "bare":
            cur["bare"] = True
    return items


def base_ref(explicit):
    if explicit:
        return explicit
    rc, out = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if rc == 0 and out:
        return out
    for name in ("main", "master"):
        if git("rev-parse", "--verify", "--quiet", name)[0] == 0:
            return name
    return None


def newest_change(path):
    """Newest modification time among the worktree's own top-level entries and its git state."""
    newest = 0.0
    try:
        names = [os.path.join(path, n) for n in os.listdir(path)]
    except OSError:
        return time.time()          # cannot look: treat as in use
    rc, gitdir = git("rev-parse", "--git-dir", cwd=path)
    if rc == 0:
        gd = gitdir if os.path.isabs(gitdir) else os.path.join(path, gitdir)
        names += [os.path.join(gd, n) for n in ("HEAD", "index", "logs/HEAD")]
    for n in names:
        try:
            newest = max(newest, os.lstat(n).st_mtime)
        except OSError:
            pass
    return newest


def links_into(target, others):
    """Does any other worktree hold a symlink (top two levels) that resolves inside target?"""
    target = os.path.realpath(target) + os.sep
    for o in others:
        for root, dirs, files in os.walk(o):
            depth = os.path.relpath(root, o).count(os.sep)
            for n in dirs + files:
                p = os.path.join(root, n)
                if os.path.islink(p) and (os.path.realpath(p) + os.sep).startswith(target):
                    return o
            dirs[:] = [d for d in dirs if depth < 1 and d != ".git" and not os.path.islink(os.path.join(root, d))]
    return None


def reason_to_keep(wt, base, others, idle_hours, here):
    path = wt["path"]
    if wt.get("locked"):
        return "locked"
    if not os.path.isdir(path):
        return "folder is missing (git worktree prune will clear the record)"
    if (here + os.sep).startswith(os.path.realpath(path) + os.sep):
        return "this command is running inside it"
    if git("merge-base", "--is-ancestor", wt["head"], base)[0] != 0:
        return f"not merged into {base} by ancestry (a squash or rebase merge cannot be confirmed here)"
    rc, status = git("status", "--porcelain", "--ignored", cwd=path)
    if rc != 0:
        return "git status failed there"
    for line in status.splitlines():
        code, name = line[:2], line[3:].strip('"')
        if code != "!!":
            return f"has uncommitted or untracked work ({name})"
        parts = [p for p in name.split("/") if p]
        if not any(p in DISPOSABLE for p in parts):
            return f"has an ignored file that is not known build output ({name})"
    donor_for = links_into(path, others)
    if donor_for:
        return f"another worktree links into it ({donor_for})"
    idle = (time.time() - newest_change(path)) / 3600
    if idle < idle_hours:
        return f"used {idle:.1f} hours ago (under the {idle_hours:g}-hour idle limit)"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="remove; without this nothing is changed")
    ap.add_argument("--base", help="branch that counts as merged-into (default: origin's default branch)")
    ap.add_argument("--min-idle-hours", type=float, default=12)
    ap.add_argument("--delete-branches", action="store_true",
                    help="also delete each removed worktree's branch with `git branch -d` (refuses unmerged)")
    ap.add_argument("only", nargs="*", metavar="PATH",
                    help="consider only these worktrees (your own); every other one is kept")
    a = ap.parse_args()

    if git("rev-parse", "--git-dir")[0] != 0:
        print("not a git repository"); return 2
    base = base_ref(a.base)
    if not base or git("rev-parse", "--verify", "--quiet", base)[0] != 0:
        print(f"cannot find the base branch ({base or 'none found'}); pass --base. Nothing was changed.")
        return 2
    wts = [w for w in worktrees() if not w.get("bare")]
    if len(wts) < 2:
        print("no extra worktrees"); return 0
    here = os.path.realpath(os.getcwd())
    only = {os.path.realpath(p) for p in a.only}
    unknown = only - {os.path.realpath(w["path"]) for w in wts[1:]}
    if unknown:
        print("not an extra worktree of this repository: " + ", ".join(sorted(unknown)) + ". Nothing was changed.")
        return 2
    removed = kept = failed = 0
    for wt in wts[1:]:                                   # wts[0] is the main worktree: never touched
        others = [w["path"] for w in wts if w is not wt and os.path.isdir(w["path"])]
        if only and os.path.realpath(wt["path"]) not in only:
            why = "not one of the worktrees named on the command line"
        else:
            why = reason_to_keep(wt, base, others, a.min_idle_hours, here)
        label = f"{wt['path']} [{wt.get('branch', 'detached')}]"
        if why:
            kept += 1
            print(f"  keep    {label}\n          {why}")
            continue
        if not a.apply:
            removed += 1
            print(f"  WOULD remove  {label}")
            continue
        rc, out = git("worktree", "remove", wt["path"])  # no --force: git refuses if anything changed meanwhile
        if rc != 0:
            failed += 1
            print(f"  FAILED  {label}\n          git refused to remove it; left alone")
            continue
        removed += 1
        print(f"  removed {label}")
        if a.delete_branches and wt.get("branch"):
            rc, _ = git("branch", "-d", wt["branch"])
            print(f"          branch {wt['branch']} " + ("deleted" if rc == 0 else "kept (git would not delete it)"))
    if a.apply:
        git("worktree", "prune")
    verb = "removed" if a.apply else "would be removed (run again with --apply)"
    print(f"\nworktree-cleanup: {removed} {verb}, {kept} kept, {failed} failed. Base: {base}.")
    if not only and removed:
        print("Every extra worktree of this repository was considered. This command cannot tell which session "
              "made one: if another session works here, name your own worktrees on the command line.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

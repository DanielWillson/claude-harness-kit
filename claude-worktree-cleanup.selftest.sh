#!/usr/bin/env bash
# Self-test for claude-worktree-cleanup.py. A cleaner is dangerous in two directions, so this
# checks both: it must remove a worktree that is truly finished, and it must LEAVE ALONE every
# kind of worktree that still holds something. Everything happens in a throwaway repository.
set -uo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
FX="$(mktemp -d "${TMPDIR:-/tmp}/wtclean-selftest.XXXXXX")" || exit 1
FX="$(cd "$FX" && pwd -P)"
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
G() { git -c user.email=t@example.invalid -c user.name=selftest "$@"; }
CLEAN() { python3 "$KIT/claude-worktree-cleanup.py" --base main "$@"; }

mkdir "$FX/repo" && cd "$FX/repo" && git init -q -b main
printf 'node_modules/\ndata/\n' > .gitignore; echo a > a.txt
G add -A && G commit -qm base

mk() {  # mk <name> : a worktree on its own branch with one commit
    G worktree add -q -b "$1" "$FX/$1" main
    ( cd "$FX/$1" && echo "$1" > "$1.txt" && G add -A && G commit -qm "$1" )
}
for n in done-clean done-builddir unmerged dirty untracked ignored-data donor locked; do mk "$n"; done
for n in done-clean done-builddir dirty untracked ignored-data donor locked; do G merge -q --no-ff -m "merge $n" "$n"; done

mkdir "$FX/done-builddir/node_modules" && echo x > "$FX/done-builddir/node_modules/pkg.js"   # ignored, disposable
echo change >> "$FX/dirty/a.txt"                                                              # modified
echo new > "$FX/untracked/notes.txt"                                                          # untracked
mkdir "$FX/ignored-data" 2>/dev/null; mkdir "$FX/ignored-data/data" && echo rows > "$FX/ignored-data/data/captured.csv"  # ignored, NOT disposable
mkdir "$FX/donor/node_modules" && echo y > "$FX/donor/node_modules/shared.js"
ln -s "$FX/donor/node_modules" "$FX/unmerged/node_modules"                                    # another worktree links into donor
G worktree lock "$FX/locked"

exists() { [ -d "$FX/$1" ]; }

# 1. Default idle limit: everything was just created, so nothing may be removed even with --apply.
CLEAN --apply >/dev/null
all=1; for n in done-clean done-builddir unmerged dirty untracked ignored-data donor locked; do exists "$n" || all=0; done
[ $all -eq 1 ] && ok "recently used worktrees are all kept" || bad "a recently used worktree was removed"

# 2. Dry run changes nothing.
out="$(CLEAN --min-idle-hours 0)"
all=1; for n in done-clean done-builddir; do exists "$n" || all=0; done
[ $all -eq 1 ] && ok "a dry run removes nothing" || bad "a dry run removed something"
printf '%s' "$out" | grep -q 'WOULD remove.*done-clean' && ok "dry run lists the finished worktree" || bad "dry run did not list the finished worktree"

# 3. Apply: the two finished ones go, every other one stays.
CLEAN --min-idle-hours 0 --apply > "$FX/apply.txt"
exists done-clean    && bad "finished clean worktree was not removed"            || ok "finished clean worktree removed"
exists done-builddir && bad "finished worktree with only build output not removed" || ok "finished worktree with only build output removed"
exists unmerged      && ok "unmerged worktree kept"                              || bad "UNMERGED worktree was removed"
exists dirty         && ok "worktree with modified files kept"                   || bad "worktree with MODIFIED files was removed"
exists untracked     && ok "worktree with untracked files kept"                  || bad "worktree with UNTRACKED files was removed"
exists ignored-data  && ok "worktree with ignored non-build data kept"           || bad "worktree with ignored DATA was removed"
exists donor         && ok "worktree another one links into kept"                || bad "DONOR worktree was removed"
exists locked        && ok "locked worktree kept"                                || bad "LOCKED worktree was removed"
# Each one must be kept for ITS reason, not by accident.
why() { grep -A1 "keep .*/$1 \[" "$FX/apply.txt" | tail -1; }
why unmerged     | grep -q 'not merged'            && ok "unmerged: kept because it is not merged"        || bad "unmerged kept for the wrong reason: $(why unmerged)"
why dirty        | grep -q 'uncommitted or untracked' && ok "dirty: kept because of uncommitted work"     || bad "dirty kept for the wrong reason: $(why dirty)"
why untracked    | grep -q 'uncommitted or untracked' && ok "untracked: kept because of untracked work"   || bad "untracked kept for the wrong reason: $(why untracked)"
why ignored-data | grep -q 'not known build output' && ok "ignored data: kept because it is not build output" || bad "ignored-data kept for the wrong reason: $(why ignored-data)"
why donor        | grep -q 'links into it'         && ok "donor: kept because another worktree links into it" || bad "donor kept for the wrong reason: $(why donor)"
why locked       | grep -q 'locked'                && ok "locked: kept because it is locked"              || bad "locked kept for the wrong reason: $(why locked)"
[ -f "$FX/ignored-data/data/captured.csv" ] && ok "the ignored data file is intact" || bad "the ignored data file is gone"
[ -f "$FX/repo/a.txt" ] && ok "main worktree untouched" || bad "main worktree damaged"
git -C "$FX/repo" rev-parse --verify -q done-clean >/dev/null && ok "branches are kept unless asked" || bad "a branch was deleted without --delete-branches"

# 4. Naming worktrees limits the command to them. Before 2026-12-19 there was no way to say "only mine":
#    every finished worktree in the repository was a candidate, whoever made it.
mk mine; mk theirs
for n in mine theirs; do G merge -q --no-ff -m "merge $n" "$n"; done
CLEAN --min-idle-hours 0 --apply "$FX/no-such-tree" > "$FX/typo.txt"; rc=$?
[ "$rc" -eq 2 ] && exists mine && exists theirs && ok "a path that is not a worktree changes nothing (exit 2)" || bad "a mistyped path did not stop the command (rc $rc)"
CLEAN --min-idle-hours 0 --apply "$FX/mine" > "$FX/apply.txt"
exists mine   && bad "the named finished worktree was not removed" || ok "the named finished worktree is removed"
exists theirs && ok "a finished worktree that was not named is kept" || bad "a worktree that was NOT NAMED was removed"
why theirs | grep -q 'not one of the worktrees named' && ok "not named: kept for that reason" || bad "theirs kept for the wrong reason: $(why theirs)"
CLEAN --min-idle-hours 0 | grep -q 'cannot tell which session' && ok "with no path, says it cannot tell whose a worktree is" || bad "did not say that it cannot tell whose a worktree is"

echo
echo "worktree-cleanup selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

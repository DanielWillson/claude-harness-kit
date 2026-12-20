#!/usr/bin/env bash
# Self-test for push-run-branch.py, against a local bare repository standing in for the remote.
# It must refuse, pushing nothing, when the approval is missing, past its date, for an edited tool,
# for the default branch, when the current branch is not the approved one, or when given an
# argument; push the approved branch; do nothing on a repeat; and never force a moved remote.
# Usage: bash push-run-branch.selftest.sh [path/to/push-run-branch.py]. No network.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL_SRC="${1:-$HERE/push-run-branch.py}"
TOOL_SRC="$(cd "$(dirname "$TOOL_SRC")" && pwd)/$(basename "$TOOL_SRC")"
FX="$(mktemp -d "${TMPDIR:-/tmp}/push-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
G() { git -c user.email=t@example.invalid -c user.name=selftest -c init.defaultBranch=main "$@"; }

G init -q --bare "$FX/remote.git"
G init -q "$FX/work" && cd "$FX/work" || exit 1
git remote add origin "$FX/remote.git"
mkdir scripts approvals && cp "$TOOL_SRC" scripts/push-run-branch.py
printf 'scripts/__pycache__/\napprovals/\n' > .gitignore
echo one > f.txt && G add f.txt .gitignore scripts && G commit -qm one && G push -q origin main
G checkout -q -b agent-run-2099-01 && echo two >> f.txt && G commit -qam two

T() { out="$(python3 -B scripts/push-run-branch.py "$@" 2>&1)"; rc=$?; }
last() { printf '%s\n' "$out" | tail -n 1; }
remote_has() { git --git-dir="$FX/remote.git" rev-parse --verify -q "refs/heads/$1" >/dev/null; }
approve() {  # approve BRANCH UNTIL: the owner's step, saved by hand
    python3 -B scripts/push-run-branch.py --print-approval "$1" --until "$2" > approvals/push-run-branch.json 2>/dev/null
}
refused() {  # refused <what the RESULT line must say> <case name>
    if [ "$rc" -eq 1 ] && last | grep -q "^RESULT: REFUSED — .*$1" && ! remote_has agent-run-2099-01; then ok "$2"
    else bad "$2 (rc $rc: $(last))"; fi
}

T --print-approval agent-run-2099-01 --until 2099-12-31
printf '%s\n' "$out" | grep -q '"branch": "agent-run-2099-01"' && [ ! -f approvals/push-run-branch.json ] \
    && ok "--print-approval prints the approval and writes no file" || bad "--print-approval: $out"

T;                                   refused "no approval file" "a missing approval is refused"
approve agent-run-2099-01 2020-01-01
T;                                   refused "approval ended on 2020-01-01" "an approval past its end date is refused"
approve agent-run-2099-01 2099-12-31
T origin agent-run-2099-01;          refused "takes no arguments" "an extra argument is refused"
T --force;                           refused "takes no arguments" "--force is refused"
cp scripts/push-run-branch.py tool.keep && printf '\n# an edit\n' >> scripts/push-run-branch.py
T;                                   refused "tool has changed" "an edited tool is refused"
cp tool.keep scripts/push-run-branch.py && rm tool.keep
G checkout -q main && approve main 2099-12-31
T;                                   refused "main is the default branch" "the default branch is refused"
approve agent-run-2099-01 2099-12-31
T;                                   refused "current branch is main, not the approved agent-run-2099-01" "a current branch that is not the approved one is refused"
G checkout -q agent-run-2099-01

T
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DONE — pushed agent-run-2099-01' \
    && [ "$(git --git-dir="$FX/remote.git" rev-parse agent-run-2099-01)" = "$(git rev-parse HEAD)" ] \
    && ok "the approved branch is pushed" || bad "push: rc $rc, $(last)"
T
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DONE — origin/agent-run-2099-01 was already up to date' \
    && ok "a repeat push is a no-op" || bad "repeat push: rc $rc, $(last)"

# The remote's branch moves on; the local one is rewritten. The tool must not overwrite the remote.
G clone -q "$FX/remote.git" "$FX/other" && (cd "$FX/other" && G checkout -q agent-run-2099-01 && echo three >> f.txt && G commit -qam three && G push -q origin agent-run-2099-01)
before="$(git --git-dir="$FX/remote.git" rev-parse agent-run-2099-01)"
G commit -q --amend -m rewritten
T
[ "$rc" -eq 2 ] && last | grep -q '^RESULT: FAILED — .*nothing was forced' \
    && [ "$(git --git-dir="$FX/remote.git" rev-parse agent-run-2099-01)" = "$before" ] \
    && ok "a branch that moved on at the remote is not overwritten (never forced)" || bad "diverged push: rc $rc, $(last)"
[ "$(git --git-dir="$FX/remote.git" rev-parse main)" = "$(git rev-parse main)" ] && ok "the default branch at the remote is untouched" || bad "main at the remote changed"
# From a worktree of the run's branch, the approval is read from the main checkout (it reaches the push).
G checkout -q main && git worktree add -q "$FX/wt" agent-run-2099-01 && cd "$FX/wt" || exit 1
T
[ "$rc" -eq 2 ] && ! printf '%s' "$out" | grep -q 'no approval file' && ok "a worktree reads the main checkout's approval file" || bad "worktree: rc $rc, $(last)"

echo
echo "push-run-branch selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

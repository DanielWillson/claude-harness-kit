#!/usr/bin/env bash
# Self-test for claude-machine-state.py. It must report without changing anything, say plainly
# what it could not read, never print a credential from a remote address, and work outside git.
set -uo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
FX="$(mktemp -d "${TMPDIR:-/tmp}/mstate-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
MS() { python3 "$KIT/claude-machine-state.py" "$@"; }

mkdir "$FX/plain" && cd "$FX/plain"
out="$(MS)"; rc=$?
[ "$rc" -eq 0 ] && ok "runs outside a git repository" || bad "failed outside a git repository (rc $rc)"
printf '%s' "$out" | grep -q 'not a git repository' && ok "says it is not a git repository" || bad "did not say it is not a git repository"
for word in 'Cores' 'Memory' 'Disk' 'Claude Code settings' 'Starting suggestion'; do
    printf '%s' "$out" | grep -q "$word" && ok "reports: $word" || bad "missing: $word"
done
[ -z "$(ls -A "$FX/plain")" ] && ok "creates no files" || bad "created files in the folder"

mkdir "$FX/repo" && cd "$FX/repo" && git init -q -b main
git remote add origin "https://someone:FAKETOKEN123@example.invalid/owner/repo.git"
mkdir .claude && printf '{ "permissions": {} // a comment\n}' > .claude/settings.json
out="$(MS)"
printf '%s' "$out" | grep -q 'FAKETOKEN123' && bad "printed a token from the remote address" || ok "a token in the remote address is not printed"
printf '%s' "$out" | grep -q 'example.invalid/owner/repo.git' && ok "the remote is shown without credentials" || bad "the remote is not shown"
printf '%s' "$out" | grep -q 'NOT VALID JSON' && ok "a settings file with a comment is reported as ignored" || bad "an invalid settings file was not reported"
MS --json | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["starting_suggestion"]["builders_at_once"] >= 1 and d["starting_suggestion"]["heavy_jobs_at_once"] >= 1' \
    && ok "--json parses and suggests at least one of each" || bad "--json did not parse"
[ "$(git status --porcelain | grep -v '^?? .claude/' | wc -l | tr -d ' ')" -eq 0 ] && ok "changes nothing in the repository" || bad "changed the repository"

echo
echo "machine-state selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

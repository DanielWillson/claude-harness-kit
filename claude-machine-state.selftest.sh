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
MS --json | python3 -c 'import json,sys; d=json.load(sys.stdin); g=d["starting_suggestion"]; assert g["builders_at_once"] >= 0 and g["heavy_jobs_at_once"] >= 0 and (g["no_start_because"] or g["builders_at_once"] >= 1)' \
    && ok "--json parses and carries a suggestion" || bad "--json did not parse"

# The cases below each failed before the fixes of 2026-12-19 (outside review, round 2).
# A token can also sit in a query string, or in the short user@host:path form.
for u in 'https://example.invalid/owner/repo.git?access_token=FAKEQUERY456' 'FAKEUSER789:FAKEPASS789@example.invalid:owner/repo.git'; do
    git remote set-url origin "$u"; out="$(MS)"
    printf '%s' "$out" | grep -qE 'FAKEQUERY456|FAKEUSER789|FAKEPASS789' && bad "printed a credential from the remote address ($u)" || ok "no credential printed from: ${u%%[?:]*}..."
    printf '%s' "$out" | grep -q 'example.invalid' && ok "the host is still shown" || bad "the host is no longer shown"
done
# The suggestion itself, with made-up readings (nothing here reads this computer).
SG() { python3 -B -c 'import importlib.util,json,sys
spec=importlib.util.spec_from_file_location("ms",sys.argv[1]); ms=importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
if sys.argv[2]=="meminfo": print(json.dumps(ms.parse_meminfo(sys.argv[3].replace("|","\n"))))
else: print(json.dumps(ms.suggest(*json.loads(sys.argv[2]))))' "$KIT/claude-machine-state.py" "$@"; }
has() { python3 -c 'import json,sys; d=json.loads(sys.argv[1]); sys.exit(0 if eval(sys.argv[2],{"d":d}) else 1)' "$1" "$2"; }
r="$(SG '[14, 48.0, 64, 2.0, 120.0, 40]')"
has "$r" 'd["builders_at_once"]==3 and d["heavy_jobs_at_once"]==1 and not d["no_start_because"]' && ok "a comfortable computer gets a start suggestion" || bad "wrong suggestion for a comfortable computer: $r"
r="$(SG '[14, 48.0, 1, 2.0, 0.0, 100]')"
has "$r" 'd["builders_at_once"]==0 and d["heavy_jobs_at_once"]==0 and len(d["no_start_because"])==2' && ok "no free disk and 1% free memory: suggests starting nothing" || bad "still suggests starting work with nothing free: $r"
r="$(SG '[14, 48.0, 64, 2.0, 0.4, 99]')"
has "$r" 'd["builders_at_once"]==0 and "disk" in d["no_start_because"][0]' && ok "under 1 GB of free disk: suggests starting nothing, and says why" || bad "suggests starting work with under 1 GB free: $r"
r="$(SG '["not readable here", "not readable here", "not readable here", null, 50.0, 40]')"
has "$r" 'len(d["assumed"])==2 and d["builders_at_once"]==1' && ok "unreadable cores and memory are named as assumed, not used silently" || bad "assumed values were not named: $r"
r="$(SG meminfo 'MemTotal: 8000000 kB|MemFree: 100 kB')"
has "$r" '"free_percent" not in d and "swap_used_gb" not in d' && ok "a missing Linux memory field stays unread, not zero" || bad "a missing memory field was reported as a number: $r"
r="$(SG meminfo 'MemTotal: 8000000 kB|MemAvailable: 2000000 kB|SwapTotal: 1048576 kB|SwapFree: 0 kB')"
has "$r" 'd["free_percent"]==25 and d["swap_used_gb"]==1.0' && ok "present Linux memory fields are read" || bad "Linux memory fields misread: $r"
[ "$(git status --porcelain | grep -v '^?? .claude/' | wc -l | tr -d ' ')" -eq 0 ] && ok "changes nothing in the repository" || bad "changed the repository"

echo
echo "machine-state selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

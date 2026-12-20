#!/usr/bin/env bash
# Self-test for preauthorised-action-example.py. Before anything is done it must refuse each case
# the owner did not approve (no approval, an edited tool, a different input, past the end date, over
# the count, over the total); a dry run changes nothing; a full run does each action once; a rerun
# does nothing twice; and a run stopped partway is finished by running it again.
# Usage: bash preauthorised-action-example.selftest.sh [path/to/preauthorised-action-example.py]
# Everything happens in a throwaway folder. No network.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL_SRC="${1:-$HERE/preauthorised-action-example.py}"
TOOL_SRC="$(cd "$(dirname "$TOOL_SRC")" && pwd)/$(basename "$TOOL_SRC")"
FX="$(mktemp -d "${TMPDIR:-/tmp}/preauth-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
cd "$FX" || exit 1
cp "$TOOL_SRC" tool.py
T() { out="$(python3 -B tool.py "$@" 2>&1)"; rc=$?; }
last() { printf '%s\n' "$out" | tail -n 1; }
lines() { [ -f ledger.txt ] && wc -l < ledger.txt | tr -d ' ' || echo 0; }
approve() {  # approve [extra --print-approval options]: the owner's step, saved by hand
    python3 -B tool.py --print-approval input.csv --target ledger.txt --until 2099-12-31 "$@" > approval.json 2>/dev/null
}
refused() {  # refused <what the RESULT line must say> <case name>
    if [ "$rc" -eq 1 ] && last | grep -q "^RESULT: REFUSED — .*$1" && [ ! -f ledger.txt ]; then ok "$2"
    else bad "$2 (rc $rc: $(last))"; fi
}
printf 'ref,amount\nr1,10.00\nr2,20.00\nr3,30.00\nr4,15.50\nr5,4.50\n' > input.csv   # 5 actions, total 80.00

# --print-approval prints for the owner and writes nothing.
T --print-approval input.csv --target ledger.txt --until 2099-12-31
printf '%s\n' "$out" | grep -q '"max_count": 5' && printf '%s\n' "$out" | grep -q '"max_total": "80.00"' \
    && ok "--print-approval prints the input's count and total as the default caps" || bad "--print-approval output is wrong: $out"
[ "$(ls -A | sort | tr '\n' ' ')" = "input.csv tool.py " ] && ok "--print-approval writes no file" || bad "--print-approval wrote a file: $(ls -A)"

# Each refusal, before anything is done.
T --approval approval.json input.csv;                          refused "no approval file" "a missing approval is refused"
approve; cp tool.py tool.keep; printf '\n# an edit\n' >> tool.py
T --approval approval.json input.csv;                          refused "tool has changed" "an edited tool is refused"
cp tool.keep tool.py
approve; printf 'r6,1.00\n' >> input.csv
T --approval approval.json input.csv;                          refused "not the one the owner approved" "a different input (wrong digest) is refused"
printf 'ref,amount\nr1,10.00\nr2,20.00\nr3,30.00\nr4,15.50\nr5,4.50\n' > input.csv
approve; sed 's/"until": "2099-12-31"/"until": "2020-01-01"/' approval.json > a.tmp && mv a.tmp approval.json
T --approval approval.json input.csv;                          refused "approval ended on 2020-01-01" "an approval past its end date is refused"
approve --max-count 4
T --approval approval.json input.csv;                          refused "over the approved maximum of 4" "an input over the count is refused"
approve --max-total 79.99
T --approval approval.json input.csv;                          refused "over the approved maximum of 79.99" "an input over the total is refused"
T --approval approval.json --dry-run input.csv;                refused "over the approved maximum of 79.99" "a dry run is refused for the same reasons"

# The dry run changes nothing.
approve
T --approval approval.json --dry-run input.csv
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DRY RUN — would do 5, 0 already done; nothing changed' && [ ! -f ledger.txt ] \
    && ok "a dry run says what it would do and changes nothing" || bad "dry run: rc $rc, $(last), ledger $(lines) lines"

# A full run, then a rerun that does nothing twice.
T --approval approval.json input.csv
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DONE — 5 done this run, 0 already done' && [ "$(lines)" -eq 5 ] \
    && ok "a full run does each of the 5 actions once" || bad "full run: rc $rc, $(last), ledger $(lines) lines"
T --approval approval.json input.csv
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DONE — 0 done this run, 5 already done' && [ "$(lines)" -eq 5 ] \
    && ok "a rerun skips every action already done" || bad "rerun: rc $rc, $(last), ledger $(lines) lines"

# A run stopped partway (the action fails at r3), then run again.
rm -f ledger.txt
out="$(EXAMPLE_FAIL_REF=r3 python3 -B tool.py --approval approval.json input.csv 2>&1)"; rc=$?
[ "$rc" -eq 2 ] && last | grep -q '^RESULT: PARTLY DONE — 2 done this run, 0 already done, stopped at r3' && [ "$(lines)" -eq 2 ] \
    && ok "a run stopped at the third action says PARTLY DONE with exit 2" || bad "stopped run: rc $rc, $(last), ledger $(lines) lines"
T --approval approval.json input.csv
[ "$rc" -eq 0 ] && last | grep -q '^RESULT: DONE — 3 done this run, 2 already done' && [ "$(lines)" -eq 5 ] \
    && [ "$(cut -f1 ledger.txt | sort | uniq -d | wc -l | tr -d ' ')" -eq 0 ] \
    && ok "running it again finishes the rest and repeats nothing" || bad "resumed run: rc $rc, $(last), ledger $(lines) lines"
[ "$(printf '%s\n' "$out" | tail -n 1 | grep -c '^RESULT: ')" -eq 1 ] && ok "the last line is the RESULT line" || bad "the last line is not a RESULT line"

echo
echo "preauthorised-action-example selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

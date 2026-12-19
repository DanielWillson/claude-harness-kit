#!/usr/bin/env bash
# Self-test for claude-audit-base.sh. It builds a throwaway project and checks four outcomes:
#   1. A secret the audit finds is never printed (a found secret must not reach a transcript or CI log).
#   2. A rule the action-risk table says is gated, but which sits under "allow" or is missing, FAILS.
#   3. The exit code is the result: 1 on any FAIL, 0 when there are only warnings.
#   4. The contract file's "Harness seeded from" line: absent is a note, unfilled WARNS, filled passes.
# Everything here is fake. No network, no real credentials.
set -uo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
FX="$(mktemp -d "${TMPDIR:-/tmp}/audit-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }

LABELLED="ZZFAKE1234567890SECRETVALUE"            # found by the labelled-secret check
UNLABELLED="q8Zk3LmP0xYv7RtB2nWc5HsJ9dFa1GeU"     # found by the high-entropy check

mkdir -p "$FX/scripts" "$FX/src" "$FX/.claude"
cp "$KIT/claude-audit-base.sh" "$FX/scripts/audit.sh"
cd "$FX" && git init -q
printf 'api_key = "%s"\nblob = "%s"\n' "$LABELLED" "$UNLABELLED" > src/app.py
printf '# Fixture\n\n## Action-risk gates <!-- action-risk -->\n| deploy | `Bash(deploy-prod *)` |\n| mail | `Bash(send-mail *)` |\n| merge | `Bash(gh pr merge *)` |\n\n## Next\n' > CLAUDE.md
# deploy-prod is under ALLOW (the opposite of a gate); send-mail is missing; gh pr merge is gated.
printf '{"permissions":{"allow":["Bash(deploy-prod *)"],"ask":["Bash(gh pr merge *)"],"deny":["Read(./.env*)"]}}' > .claude/settings.json
git add -A && git -c user.email=t@example.invalid -c user.name=selftest commit -qm fixture

out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?

if printf '%s' "$out" | grep -qF -e "$LABELLED" -e "$UNLABELLED"; then bad "a found secret was printed in the audit output"
else ok "found secrets are reported by location only, never printed"; fi
printf '%s' "$out" | grep -q 'src/app.py:1' && ok "the labelled secret is located (file and line)" || bad "the labelled secret was not located"
printf '%s' "$out" | grep -q 'src/app.py:2' && ok "the unlabelled secret is located (file and line)" || bad "the unlabelled secret was not located"
printf '%s' "$out" | grep -q 'sit under ALLOW.*deploy-prod' && ok "a table rule under allow FAILS" || bad "a table rule under allow was not failed"
printf '%s' "$out" | grep -q 'NOT wired.*send-mail' && ok "a table rule missing from settings FAILS" || bad "a missing table rule was not failed"
[ "$rc" -eq 1 ] && ok "exit 1 when something FAILED" || bad "expected exit 1 on FAIL, got $rc"

# Now wire every rule correctly and remove the secrets: only warnings should remain.
printf '{"permissions":{"ask":["Bash(deploy-prod *)","Bash(send-mail *)","Bash(gh pr merge *)"],"deny":["Read(./.env*)"]}}' > .claude/settings.json
printf 'x = 1\n' > src/app.py
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q 'action-risk gates wired' && ok "correctly wired rules pass" || bad "correctly wired rules did not pass"
printf '%s' "$out" | grep -q 'RESULT: FAIL' && bad "clean fixture still reports FAIL" || ok "no FAIL on the corrected fixture"
[ "$rc" -eq 0 ] && ok "exit 0 when there are only warnings" || bad "expected exit 0 with warnings only, got $rc"

# The "Harness seeded from" line of the contract file: absent is a note, unfilled WARNs, filled passes.
printf '%s' "$out" | grep -q "·  no 'Harness seeded from' line in CLAUDE.md" && ok "an absent seeded-from line is a non-scoring note" || bad "an absent seeded-from line was not noted"
printf 'Harness seeded from claude-harness-kit at commit <kit commit> on <YYYY-MM-DD>.\n' >> CLAUDE.md
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q "⚠  CLAUDE.md 'Harness seeded from' line is UNFILLED" && ok "an unfilled seeded-from line WARNS" || bad "an unfilled seeded-from line did not warn"
[ "$rc" -eq 0 ] && ok "an unfilled seeded-from line does not fail the audit" || bad "expected exit 0 with an unfilled seeded-from line, got $rc"
sed 's/<kit commit>/0123abc/; s/<YYYY-MM-DD>/2026-01-02/' CLAUDE.md > CLAUDE.md.new && mv CLAUDE.md.new CLAUDE.md
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q "✓  CLAUDE.md 'Harness seeded from' line is filled" && ok "a filled seeded-from line passes" || bad "a filled seeded-from line did not pass"
printf '%s' "$out" | grep -q 'HARNESS_LOG' && bad "the audit still mentions HARNESS_LOG.md" || ok "no check requires HARNESS_LOG.md"

# Pre-authorised actions: an exact, unexpired, wired one passes; unwired warns; a wildcard or an expired one FAILS.
BASE_SETTINGS='"ask":["Bash(deploy-prod *)","Bash(send-mail *)","Bash(gh pr merge *)"],"deny":["Read(./.env*)"]'
cp CLAUDE.md CLAUDE.md.keep
pa() {  # pa <line to append to the contract> <extra allow entries, JSON> ; sets $out and $rc
    cp CLAUDE.md.keep CLAUDE.md
    printf '\n## Pre-authorised for unattended runs\n- %s\n' "$1" >> CLAUDE.md
    printf '{"permissions":{"allow":[%s],%s}}' "$2" "$BASE_SETTINGS" > .claude/settings.json
    out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
}
pa 'Pre-authorised until 2099-01-01: `Bash(python3 tool.py enter november.csv)` — November only' '"Bash(python3 tool.py enter november.csv)"'
printf '%s' "$out" | grep -q '✓  pre-authorised until 2099-01-01, exact and wired' && [ "$rc" -eq 0 ] && ok "an exact, unexpired, wired pre-authorisation passes" || bad "a valid pre-authorisation did not pass (rc $rc)"
pa 'Pre-authorised until 2099-01-01: `Bash(python3 tool.py enter november.csv)` — November only' ''
printf '%s' "$out" | grep -q '⚠  pre-authorised action is not under allow' && [ "$rc" -eq 0 ] && ok "an unwired pre-authorisation warns" || bad "an unwired pre-authorisation did not warn (rc $rc)"
pa 'Pre-authorised until 2099-01-01: `Bash(python3 tool.py enter *)` — anything' '"Bash(python3 tool.py enter *)"'
printf '%s' "$out" | grep -q '✗  pre-authorisation contains a wildcard' && [ "$rc" -eq 1 ] && ok "a wildcard pre-authorisation FAILS" || bad "a wildcard pre-authorisation was not failed (rc $rc)"
pa 'Pre-authorised until 2020-01-01: `Bash(python3 tool.py enter november.csv)` — November only' '"Bash(python3 tool.py enter november.csv)"'
printf '%s' "$out" | grep -q '✗  pre-authorisation expired on 2020-01-01' && [ "$rc" -eq 1 ] && ok "an expired pre-authorisation FAILS" || bad "an expired pre-authorisation was not failed (rc $rc)"

echo
echo "audit-base selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

#!/usr/bin/env bash
# Self-test for claude-audit-base.sh. It builds a throwaway project and checks four outcomes:
#   1. A secret the audit finds is never printed (a found secret must not reach a transcript or CI log).
#   2. A rule the action-risk table says is gated, but which sits under "allow" or is missing, FAILS.
#   3. The exit code is the result: 1 on any FAIL, 0 when there are only warnings.
#   4. The contract file's "Harness seeded from" line: absent is a note, unfilled WARNS, filled passes.
#   5. Pre-authorisations: only an exact, dated, parseable one passes; a left-behind allow entry FAILS;
#      a push passes only for one named branch, never forced, never the default branch.
#   6. A rule, a secret-looking file or a source directory that is not there is never reported as fine.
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

# The cases below each failed before the fixes of 2026-12-19 (outside review, round 2).
# A pre-authorisation the audit cannot read must not pass in silence: no backticks, expired, wildcard.
pa 'Pre-authorised until 2020-01-01: Bash(python3 tool.py enter *) — anything' '"Bash(python3 tool.py enter *)"'
printf '%s' "$out" | grep -q '✗  pre-authorisation line is not in the exact form' && [ "$rc" -eq 1 ] && ok "a pre-authorisation line the audit cannot parse FAILS" || bad "an unparseable pre-authorisation line was not failed (rc $rc)"
pa 'Pre-authorised until 2099-13-45: `Bash(python3 tool.py enter november.csv)` — November only' '"Bash(python3 tool.py enter november.csv)"'
printf '%s' "$out" | grep -q '✗  pre-authorisation has a date that is not a real date' && [ "$rc" -eq 1 ] && ok "a pre-authorisation with an impossible date FAILS" || bad "an impossible date was not failed (rc $rc)"
# An allow entry that an ask rule also covers, left behind with no dated line, FAILS; with its line it passes.
cp CLAUDE.md.keep CLAUDE.md
printf '{"permissions":{"allow":["Bash(send-mail --to list.txt)"],%s}}' "$BASE_SETTINGS" > .claude/settings.json
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q '✗  allow entry that an ask rule also covers.*send-mail --to list.txt' && [ "$rc" -eq 1 ] && ok "a left-behind allow entry under an ask rule FAILS" || bad "a left-behind allow entry was not failed (rc $rc)"
pa 'Pre-authorised until 2099-01-01: `Bash(send-mail --to list.txt)` — the one list' '"Bash(send-mail --to list.txt)"'
printf '%s' "$out" | grep -q 'allow entry that an ask rule also covers' && bad "a dated pre-authorisation was reported as left behind" || ok "the same allow entry with its dated line is not reported"
[ "$rc" -eq 0 ] && ok "and the audit exits 0 for it" || bad "expected exit 0 for a valid pre-authorisation under an ask rule, got $rc"
printf '%s' "$out" | grep -q 'note: an ask rule also matches this command' && ok "and it is noted that the ask rule may still prompt" || bad "no note that an ask rule also matches the pre-authorised command"

# A pre-authorised push: one named branch passes; a forced push, a refspec, a wildcard or the default branch FAILS.
# The forced-push and default-branch cases passed on the script before 2026-12-20.
pa 'Pre-authorised until 2099-01-01: `Bash(git push origin agent-run-2099-01)` — the run'"'"'s own branch; never forced' '"Bash(git push origin agent-run-2099-01)"'
printf '%s' "$out" | grep -q '✓  pre-authorised until 2099-01-01, exact and wired under allow: Bash(git push origin agent-run-2099-01)' && [ "$rc" -eq 0 ] && ok "a push of one named branch passes" || bad "a push of one named branch did not pass (rc $rc)"
for r in 'git push --force origin agent-run' 'git push origin agent-run --force' 'git push -f origin agent-run' 'git push origin +agent-run' 'git push origin agent-run:main' 'git push origin agent-run other-branch' 'git push'; do
    pa "Pre-authorised until 2099-01-01: \`Bash($r)\` — the run" "\"Bash($r)\""
    printf '%s' "$out" | grep -q '✗  pre-authorised push is not one named branch' && [ "$rc" -eq 1 ] && ok "a pre-authorised push FAILS: $r" || bad "a pre-authorised push was not failed: $r (rc $rc)"
done
for b in main master refs/heads/main; do
    pa "Pre-authorised until 2099-01-01: \`Bash(git push origin $b)\` — the run" "\"Bash(git push origin $b)\""
    printf '%s' "$out" | grep -q '✗  pre-authorised push names the default branch' && [ "$rc" -eq 1 ] && ok "a pre-authorised push of the default branch FAILS: $b" || bad "a push of the default branch was not failed: $b (rc $rc)"
done
git -C "$FX" config init.defaultBranch trunk
pa 'Pre-authorised until 2099-01-01: `Bash(git push origin trunk)` — the run' '"Bash(git push origin trunk)"'
printf '%s' "$out" | grep -q '✗  pre-authorised push names the default branch (trunk)' && [ "$rc" -eq 1 ] && ok "the repository's own default branch name is read, not only main and master" || bad "a push of the configured default branch was not failed (rc $rc)"
git -C "$FX" config --unset init.defaultBranch
pa 'Pre-authorised until 2099-01-01: `Bash(git push origin *)` — any branch' '"Bash(git push origin *)"'
printf '%s' "$out" | grep -q '✗  pre-authorisation contains a wildcard' && [ "$rc" -eq 1 ] && ok "a wildcard push FAILS" || bad "a wildcard push was not failed (rc $rc)"

# A table rule that is only PART of a real entry is not wired: `Bash(gitpush *)` is not `Bash(git push *)`.
printf '# Fixture\n\n## Action-risk gates <!-- action-risk -->\n| push | `Bash(gitpush *)` |\n\n## Next\n' > CLAUDE.md
printf '{"permissions":{"ask":["Bash(git push *)"],"deny":["Read(./.env*)"]}}' > .claude/settings.json
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q 'NOT wired.*Bash(gitpush \*)' && [ "$rc" -eq 1 ] && ok "a table rule that is only part of a settings entry FAILS" || bad "a rule that does not exist was reported as wired (rc $rc)"
cp CLAUDE.md.keep CLAUDE.md
printf '{"permissions":{%s}}' "$BASE_SETTINGS" > .claude/settings.json

# A secret-looking file name the old pattern missed (.token) is a FAIL when tracked.
echo placeholder > session.token
git add session.token && git -c user.email=t@example.invalid -c user.name=selftest commit -qm "token file"
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -A2 'SECRET FILE TRACKED IN GIT' | grep -q 'session.token' && [ "$rc" -eq 1 ] && ok "a tracked .token file FAILS" || bad "a tracked .token file was not failed (rc $rc)"
git rm -q --cached session.token && git -c user.email=t@example.invalid -c user.name=selftest commit -qm "untrack" && rm -f session.token

# A document whose reconcile-code anchor names a path that no longer exists WARNS instead of going quiet.
printf '# Readme\n<!-- reconcile-code: src/app.py src/moved-away.py -->\n' > README.md
git add README.md && git -c user.email=t@example.invalid -c user.name=selftest commit -qm readme
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q '⚠  README.md lists reconcile-code path(s) that do not exist: src/moved-away.py' && ok "a reconcile-code path that no longer exists WARNS" || bad "a missing reconcile-code path was skipped in silence"

# With no source directory the scans read nothing: that is SKIPPED, never a pass.
git rm -q README.md && git -c user.email=t@example.invalid -c user.name=selftest commit -qm "no readme"
mv src src.away
out="$(AUDIT_SKIP_SCA=1 bash scripts/audit.sh 2>&1)"; rc=$?
printf '%s' "$out" | grep -q 'scans of the source — SKIPPED (no source directory' && ok "with no source directory the secret scans say SKIPPED" || bad "the secret scans did not say SKIPPED with no source directory"
printf '%s' "$out" | grep -qE '✓  (no obvious hardcoded secrets|no high-entropy strings|no obvious untrusted-filename|no stray debug|no hardcoded absolute paths)' && bad "a check that read nothing still reported a pass" || ok "no source check reports a pass having read nothing"
mv src.away src

echo
echo "audit-base selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

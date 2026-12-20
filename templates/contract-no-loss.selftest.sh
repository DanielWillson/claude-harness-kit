#!/usr/bin/env bash
# Self-test for contract-no-loss.py. It must pass a pure re-wrap and a move to a named page; fail a
# dropped sentence, a changed word and a dropped qualifier; refuse a page the new contract does not
# name, a dropped line without a reason, and a dropped line that is not in the old contract.
# Usage: bash contract-no-loss.selftest.sh [path/to/contract-no-loss.py]. No network.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL="${1:-$HERE/contract-no-loss.py}"
TOOL="$(cd "$(dirname "$TOOL")" && pwd)/$(basename "$TOOL")"
FX="$(mktemp -d "${TMPDIR:-/tmp}/noloss-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
cd "$FX" || exit 1
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
T() { out="$(python3 -B "$TOOL" "$@" 2>&1)"; rc=$?; }
last() { printf '%s\n' "$out" | tail -n 1; }

cat > old.md <<'MD'
# Contract

## Hard rules
- Never write to the ledger without a dry run first. A dry run prints
  what it would change and changes nothing.
- Every source is covered, never one brand only (owner, 2026-10-09: "all of them, always").

| Rule | Enforced by |
|---|---|
| A push needs the owner's yes | ask `Bash(git push *)` |

## Labels
A label is chosen from the newest reading. When two readings disagree, the older one
is kept only if it was confirmed by hand.

1. Zero is written only when the source says zero.
MD

# 1. re-wrapped and reordered, nothing lost
cat > new.md <<'MD'
# Contract (reorganised)

## Labels
A label is chosen from the newest reading. When two readings disagree,
the older one is kept only if it was confirmed by hand.

- Zero is written only when the source says zero.

## Hard rules
| Rule | Enforced by |
|---|---|
| A push needs the owner's yes | ask `Bash(git push *)` |

> Never write to the ledger without a dry run first. A dry run prints what it would change and
> changes nothing.
- Every source is covered, never one brand only (owner, 2026-10-09: "all of them, always").
MD
T old.md new.md
[ "$rc" -eq 0 ] && last | grep -q "^RESULT: nothing lost" && last | grep -q " 0 lost" \
    && ok "re-wrapped, reordered, list changed to quote: nothing lost" || bad "rewrap: rc $rc, $out"

# 2. moved to a page the new contract names
cat > short.md <<'MD'
# Contract
- Never write to the ledger without a dry run first. A dry run prints what it would change and changes nothing.
- Every source is covered, never one brand only (owner, 2026-10-09: "all of them, always").
| A push needs the owner's yes | ask `Bash(git push *)` |
Before touching labels, read `wiki/labels.md`.
MD
mkdir wiki
cat > wiki/labels.md <<'MD'
# Labels
A label is chosen from the newest reading. When two readings disagree, the older one is kept only
if it was confirmed by hand.
- Zero is written only when the source says zero.
MD
T old.md short.md wiki/labels.md
[ "$rc" -eq 0 ] && last | grep -q "3 moved to a named page" \
    && ok "sentences moved to a page the contract names count as moved" || bad "moved: rc $rc, $(last)"

# 3. the same page, not named
sed 's#wiki/labels.md#the wiki#' short.md > unnamed.md
T old.md unnamed.md wiki/labels.md
[ "$rc" -eq 2 ] && last | grep -q "does not name" \
    && ok "a page the new contract does not name is refused" || bad "unnamed: rc $rc, $(last)"

# 4. moved without giving the page: lost
T old.md short.md
[ "$rc" -eq 1 ] && printf '%s\n' "$out" | grep -q "^LOST  old.md:13  A label is chosen" && last | grep -q "3 lost" \
    && ok "moved sentences with no page given are reported lost, with their line" || bad "no page: rc $rc, $out"

# 5. a qualifier dropped
sed 's/, never one brand only//' new.md > q.md
T old.md q.md
[ "$rc" -eq 1 ] && printf '%s\n' "$out" | grep -q "^LOST .*never one brand only" && last | grep -q " 1 lost" \
    && ok "a dropped qualifier fails" || bad "qualifier: rc $rc, $out"

# 6. one word changed in a quote
sed 's/all of them, always/all of them/' new.md > w.md
T old.md w.md
[ "$rc" -eq 1 ] && last | grep -q " 1 lost" && ok "a changed word in a dated quote fails" || bad "word: rc $rc, $(last)"

# 7. a table cell changed
sed 's/ask `Bash(git push \*)`/nothing yet/' new.md > t.md
T old.md t.md
[ "$rc" -eq 1 ] && printf '%s\n' "$out" | grep -q "^LOST .*Bash(git push" && ok "a changed table cell fails" || bad "table: rc $rc, $out"

# 8. dropped on purpose, with a reason
grep -v "Zero is written" new.md > d.md
printf '%s\n' 'Zero is written only when the source says zero.  # replaced by the release rules, owner 2026-12-01' > dropped.txt
T old.md d.md --dropped dropped.txt
[ "$rc" -eq 0 ] && last | grep -q "1 dropped with a reason, 0 lost" \
    && ok "a sentence dropped with a reason passes and is counted" || bad "dropped: rc $rc, $(last)"

# 9. dropped without a reason
printf '%s\n' 'Zero is written only when the source says zero.' > noreason.txt
T old.md d.md --dropped noreason.txt
[ "$rc" -eq 2 ] && last | grep -q "without a reason" && ok "a dropped line with no reason is refused" || bad "noreason: rc $rc, $(last)"

# 10. dropped line that is not in the old contract
printf '%s\n' 'Zero is written whenever convenient.  # typo' > wrong.txt
T old.md d.md --dropped wrong.txt
[ "$rc" -eq 2 ] && last | grep -q "not in the old contract" && ok "a dropped line matching nothing is refused" || bad "wrong: rc $rc, $(last)"

# 11. usage and unreadable file
T old.md
[ "$rc" -eq 2 ] && last | grep -q "^RESULT: not run (usage)" && ok "one file only: usage, not a pass" || bad "usage: rc $rc, $(last)"
T old.md nowhere.md
[ "$rc" -eq 2 ] && last | grep -q "could not be read" && ok "an unreadable file is not a pass" || bad "unreadable: rc $rc, $(last)"

# 12. an empty new contract loses everything
: > empty.md
T old.md empty.md
[ "$rc" -eq 1 ] && last | grep -q "^RESULT: FAIL" && ok "an empty new contract fails" || bad "empty: rc $rc, $(last)"

echo
echo "contract-no-loss selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

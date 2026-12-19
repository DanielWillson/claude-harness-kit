#!/usr/bin/env bash
# Self-test for the review-page generator. It checks the properties that matter to the reader:
# nothing is chosen for them, everything can be commented on, and the page is self-contained.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
FX="$(mktemp -d "${TMPDIR:-/tmp}/review-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }
cat > "$FX/doc.md" <<'MD'
## 1. First section

A paragraph with **bold**, `code` and a [link](https://example.invalid/x).

- top item
  - nested item

| Kind | Note |
|---|---|
| a | b |

> a quote

:::decision D1 A choice
Context for the choice.
- [default] The recommended option
- Another option
:::
MD
python3 "$HERE/review.py" "$FX/doc.md" -o "$FX/out.html" --title "Self test" > "$FX/log.txt" 2>&1 \
    && ok "builds from Markdown" || { bad "build failed: $(cat "$FX/log.txt")"; }
H="$FX/out.html"
grep -q '1 decisions' "$FX/log.txt" && ok "finds the decision block" || bad "decision block not found"
[ "$(grep -o 'class="blk' "$H" | wc -l | tr -d ' ')" -ge 6 ] && ok "heading, paragraph, both list items, table row and quote can each be commented on" || bad "some elements cannot be commented on"
grep -q 'type="radio"' "$H" && ! grep -q 'type="radio"[^>]* checked' "$H" && ok "no option is preselected" || bad "an option is preselected"
grep -q 'OPEN, not answered' "$H" && ok "unanswered decisions are exported as open" || bad "unanswered decisions are not exported as open"
! grep -qiE '<(script|link|img)[^>]+(src|href)="https?://' "$H" && ok "the page loads nothing from the network" || bad "the page loads something from the network"
python3 - "$H" <<'PY' && ok "the embedded data is valid JSON" || bad "embedded data is not valid JSON"
import json, re, sys
s = open(sys.argv[1], encoding="utf-8").read()
m = re.search(r"const DOC=(\{.*?\});\n", s, re.S)
d = json.loads(m.group(1).replace("<\\/", "</"))
assert d["decisions"][0]["id"] == "D1" and d["decisions"][0]["default"] == 0 and len(d["decisions"][0]["opts"]) == 2
PY
echo
echo "review-page selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

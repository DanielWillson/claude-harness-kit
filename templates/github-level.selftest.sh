#!/usr/bin/env bash
# Self-test for github-level.py, against a FAKE `gh` put first on PATH. Nothing reaches GitHub.
# The fake records every call and answers from a small state file standing in for one repository:
# no rules; the kit's ruleset at level 2; at level 3; a foreign ruleset present; a private
# repository where GitHub does not enforce rulesets; and gh not signed in.
# Usage: bash github-level.selftest.sh [path/to/github-level.py]. No network.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL="${1:-$HERE/github-level.py}"
TOOL="$(cd "$(dirname "$TOOL")" && pwd)/$(basename "$TOOL")"
FX="$(mktemp -d "${TMPDIR:-/tmp}/ghlevel-selftest.XXXXXX")" || exit 1
trap 'rm -rf "$FX"' EXIT
PASS=0; FAIL=0
ok()  { echo "  ✓  $1"; PASS=$((PASS+1)); }
bad() { echo "  ✗  $1"; FAIL=$((FAIL+1)); }

mkdir -p "$FX/bin"
cat > "$FX/bin/gh" <<'FAKE'
#!/usr/bin/env python3
# Fake gh: answers `gh api ...` from $FAKE_GH_STATE and appends each call to $FAKE_GH_LOG.
import json, os, sys
args = sys.argv[1:]
body = sys.stdin.read() if "--input" in args else ""
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(json.dumps({"args": args, "body": body}) + "\n")
st_path = os.environ["FAKE_GH_STATE"]
st = json.load(open(st_path))
def out(x): print(json.dumps(x)); sys.exit(0)
def err(msg, rc=1): sys.stderr.write(msg + "\n"); sys.exit(rc)
def save(): json.dump(st, open(st_path, "w"))
if not st["signed_in"]:
    err("To get started with GitHub CLI, please run:  gh auth login", 4)
if args[:1] != ["api"]:
    err("fake gh: only `gh api` is faked")
method, rest = "GET", args[1:]
if rest[:1] == ["-X"]:
    method, rest = rest[1], rest[2:]
path = rest[0]
full = st["repo"]["full_name"]
if path == "user": out(st["user"])
if path in ("repos/{owner}/{repo}", "repos/" + full): out(st["repo"])
if path.startswith("orgs/"): err("Not Found (HTTP 404)")
base = "repos/%s/" % full
if not path.startswith(base): err("Not Found (HTTP 404)")
sub = path[len(base):]
if sub.startswith("rulesets") and st.get("rulesets_forbidden"):
    err("Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)")
if method == "GET" and sub.startswith("rulesets?"):
    out([{k: v for k, v in r.items() if k != "rules"} for r in st["rulesets"]])
if method == "GET" and sub == "rules/branches/" + st["repo"]["default_branch"]:
    if not st["enforced"]: out([])
    out([dict(rule, ruleset_id=r["id"]) for r in st["rulesets"] if r["enforcement"] == "active" for rule in r["rules"]])
if method == "GET" and sub.startswith("branches/"): err("Branch not protected (HTTP 404)")
if method == "POST" and sub == "rulesets":
    b = json.loads(body); b.update(id=st["next_id"], source_type="Repository", source=full)
    st["next_id"] += 1; st["rulesets"].append(b); save(); out(b)
if method in ("PUT", "DELETE") and sub.startswith("rulesets/"):
    rid = int(sub.split("/")[1])
    keep = [r for r in st["rulesets"] if r["id"] != rid]
    if len(keep) == len(st["rulesets"]): err("Not Found (HTTP 404)")
    if method == "PUT":
        b = json.loads(body); b.update(id=rid, source_type="Repository", source=full); keep.append(b)
    st["rulesets"] = keep; save()
    if method == "PUT": out(b)
    sys.exit(0)
err("fake gh: unhandled %s %s" % (method, path))
FAKE
chmod +x "$FX/bin/gh"
export PATH="$FX/bin:$PATH" FAKE_GH_LOG="$FX/log" FAKE_GH_STATE="$FX/state.json"

# scenario NAME: writes the stand-in repository's state.
scenario() {
    python3 - "$1" > "$FX/state.json" <<'PY'
import json, sys
name = sys.argv[1]
L2 = [{"type": "deletion"}, {"type": "non_fast_forward"},
      {"type": "update", "parameters": {"update_allows_fetch_and_merge": False}},
      {"type": "pull_request", "parameters": {"required_approving_review_count": 1}}]
L3 = L2 + [{"type": "required_status_checks", "parameters": {"strict_required_status_checks_policy": False,
            "required_status_checks": [{"context": "selftest"}]}}]
def rs(i, n, rules): return {"id": i, "name": n, "target": "branch", "enforcement": "active",
                             "source_type": "Repository", "source": "acme/widget", "rules": rules}
st = {"signed_in": True, "enforced": True, "next_id": 100, "rulesets": [],
      "user": {"login": "agent-bot"},
      "repo": {"full_name": "acme/widget", "default_branch": "main", "visibility": "public", "private": False,
               "owner": {"login": "acme", "type": "Organization"}, "permissions": {"admin": False, "push": True}}}
if name == "level2": st["rulesets"] = [rs(7, "harness-kit-github-level", L2)]
if name == "level3": st["rulesets"] = [rs(7, "harness-kit-github-level", L3)]
if name == "foreign": st["rulesets"] = [rs(9, "Team rules", [{"type": "deletion"}])]
if name == "foreign_held":
    st["rulesets"] = [rs(9, "Protect main", [{"type": "deletion"}, {"type": "non_fast_forward"}, {"type": "update"}])]
if name == "private":
    st["repo"].update(visibility="private", private=True)
    st["rulesets"] = [rs(7, "harness-kit-github-level", L2)]; st["enforced"] = False
if name == "forbidden":
    st["repo"].update(visibility="private", private=True); st["rulesets_forbidden"] = True
if name == "signedout": st["signed_in"] = False
if name == "owner":
    st["user"] = {"login": "acme", "plan": {"name": "free"}}
    st["repo"]["owner"] = {"login": "acme", "type": "User"}; st["repo"]["permissions"]["admin"] = True
if name == "owner_foreign":
    st["user"] = {"login": "acme", "plan": {"name": "pro"}}
    st["repo"]["owner"] = {"login": "acme", "type": "User"}; st["repo"]["permissions"]["admin"] = True
    st["rulesets"] = [rs(9, "Team rules", [{"type": "deletion"}])]
if name == "owner_level2":
    st["user"] = {"login": "acme", "plan": {"name": "pro"}}
    st["repo"]["owner"] = {"login": "acme", "type": "User"}; st["repo"]["permissions"]["admin"] = True
    st["rulesets"] = [rs(9, "Team rules", [{"type": "deletion"}]), rs(7, "harness-kit-github-level", L2)]
print(json.dumps(st))
PY
    : > "$FX/log"
}
T() { out="$(python3 -B "$TOOL" "$@" 2>&1)"; rc=$?; }
last() { printf '%s\n' "$out" | tail -n 1; }
writes() { grep -c '"-X"' "$FX/log" || true; }
has() { printf '%s\n' "$out" | grep -qF -- "$1"; }
foreign_unchanged() { python3 -c "import json,sys; s=json.load(open('$FX/state.json')); r=[x for x in s['rulesets'] if x['id']==9]; sys.exit(0 if r==[{'id':9,'name':'Team rules','target':'branch','enforcement':'active','source_type':'Repository','source':'acme/widget','rules':[{'type':'deletion'}]}] else 1)"; }

echo "show"
scenario none;      T show
[ "$rc" -eq 0 ] && [ "$(last)" = "RESULT: level 1 in force" ] && has "Missing for level 2" && [ "$(writes)" = 0 ] \
    && ok "no rules: level 1, names what level 2 lacks, writes nothing" || bad "no rules: rc $rc, $(last)"
scenario level2;    T show
[ "$rc" -eq 0 ] && [ "$(last)" = "RESULT: level 2 in force" ] && has "made by this tool" && has "Missing for level 3: named checks" \
    && ok "kit ruleset at level 2 reads as level 2" || bad "level2: rc $rc, $(last)"
scenario level3;    T show
[ "$rc" -eq 0 ] && [ "$(last)" = "RESULT: level 3 in force" ] && has "(selftest)" \
    && ok "kit ruleset at level 3 reads as level 3, naming the check" || bad "level3: rc $rc, $(last)"
scenario foreign;   T show
[ "$rc" -eq 0 ] && [ "$(last)" = "RESULT: level 1 in force" ] && has "Team rules: active, not made by this tool" && [ "$(writes)" = 0 ] \
    && ok "a foreign ruleset is reported as not the tool's own" || bad "foreign: rc $rc, $(last)"
scenario foreign_held; T show
[ "$rc" -eq 0 ] && last | grep -q "^RESULT: level 1 in force (merge held for administrators by other rules" \
    && has "merge is already held" && ! has "the agent's identity may merge" \
    && ok "another ruleset holding the merge without a review is not reported as 'the agent may merge'" || bad "foreign_held: rc $rc, $(last)"
scenario private;   T show
[ "$rc" -eq 0 ] && last | grep -q "^RESULT: level 1 in force (a ruleset exists but GitHub does not enforce it" && has "hands over a patch" \
    && ok "private repository, ruleset not enforced: level 1, says why" || bad "private: rc $rc, $(last)"
scenario forbidden; T show
[ "$rc" -eq 0 ] && last | grep -q "^RESULT: level 1 in force (GitHub does not enforce rules" \
    && ok "private repository where GitHub refuses rulesets: level 1, says why" || bad "forbidden: rc $rc, $(last)"
scenario signedout; T show
[ "$rc" -eq 2 ] && last | grep -q "^RESULT: could not tell (gh is not signed in" \
    && ok "gh not signed in: could not tell, and why" || bad "signedout: rc $rc, $(last)"
scenario owner;     T show
[ "$rc" -eq 0 ] && has "MOST IMPORTANT" && has "ADMINISTRATOR" && has "GitHub plan: free" \
    && ok "an administrator sign-in gets the most important caveat first" || bad "admin caveat: rc $rc"
scenario level2;    T show
! has "MOST IMPORTANT" && ok "a non-admin sign-in gets no admin caveat" || bad "non-admin shows admin caveat"

echo "plan"
scenario none;      T plan 2
[ "$rc" -eq 0 ] && has "gh api -X POST repos/acme/widget/rulesets --input -" && has '"name": "harness-kit-github-level"' \
    && has '"~DEFAULT_BRANCH"' && [ "$(writes)" = 0 ] && last | grep -q "nothing was changed" \
    && ok "plan 2 prints the call and body and makes no write" || bad "plan 2: rc $rc, writes $(writes), $(last)"
scenario level2;    T plan 3 --check selftest
[ "$rc" -eq 0 ] && has "gh api -X PUT repos/acme/widget/rulesets/7" && has '"context": "selftest"' && [ "$(writes)" = 0 ] \
    && ok "plan 3 updates the tool's own ruleset, no write made" || bad "plan 3: rc $rc, $(last)"
scenario level2;    T plan 1
[ "$rc" -eq 0 ] && has "gh api -X DELETE repos/acme/widget/rulesets/7" && [ "$(writes)" = 0 ] \
    && ok "plan 1 names only the tool's own ruleset for deletion, no write made" || bad "plan 1: rc $rc, $(last)"
scenario none;      T plan 3
[ "$rc" -eq 1 ] && last | grep -q "^RESULT: REFUSED — level 3 needs the names of the checks" \
    && ok "plan 3 without --check is refused" || bad "plan 3 no check: rc $rc, $(last)"

echo "set"
scenario owner;     T set 2
[ "$rc" -eq 1 ] && last | grep -q "^RESULT: REFUSED — set changes GitHub's rules and is for the owner only" && [ ! -s "$FX/log" ] \
    && ok "set without --i-am-the-owner is refused and calls gh not at all" || bad "set no flag: rc $rc, $(last)"
scenario owner_foreign; T set 2 --i-am-the-owner
nw="$(writes)"
body_ok="$(python3 - "$FX/log" <<'PY'
import json, sys
calls = [json.loads(l) for l in open(sys.argv[1])]
w = [c for c in calls if "-X" in c["args"]]
b = json.loads(w[0]["body"]) if len(w) == 1 else {}
types = sorted(r["type"] for r in b.get("rules", []))
ok = (len(w) == 1 and w[0]["args"][:4] == ["api", "-X", "POST", "repos/acme/widget/rulesets"]
      and b["name"] == "harness-kit-github-level" and b["enforcement"] == "active"
      and b["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
      and types == ["deletion", "non_fast_forward", "pull_request", "update"]
      and b["bypass_actors"] == [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request"}])
print("yes" if ok else "no")
PY
)"
[ "$rc" -eq 0 ] && [ "$nw" = 1 ] && [ "$body_ok" = yes ] && has "This is what will be done:" \
    && last | grep -q "^RESULT: set level 2; read back: level 2 in force" \
    && ok "set 2 prints the plan, sends one write with the expected body, reads level 2 back" || bad "set 2: rc $rc, writes $nw, body $body_ok, $(last)"
foreign_unchanged && ok "set 2 left the foreign ruleset exactly as it was" || bad "set 2 changed the foreign ruleset"
scenario owner_level2; T set 1 --i-am-the-owner
nw="$(writes)"
[ "$rc" -eq 0 ] && [ "$nw" = 1 ] && grep -q '"DELETE", "repos/acme/widget/rulesets/7"' "$FX/log" \
    && last | grep -q "^RESULT: set level 1; read back: level 1 in force" \
    && ok "set 1 deletes only the tool's own ruleset (one write) and reads level 1 back" || bad "set 1: rc $rc, writes $nw, $(last)"
foreign_unchanged && ok "set 1 left the foreign ruleset exactly as it was" || bad "set 1 changed the foreign ruleset"
scenario owner_foreign; T set 1 --i-am-the-owner
[ "$rc" -eq 0 ] && [ "$(writes)" = 0 ] && foreign_unchanged \
    && ok "set 1 with only a foreign ruleset makes no call and changes nothing" || bad "set 1 foreign only: rc $rc, $(last)"
scenario owner_level2; T set 3 --check selftest --i-am-the-owner
[ "$rc" -eq 0 ] && [ "$(writes)" = 1 ] && grep -q '"PUT", "repos/acme/widget/rulesets/7"' "$FX/log" && foreign_unchanged \
    && last | grep -q "read back: level 3 in force" \
    && ok "set 3 updates the tool's own ruleset in place, foreign one untouched" || bad "set 3: rc $rc, $(last)"
scenario private; python3 - "$FX/state.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1])); s["rulesets"] = []; s["user"] = {"login": "acme"}
s["repo"]["owner"] = {"login": "acme", "type": "User"}; s["repo"]["permissions"]["admin"] = True
json.dump(s, open(sys.argv[1], "w"))
PY
T set 2 --i-am-the-owner
[ "$rc" -eq 2 ] && last | grep -q "^RESULT: FAILED — asked for level 2 but GitHub reports level 1" \
    && ok "set 2 where GitHub does not enforce it reports the failure, not success" || bad "set 2 unenforced: rc $rc, $(last)"
scenario signedout; T set 2 --i-am-the-owner
[ "$rc" -eq 2 ] && last | grep -q "^RESULT: could not tell (gh is not signed in" && [ "$(writes)" = 0 ] \
    && ok "set with gh not signed in writes nothing" || bad "set signed out: rc $rc, $(last)"

echo
echo "github-level selftest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

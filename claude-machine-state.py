#!/usr/bin/env python3
"""Print the state of this computer and of this project's setup. Changes nothing.

    python3 scripts/machine-state.py           # plain text
    python3 scripts/machine-state.py --json    # the same facts as JSON
    python3 scripts/machine-state.py --sizes   # also measure caches and worktrees (slower)

Run it at the start of a run and at each check-in. It reports facts and a starting suggestion
for how much to run at once on the whole computer (not per session). It always exits 0 when it
could report: the exit code says nothing about capacity. It does not decide: the limits for a run are set by whoever is
running it, written in the hand-off file, and revisited as the machine and the work change.

Anything it cannot read from where it is running is reported as "not readable here", never
as zero. Inside a sandbox the process list and swap are often hidden.
"""
import json, os, platform, shutil, subprocess, sys, time

HEAVY = {"node": "node", "python": "python", "go": "go build/test", "java": "java/gradle",
         "gradle": "java/gradle", "xcodebuild": "xcodebuild", "Simulator": "simulator",
         "qemu": "emulator", "emulator": "emulator", "docker": "containers", "OrbStack": "containers",
         "com.docker": "containers", "claude": "claude sessions", "cargo": "cargo", "rustc": "cargo"}
CACHES = ["~/.npm", "~/.cache/uv", "~/.cache/pip", "~/Library/Caches/go-build", "~/.cache/go-build",
          "~/go/pkg/mod", "~/Library/Developer/Xcode/DerivedData",
          "~/Library/Developer/CoreSimulator/Devices", "~/.gradle/caches", "~/.cargo/registry"]
UNREADABLE = "not readable here"


def run(cmd, timeout=6, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def gb(n):
    return round(n / 1024 ** 3, 1)


def parse_meminfo(text):
    """Free memory and swap from Linux /proc/meminfo. A field that is absent is left out, so the
    caller keeps "not readable here": an old kernel without MemAvailable used to be reported as
    0% free, and a missing swap line as 0 GB in use."""
    kv, out = {}, {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        if v.split() and v.split()[0].isdigit():
            kv[k.strip()] = int(v.split()[0]) * 1024
    if kv.get("MemTotal") and "MemAvailable" in kv:
        out["free_percent"] = round(100 * kv["MemAvailable"] / kv["MemTotal"])
    if "SwapTotal" in kv and "SwapFree" in kv:
        out["swap_used_gb"] = gb(kv["SwapTotal"] - kv["SwapFree"])
    return out


def clean_remote(url):
    """The remote address without anything that could be a credential: no user or password, no
    query string, no fragment. A token can sit in any of the three."""
    url = url.strip()
    for sep in ("?", "#"):
        url = url.split(sep, 1)[0]
    if "://" in url:
        scheme, rest = url.split("://", 1)
        host, slash, path = rest.partition("/")
        return scheme + "://" + host.rsplit("@", 1)[-1] + slash + path
    head, slash, tail = url.partition("/")          # the short form, user@host:path
    return head.rsplit("@", 1)[-1] + slash + tail


def suggest(cores, mem_total_gb, free_percent, load1, disk_free_gb, disk_percent_full):
    """A starting suggestion for how much to run at once, for the whole computer. Arguments that
    could not be read are passed as anything that is not a number."""
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    assumed = []
    if not num(cores):
        cores = 2; assumed.append("cores not readable: 2 assumed")
    if not num(mem_total_gb):
        mem_total_gb = 8.0; assumed.append("total memory not readable: 8 GB assumed")
    builders = max(1, min(cores // 4, int(mem_total_gb // 12)))
    heavy = 2 if (cores >= 16 and mem_total_gb >= 64) else 1
    how = (f"builders = smaller of cores/4 ({cores // 4}) and memory/12 GB ({int(mem_total_gb // 12)}), never under 1 "
           f"unless nothing should start; heavy jobs = 1, or 2 on a computer with at least 16 cores and 64 GB")
    lowered = []
    if num(load1) and load1 > cores / 2:
        lowered.append(f"load is {load1}, over half the cores")
    if num(free_percent) and free_percent < 30:
        lowered.append(f"only {free_percent}% of memory is free")
    if num(disk_percent_full) and disk_percent_full >= 90:
        lowered.append(f"the disk is {disk_percent_full}% full")
    if lowered:
        builders, heavy = max(1, (builders + 1) // 2), 1
    # Why this exists: with no free disk and 1% of memory free the script still suggested "2 builders
    # and 1 heavy job" (outside review, 2026-12-19). When nothing can fit, it suggests starting nothing.
    no_start = []
    if num(disk_free_gb) and disk_free_gb < 1:
        no_start.append(f"{disk_free_gb} GB of disk is free")
    if num(free_percent) and free_percent < 5:
        no_start.append(f"{free_percent}% of memory is free")
    if no_start:
        builders = heavy = 0
    return {
        "builders_at_once": builders, "heavy_jobs_at_once": heavy, "how": how,
        "lowered_because": lowered, "no_start_because": no_start, "assumed": assumed,
        "note": "This arithmetic is this script's own rule of thumb, not a measured result, and it enforces "
                "nothing. It is for the whole computer, not for each session: other runs, CI and what the "
                "owner is doing on it share the same number. It cannot see a job another session is about "
                "to start. Two heavy jobs at once usually make both slow.",
    }


def memory():
    out = {"total_gb": UNREADABLE, "free_percent": UNREADABLE, "swap_used_gb": UNREADABLE}
    try:
        out["total_gb"] = gb(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (ValueError, OSError, AttributeError):
        pass
    if os.path.exists("/proc/meminfo"):
        out.update(parse_meminfo(open("/proc/meminfo").read()))
    elif platform.system() == "Darwin":
        rc, text = run(["memory_pressure"])
        for line in text.splitlines():
            if "free percentage" in line:
                out["free_percent"] = int(line.rsplit(":", 1)[1].strip().rstrip("%"))
        rc, text = run(["sysctl", "-n", "vm.swapusage"])
        if rc == 0 and "used" in text:
            used = text.split("used =")[1].split()[0]
            out["swap_used_gb"] = round(float(used[:-1]) / (1024 if used.endswith("M") else 1), 1)
    return out


def processes():
    rc, text = run(["ps", "-axo", "rss=,comm="])
    lines = [l for l in text.splitlines() if l.strip()]
    if rc != 0 or len(lines) < 15:           # a sandbox shows only this command's own processes
        return UNREADABLE
    found = {}
    for l in lines:
        parts = l.split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        name = os.path.basename(parts[1].strip())
        for key, label in HEAVY.items():
            if name.lower().startswith(key.lower()):
                c = found.setdefault(label, {"count": 0, "memory_gb": 0.0})
                c["count"] += 1
                c["memory_gb"] = round(c["memory_gb"] + int(parts[0]) / 1024 ** 2, 1)
                break
    return found


def du_gb(path):
    rc, text = run(["du", "-sk", path], timeout=8)
    return gb(int(text.split()[0]) * 1024) if rc == 0 and text.split() else UNREADABLE


def settings_file(path, managed=False):
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        return None
    info = {"path": path, "valid_json": False}
    try:
        data = json.load(open(path, encoding="utf-8"))
        info["valid_json"] = True
    except (OSError, ValueError):
        return info                           # present but ignored by Claude Code: say so
    if managed and isinstance(data, dict):
        sb = data.get("sandbox", {}) if isinstance(data.get("sandbox"), dict) else {}
        perms = data.get("permissions", {}) if isinstance(data.get("permissions"), dict) else {}
        info.update({"sandbox_enabled": sb.get("enabled"), "sandbox_required": sb.get("failIfUnavailable"),
                     "unsandboxed_retry_allowed": sb.get("allowUnsandboxedCommands", True),
                     "bypass_mode_disabled": perms.get("disableBypassPermissionsMode") == "disable",
                     "deny_rules": len(perms.get("deny", []))})
    return info


def gather(sizes):
    s = {"when": time.strftime("%Y-%m-%d %H:%M"), "system": platform.system() + " " + platform.machine(),
         "cores": os.cpu_count() or UNREADABLE, "memory": memory()}
    du = shutil.disk_usage(os.getcwd())
    s["disk"] = {"free_gb": gb(du.free), "total_gb": gb(du.total), "percent_full": round(100 * du.used / du.total)}
    try:
        s["load_1_5_15"] = [round(x, 1) for x in os.getloadavg()]
    except (OSError, AttributeError):
        s["load_1_5_15"] = UNREADABLE
    s["heavy_processes"] = processes()

    rc, top = run(["git", "rev-parse", "--show-toplevel"])
    if rc == 0:
        top = top.strip()
        _, wt = run(["git", "worktree", "list", "--porcelain"], cwd=top)
        paths = [l[9:] for l in wt.splitlines() if l.startswith("worktree ")]
        _, br = run(["git", "branch", "--format=%(refname:short)"], cwd=top)
        _, name = run(["git", "config", "user.name"], cwd=top)
        _, mail = run(["git", "config", "user.email"], cwd=top)
        _, url = run(["git", "remote", "get-url", "origin"], cwd=top)
        _, cur = run(["git", "branch", "--show-current"], cwd=top)
        url = clean_remote(url)               # never print a token embedded in a remote address
        s["git"] = {"repository": top, "branch": cur.strip() or "detached", "worktrees": len(paths),
                    "local_branches": len([b for b in br.splitlines() if b.strip()]),
                    "commits_as": (name.strip() + " <" + mail.strip() + ">") if name.strip() else "not set",
                    "remote": url or "none",
                    "github_login": "not checked (this command does not call GitHub)"}
        if sizes:
            s["git"]["worktree_sizes_gb"] = {p: du_gb(p) for p in paths[:40]}
    else:
        s["git"] = "not a git repository"

    if sizes:
        s["caches_gb"] = {c: du_gb(os.path.expanduser(c)) for c in CACHES if os.path.isdir(os.path.expanduser(c))}

    managed = ["/Library/Application Support/ClaudeCode/managed-settings.json",
               "/etc/claude-code/managed-settings.json",
               "C:/Program Files/ClaudeCode/managed-settings.json"]
    s["claude_settings"] = {
        "machine_level": next((x for x in (settings_file(m, managed=True) for m in managed) if x), "none found"),
        "user": settings_file("~/.claude/settings.json") or "none",
        "project": settings_file(".claude/settings.json") or "none in this folder",
        "project_local": settings_file(".claude/settings.local.json") or "none",
    }

    s["starting_suggestion"] = suggest(
        s["cores"], s["memory"]["total_gb"], s["memory"]["free_percent"],
        s["load_1_5_15"][0] if isinstance(s["load_1_5_15"], list) else None,
        s["disk"]["free_gb"], s["disk"]["percent_full"])
    return s


def show(s):
    m, d = s["memory"], s["disk"]
    print(f"Machine state, {s['when']}  ({s['system']})\n")
    print(f"  Cores            {s['cores']}")
    print(f"  Memory           {m['total_gb']} GB total; free: {m['free_percent']}{'%' if isinstance(m['free_percent'], int) else ''}; swap in use: {m['swap_used_gb']}{' GB' if not isinstance(m['swap_used_gb'], str) else ''}")
    print(f"  Disk             {d['free_gb']} GB free of {d['total_gb']} GB ({d['percent_full']}% full)")
    print(f"  Load (1/5/15m)   {s['load_1_5_15']}")
    hp = s["heavy_processes"]
    if isinstance(hp, str):
        print(f"  Heavy processes  {hp}")
    elif not hp:
        print("  Heavy processes  none seen")
    else:
        print("  Heavy processes  " + "; ".join(f"{k}: {v['count']} ({v['memory_gb']} GB)" for k, v in sorted(hp.items())))
    g = s["git"]
    if isinstance(g, str):
        print(f"\n  Git              {g}")
    else:
        print(f"\n  Repository       {g['repository']}  (branch {g['branch']})")
        print(f"  Worktrees        {g['worktrees']};  local branches: {g['local_branches']}")
        print(f"  Commits as       {g['commits_as']}")
        print(f"  Remote           {g['remote']}")
        print(f"  GitHub login     {g['github_login']}")
        for p, size in g.get("worktree_sizes_gb", {}).items():
            print(f"    {size} GB  {p}")
    if "caches_gb" in s:
        print("\n  Caches")
        for c, size in s["caches_gb"].items():
            print(f"    {size} GB  {c}")
    print("\n  Claude Code settings")
    for label, key in (("machine level", "machine_level"), ("user", "user"), ("project", "project"), ("project, local", "project_local")):
        v = s["claude_settings"][key]
        if isinstance(v, str):
            print(f"    {label:15} {v}")
            continue
        state = "valid" if v["valid_json"] else "NOT VALID JSON: Claude Code ignores the whole file"
        extra = ""
        if "sandbox_enabled" in v:
            extra = (f"; sandbox on: {v['sandbox_enabled']}; sandbox required: {v['sandbox_required']}; "
                     f"retry outside sandbox allowed: {v['unsandboxed_retry_allowed']}; "
                     f"bypass mode disabled: {v['bypass_mode_disabled']}; deny rules: {v['deny_rules']}")
        print(f"    {label:15} {v['path']} ({state}{extra})")
    sg = s["starting_suggestion"]
    if sg["no_start_because"]:
        print("\n  Starting suggestion: start nothing new yet, because " + "; ".join(sg["no_start_because"]) + ".")
        print("    Confirm the reading a second way (for disk, `df -h .`), then free space or memory first.")
    else:
        print(f"\n  Starting suggestion: {sg['builders_at_once']} builders and {sg['heavy_jobs_at_once']} heavy job(s) at once, for the whole computer.")
    print(f"    {sg['how']}.")
    if sg["lowered_because"] and not sg["no_start_because"]:
        print("    Halved for now because " + "; ".join(sg["lowered_because"]) + ".")
    if sg["assumed"]:
        print("    Based partly on assumed values (" + "; ".join(sg["assumed"]) + "): treat it as weaker.")
    print(f"    {sg['note']}")


def main():
    s = gather("--sizes" in sys.argv)
    if "--json" in sys.argv:
        print(json.dumps(s, indent=1))
    else:
        show(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())

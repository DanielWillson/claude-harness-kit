#!/usr/bin/env python3
"""Print the state of this computer and of this project's setup. Changes nothing.

    python3 scripts/machine-state.py           # plain text
    python3 scripts/machine-state.py --json    # the same facts as JSON
    python3 scripts/machine-state.py --sizes   # also measure caches and worktrees (slower)

Run it at the start of a run and at each check-in. It reports facts and a starting suggestion
for how much to run at once. It does not decide: the limits for a run are set by whoever is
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


def memory():
    out = {"total_gb": UNREADABLE, "free_percent": UNREADABLE, "swap_used_gb": UNREADABLE}
    try:
        out["total_gb"] = gb(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (ValueError, OSError, AttributeError):
        pass
    if os.path.exists("/proc/meminfo"):
        kv = {}
        for line in open("/proc/meminfo"):
            k, _, v = line.partition(":")
            kv[k] = int(v.split()[0]) * 1024 if v.split() else 0
        if kv.get("MemTotal"):
            out["free_percent"] = round(100 * kv.get("MemAvailable", 0) / kv["MemTotal"])
            out["swap_used_gb"] = gb(kv.get("SwapTotal", 0) - kv.get("SwapFree", 0))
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
        url = url.strip()
        if "@" in url and "://" in url:       # never print a token embedded in a remote address
            url = url.split("://", 1)[0] + "://" + url.split("@", 1)[1]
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

    cores = s["cores"] if isinstance(s["cores"], int) else 2
    mem = s["memory"]["total_gb"] if isinstance(s["memory"]["total_gb"], float) else 8.0
    builders = max(1, min(cores // 4, int(mem // 12)))
    heavy = 2 if (cores >= 16 and mem >= 64) else 1
    how = (f"builders = smaller of cores/4 ({cores // 4}) and memory/12 GB ({int(mem // 12)}), never under 1; "
           f"heavy jobs = 1, or 2 on a computer with at least 16 cores and 64 GB")
    lowered = []
    load = s["load_1_5_15"][0] if isinstance(s["load_1_5_15"], list) else None
    free = s["memory"]["free_percent"]
    if load is not None and load > cores / 2:
        lowered.append(f"load is {load}, over half the cores")
    if isinstance(free, int) and free < 30:
        lowered.append(f"only {free}% of memory is free")
    if s["disk"]["percent_full"] >= 90:
        lowered.append(f"the disk is {s['disk']['percent_full']}% full")
    if lowered:
        builders, heavy = max(1, (builders + 1) // 2), 1
    s["starting_suggestion"] = {
        "builders_at_once": builders, "heavy_jobs_at_once": heavy, "how": how,
        "lowered_because": lowered,
        "note": "This arithmetic is this script's own rule of thumb, not a measured result. It is a starting "
                "point: other sessions, CI sharing this computer and what the owner is doing on it all "
                "lower it. Two heavy jobs at once usually make both slow.",
    }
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
    print(f"\n  Starting suggestion: {sg['builders_at_once']} builders and {sg['heavy_jobs_at_once']} heavy job(s) at once.")
    print(f"    {sg['how']}.")
    if sg["lowered_because"]:
        print("    Halved for now because " + "; ".join(sg["lowered_because"]) + ".")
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

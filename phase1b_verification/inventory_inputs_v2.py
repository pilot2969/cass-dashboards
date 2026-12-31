#!/usr/bin/env python3
"""Input dependency inventory v2 (Phase 1B item 7).

Extends the Phase 1A inventory to qualification of:
  - dynamically constructed paths (path constants held in variables, os.path.join/glob on them)
  - external inputs (outside /space and the repo)
  - network responses (URL named; cache file present or not; response body NOT captured)
  - caches (*_cache.json, repository-held response caches)
  - eligibility configuration (eligibility_exclusions.json, pinned digest)
It describes what the build depends on today. It does not capture anything.
usage: inventory_inputs_v2.py [OUT.json] [--base=PATH]
"""
import os, re, json, glob, hashlib, sys, subprocess

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDERS = sorted(glob.glob(os.path.join(REPO, "build_*.py")) +
                  [os.path.join(REPO, n) for n in ("reconcile_predictions.py", "scrub_internal_keys.py")])
PAT = re.compile(r'["\'](/space/[A-Za-z0-9_./*-]+|/rool-drive/[A-Za-z0-9_./*-]+|https?://[^"\'\s]+)["\']')
ASSIGN = re.compile(r'^([A-Z_][A-Z0-9_]*)\s*=\s*(.+)$', re.M)

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def stat_file(p):
    return {"sha256": sha(p), "bytes": os.path.getsize(p)} if os.path.isfile(p) else None

inv = {"version": "2.0", "generated": "2026-12-31", "producer": "phase1b_verification/inventory_inputs_v2.py",
       "repo_commit": subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
       "excluded_from_literal_scan": ["phase1a_verification/*", "phase1b_verification/*"],
       "builders": [], "network_response_capture": "not built (Phase 2 candidate)"}

net = {}; all_cache = {}
for b in BUILDERS:
    name = os.path.basename(b); src = open(b, encoding="utf-8").read()
    lit = sorted(set(PAT.findall(src)))
    assigns = {}
    for k, v in ASSIGN.findall(src):
        v = v.strip()
        m = re.match(r'^"(.*)"$', v)
        if m: assigns[k] = m.group(1)
        elif "os.path.join" in v: assigns[k] = "os.path.join(" + v.split("os.path.join(")[-1]
    dyn = []
    for k, v in assigns.items():
        if k in ("REPO", "HERE"): continue
        # a path constant used inside another expression (join/glob/f-string) is dynamic
        pat = r'(os\.path\.join\([^)]*\b' + k + r'\b|glob\.[a-z]+\([^)]*\b' + k + r'\b|f"[^"]*\{' + k + r'\}|%\s*' + k + r')'
        if re.search(pat, src):
            val = v
            if not val.startswith("/") and not val.startswith("os.path"):
                val = os.path.join(REPO, val)
            e = {"name": k, "expr": v, "resolved": val}
            if isinstance(val, str) and val.startswith("/"):
                if val.startswith("/space"):
                    p = val.split("*")[0].rstrip("/")
                    e["class"] = "space_collection"; e["exists"] = os.path.isdir(p)
                    if os.path.isdir(p):
                        fs = sorted(f for f in glob.glob(os.path.join(p, "*")) if os.path.isfile(f))
                        h = hashlib.sha256()
                        for f in fs: h.update(os.path.basename(f).encode()); h.update(sha(f).encode())
                        e["files"] = len(fs); e["rolled_sha256"] = h.hexdigest()
                else:
                    e["class"] = "repo_or_external_path"; e["exists"] = os.path.exists(val)
            else:
                e["class"] = "repo_path"; e["exists"] = os.path.exists(val)
            dyn.append(e)
    entries = []
    for r in lit:
        e = {"ref": r}
        if r.startswith("/space/"):
            e["class"] = "space_collection"; p = r.split("*")[0].rstrip("/")
            if os.path.isdir(p):
                fs = sorted(f for f in glob.glob(os.path.join(p, "*")) if os.path.isfile(f))
                h = hashlib.sha256()
                for f in fs: h.update(os.path.basename(f).encode()); h.update(sha(f).encode())
                e.update({"available": True, "files": len(fs), "rolled_sha256": h.hexdigest()})
            else:
                e.update({"available": False, "finding": "collection path named but not present"})
        elif r.startswith("/rool-drive/"):
            e["class"] = "external_file"; e["available"] = os.path.exists(r)
            if e["available"] and os.path.isfile(r): e.update(stat_file(r))
        else:
            e["class"] = "network"; e["available"] = False
            e["finding"] = "fetched at build time; the response body is not captured"
            e["cache_files_named_by_script"] = sorted(set(re.findall(r'CACHE\s*=\s*"([^"]+)"', src)))
            net.setdefault(r, []).append(name)
        entries.append(e)
    caches = []
    for c in sorted(set(re.findall(r'(?:CACHE|LEDGER)\s*=\s*"([^"]+)"', src))):
        cp = os.path.join(REPO, c); st = stat_file(cp)
        caches.append({"file": c, "exists": bool(st), **(st or {})})
        if st: all_cache[c] = st
    for c in sorted(set(re.findall(r'os\.path\.join\(HERE,\s*"([^"]*(?:cache|shard|ledger)[^"]*)"\)', src))):
        cp = os.path.join(REPO, c); st = stat_file(cp)
        caches.append({"file": c, "exists": bool(st), **(st or {})})
    inv["builders"].append({"script": name, "literal_inputs": entries, "dynamic_paths": dyn, "caches": caches})

inv["network_sources"] = [{"url": u, "builders": sorted(set(v)), "response_captured": False,
                           "cache_present": any(os.path.isfile(os.path.join(REPO, c)) for c in
                            [k for k in all_cache])} for u, v in sorted(net.items())]
inv["caches_in_repo"] = sorted(
    [{"file": f, "bytes": os.path.getsize(os.path.join(REPO, f)), "sha256": sha(os.path.join(REPO, f))}
     for f in glob.glob(os.path.join(REPO, "*cache*.json")) + glob.glob(os.path.join(REPO, "ledger_shard_*.json"))],
    key=lambda x: x["file"])
inv["eligibility_configuration"] = {
    "file": "eligibility_exclusions.json",
    **stat_file(os.path.join(REPO, "eligibility_exclusions.json")),
    "source_list": "internal_cards.txt",
    **stat_file(os.path.join(REPO, "internal_cards.txt")),
    "note": "pinned and versioned in Phase 1B item 2; the gate verifies the exclusions digest before reconciling"}
inv["summary"] = {
    "builders": len(inv["builders"]),
    "literal_inputs": sum(len(b["literal_inputs"]) for b in inv["builders"]),
    "dynamic_path_constants": sum(len(b["dynamic_paths"]) for b in inv["builders"]),
    "builders_with_dynamic_paths": [b["script"] for b in inv["builders"] if b["dynamic_paths"]],
    "external_files": sum(1 for b in inv["builders"] for i in b["literal_inputs"] if i["class"] == "external_file"),
    "network_sources": len(inv["network_sources"]),
    "network_responses_captured": 0,
    "caches_in_repo": len(inv["caches_in_repo"]),
    "caches_absent_named_by_scripts": sum(1 for b in inv["builders"] for c in b["caches"] if not c["exists"]),
}
out = next((a for a in sys.argv[1:] if not a.startswith("--")), "input_dependency_inventory_v2.json")
json.dump(inv, open(out, "w"), indent=1)
print(json.dumps(inv["summary"], indent=1))

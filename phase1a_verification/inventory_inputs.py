#!/usr/bin/env python3
"""Input dependency inventory (Phase 1A item 2).

For every builder script in the dashboard repo: extract the literal input paths it names
(/space/..., /rool-drive/..., repo files, HTTP URLs), classify each (space_collection,
external_file, network, cache, repo_file), and record a digest of the input as it stands now.
"""
import os, re, json, glob, hashlib, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDERS = sorted(glob.glob(os.path.join(REPO, "build_*.py")) +
                  [os.path.join(REPO, n) for n in ("reconcile_predictions.py", "scrub_internal_keys.py")])

PAT = re.compile(r'["\'](/space/[A-Za-z0-9_./*-]+|/rool-drive/[A-Za-z0-9_./*-]+|https?://[^"\'\s]+)["\']')

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def dir_digest(path):
    files = sorted(f for f in glob.glob(os.path.join(path, "*")) if os.path.isfile(f))
    h = hashlib.sha256()
    for f in files:
        h.update(os.path.basename(f).encode()); h.update(sha(f).encode())
    return {"files": len(files), "rolled_sha256": h.hexdigest()}

inv = {"generated": "2026-12-31", "producer": "phase1a_verification/inventory_inputs.py",
       "repo_commit": os.popen("git -C %s rev-parse HEAD" % REPO).read().strip(), "builders": []}
seen_net = {}
for b in BUILDERS:
    src = open(b, encoding="utf-8").read()
    refs = sorted(set(PAT.findall(src)))
    # repo-relative file literals read by the script
    entries = []
    for r in refs:
        e = {"ref": r}
        if r.startswith("/space/"):
            e["class"] = "space_collection"
            p = r.split("*")[0].rstrip("/")
            if os.path.isdir(p):
                e.update(dir_digest(p)); e["available"] = True
            else:
                e["available"] = False
                e["finding"] = "collection path named but not present"
        elif r.startswith("/rool-drive/"):
            e["class"] = "external_file"
            e["available"] = os.path.exists(r)
            if e["available"] and os.path.isfile(r):
                e["sha256"] = sha(r); e["bytes"] = os.path.getsize(r)
        else:
            e["class"] = "network"
            e["available"] = False; e["finding"] = "fetched at build time; not captured"
            seen_net[r] = os.path.basename(b)
        entries.append(e)
    # cache files written/read by this builder
    for c in re.findall(r'LEDGER\s*=\s*os\.path\.join\(HERE,\s*"([^"]+)"\)', src):
        cp = os.path.join(REPO, c)
        entries.append({"ref": c, "class": "repo_file", "available": os.path.exists(cp),
                        **({"sha256": sha(cp), "bytes": os.path.getsize(cp)} if os.path.exists(cp) else {})})
    for c in re.findall(r'CACHE\s*=\s*"([^"]+)"', src):
        cp = os.path.join(REPO, c)
        entries.append({"ref": c, "class": "cache", "available": os.path.exists(cp),
                        **({"sha256": sha(cp), "bytes": os.path.getsize(cp)} if os.path.exists(cp) else {})})
    inv["builders"].append({"script": os.path.basename(b), "input_count": len(entries), "inputs": entries})

# repo files the build reads indirectly (shell/template)
for name in ("Internal Telemetry.html", "preview.html", "data.json"):
    p = os.path.join(REPO, name)
    inv.setdefault("repo_files", []).append({"ref": name, "sha256": sha(p), "bytes": os.path.getsize(p)})

inv["summary"] = {
    "builders": len(inv["builders"]),
    "inputs_total": sum(x["input_count"] for x in inv["builders"]),
    "external_files": sum(1 for x in inv["builders"] for i in x["inputs"] if i["class"] == "external_file"),
    "external_files_missing": sum(1 for x in inv["builders"] for i in x["inputs"] if i["class"] == "external_file" and not i["available"]),
    "network_sources": len(seen_net),
    "caches": sum(1 for x in inv["builders"] for i in x["inputs"] if i["class"] == "cache"),
    "caches_absent": sum(1 for x in inv["builders"] for i in x["inputs"] if i["class"] == "cache" and not i["available"]),
}
out = sys.argv[1] if len(sys.argv) > 1 else "input_dependency_inventory.json"
json.dump(inv, open(out, "w"), indent=1)
print(json.dumps(inv["summary"], indent=1))

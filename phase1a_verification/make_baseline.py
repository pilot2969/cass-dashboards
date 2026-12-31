#!/usr/bin/env python3
"""Controlled immutable comparison baseline (Phase 1A item 1).

The baseline is the committed tree at a fixed prod commit: every tracked file is recorded
by git blob id and by sha256 of its bytes, with one rolled digest over the whole tree.
It makes no claim that earlier historical states can be reconstructed.
"""
import subprocess, hashlib, json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
commit = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
out = sys.argv[2] if len(sys.argv) > 2 else "baseline.json"
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", commit], capture_output=True, text=True, check=True).stdout
files = []
for line in ls.splitlines():
    meta, path = line.split("\t", 1)
    mode, typ, blob = meta.split()
    if typ != "blob":
        continue
    data = subprocess.run(["git", "-C", REPO, "show", f"{commit}:{path}"], capture_output=True, check=True).stdout
    files.append({"path": path, "bytes": len(data), "blob": blob, "sha256": hashlib.sha256(data).hexdigest()})
h = hashlib.sha256()
for f in sorted(files, key=lambda x: x["path"]):
    h.update((f["path"] + "\0" + f["sha256"] + "\n").encode())
doc = {"generated": "2026-12-31", "producer": "phase1a_verification/make_baseline.py",
       "commit": subprocess.run(["git", "-C", REPO, "rev-parse", commit], capture_output=True, text=True).stdout.strip(),
       "file_count": len(files), "total_bytes": sum(f["bytes"] for f in files),
       "rolled_sha256": h.hexdigest(),
       "claim": "controlled immutable comparison baseline from a fixed commit; no historical reconstruction claimed",
       "files": sorted(files, key=lambda x: x["path"])}
json.dump(doc, open(out, "w"), indent=1)
print(doc["commit"][:8], doc["file_count"], doc["total_bytes"], doc["rolled_sha256"])

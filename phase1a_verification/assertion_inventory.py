#!/usr/bin/env python3
"""Assertion inventory by stable identifier (Phase 1A item 5).

Runs verify_prod.js in a given mode, counts every assertion line by its stable id, and
writes the inventory. Also extracts the set of ids named literally in verify_prod.js so an
id present in a run but not in the source (or the reverse) is visible.
usage: assertion_inventory.py --mode=prepush [--url=...] [--out=FILE] [--dir=REPO]
"""
import subprocess, re, json, sys, os, collections

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="):
            return a.split("=", 1)[1]
    return d

mode = arg("mode", "prepush"); url = arg("url", ""); out = arg("out", "")
cmd = ["node", os.path.join(REPO, "verify_prod.js"), "--mode=" + mode]
if url:
    cmd.append("--url=" + url)
r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
counts = collections.OrderedDict(); msgs = {}
for line in r.stdout.splitlines():
    m = re.match(r"^\[(PASS|WARN|FAIL)\] (\S+)\s+(.*)$", line)
    if not m:
        continue
    st, aid, msg = m.groups()
    base = aid.split(":")[0]
    c = counts.setdefault(base, {"PASS": 0, "WARN": 0, "FAIL": 0, "ids": []})
    c[st] += 1; c["ids"].append(aid); msgs.setdefault(aid, msg)
summary = [l for l in r.stdout.splitlines() if l.strip()][-1] if r.stdout.strip() else ""

# ids named literally in the source (function calls), plus template ids
src = open(os.path.join(REPO, "verify_prod.js"), encoding="utf-8").read()
literal = sorted(set(re.findall(r"(?:pass|fail|warn)\(\s*['\"]([A-Za-z0-9_.]+)['\"]", src)))
templ = sorted(set(re.findall(r"(?:pass|fail|warn)\(\s*`([A-Za-z0-9_.]+)\$\{", src)))
doc = {"mode": mode, "url": url or None, "exit_code": r.returncode, "summary": summary,
       "instances": sum(c["PASS"] + c["WARN"] + c["FAIL"] for c in counts.values()),
       "unique_base_ids": len(counts),
       "counts": counts,
       "literal_ids_in_source": len(literal),
       "template_ids_in_source": templ,
       "run_ids_not_literal": sorted(set(counts) - set(literal)),
       "literal_ids_not_run": sorted(set(literal) - set(counts))}
if out:
    json.dump(doc, open(out, "w"), indent=1)
print(mode, r.returncode, summary, "unique", len(counts), "instances", doc["instances"])
print("templ", templ)
print("run-not-literal", doc["run_ids_not_literal"])
print("literal-not-run", doc["literal_ids_not_run"][:10])

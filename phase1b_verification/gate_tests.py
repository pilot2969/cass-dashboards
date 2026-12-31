#!/usr/bin/env python3
"""Phase 1B item 3 — negative tests against the INTEGRATED gate.

Each case mutates a throwaway copy of the repo tree, runs `node verify_prod.js --mode=prepush`
there, and records the gate's own exit code plus the lines for the named assertion. No case
touches production or /space.

Cases:
  baseline                    unmutated copy
  eligibility_add             an excluded card dropped from the exclusion list (digest stale)
  eligibility_remove          an eligible card added to the exclusion list (digest stale)
  eligibility_repin           list altered AND digest recomputed — a self-consistent re-pin.
                              Expected FAIL for a different reason: the digest check passes, then
                              record.reconcile fails because the eligible set no longer matches data.json.
                              A re-pin that also edits data.json is a repo-visible change; the gate
                              cannot tell an authorized re-pin from an unauthorized one (recorded gap).
  eligibility_file_missing    the pinned list deleted
  missing_unresolved          delete 3 unresolved records from data.json
  duplicate_record            repeat one record
  unexpected_record           append a fabricated record
  altered_value               change one unresolved card's resolution (+date)
  equal_count_substitution    remove one record, add a fabricated record
usage: gate_tests.py --dir=/tmp/copy [--out=FILE]
"""
import json, subprocess, shutil, copy, hashlib, os, sys

def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="):
            return a.split("=", 1)[1]
    return d

T = arg("dir", "/tmp/p1b_t")
ORIG = json.load(open(os.path.join(T, "data.json")))
ELIG = json.load(open(os.path.join(T, "eligibility_exclusions.json")))
ELIG_ORIG = copy.deepcopy(ELIG)
preds0 = copy.deepcopy(ORIG["predictions"])

def restore():
    json.dump(ORIG, open(os.path.join(T, "data.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(ELIG_ORIG, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

def gate():
    r = subprocess.run(["node", "verify_prod.js", "--mode=prepush"], cwd=T, capture_output=True, text=True)
    lines = r.stdout.splitlines()
    summary = [l for l in lines if l.strip()][-1] if lines else ""
    rec = [l for l in lines if " record.eligibility " in l or " record.reconcile " in l]
    return r.returncode, summary, rec

def write_data(preds):
    cur = json.load(open(os.path.join(T, "data.json"))); cur["predictions"] = preds
    json.dump(cur, open(os.path.join(T, "data.json"), "w"), indent=1, ensure_ascii=False)

def write_elig(e):
    json.dump(e, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

cases = {}
restore()
cases["baseline"] = lambda: None

def elig_add():
    e = copy.deepcopy(ELIG_ORIG); e["exclusions"] = e["exclusions"][1:]; e["exclusions_count"] = len(e["exclusions"]); write_elig(e)
def elig_remove():
    e = copy.deepcopy(ELIG_ORIG)
    extra = sorted(set(p["basename"] for p in preds0))[0]
    e["exclusions"] = sorted(e["exclusions"] + [extra]); e["exclusions_count"] = len(e["exclusions"]); write_elig(e)
def elig_repin():
    e = copy.deepcopy(ELIG_ORIG); e["exclusions"] = e["exclusions"][1:]; e["exclusions_count"] = len(e["exclusions"])
    canon = json.dumps(sorted(e["exclusions"]), ensure_ascii=False, separators=(",", ":"))
    e["exclusions_digest_sha256"] = hashlib.sha256(canon.encode()).hexdigest(); write_elig(e)
def elig_missing():
    os.remove(os.path.join(T, "eligibility_exclusions.json"))
def missing_unresolved():
    d = copy.deepcopy(preds0); idx = [i for i, p in enumerate(d) if p.get("resolution") == "unresolved"]
    for i in sorted(idx[-3:], reverse=True): d.pop(i)
    write_data(d)
def duplicate():
    d = copy.deepcopy(preds0); d.append(copy.deepcopy(d[7])); write_data(d)
def unexpected():
    d = copy.deepcopy(preds0); n = copy.deepcopy(d[0]); n["basename"] = "zz-unregistered-card"; n["title"] = "Unregistered"; d.append(n); write_data(d)
def altered():
    d = copy.deepcopy(preds0)
    for p in d:
        if p.get("resolution") == "unresolved":
            p["resolution"] = "hit"; p["resolution_date"] = "2026-12-30"; break
    write_data(d)
def substitution():
    d = copy.deepcopy(preds0); d.pop(9); n = copy.deepcopy(d[0]); n["basename"] = "zz-substituted-card"; n["title"] = "Substituted"; d.append(n); write_data(d)

for name, fn in [("eligibility_add", elig_add), ("eligibility_remove", elig_remove), ("eligibility_repin", elig_repin),
                 ("eligibility_file_missing", elig_missing), ("missing_unresolved", missing_unresolved),
                 ("duplicate_record", duplicate), ("unexpected_record", unexpected), ("altered_value", altered),
                 ("equal_count_substitution", substitution)]:
    cases[name] = fn

out = {}
expected_fail = {"eligibility_add", "eligibility_remove", "eligibility_file_missing", "eligibility_repin", "missing_unresolved",
                 "duplicate_record", "unexpected_record", "altered_value", "equal_count_substitution"}
ONLY=[a for a in sys.argv[1:] if not a.startswith('--')]
for name, fn in cases.items():
    if ONLY and name not in ONLY: continue
    restore(); fn()
    rc, summary, rec = gate()
    ok = (rc != 0) if name in expected_fail else (rc == 0)
    out[name] = {"gate_rc": rc, "summary": summary, "record_lines": rec, "expected": "FAIL" if name in expected_fail else "PASS", "as_expected": ok}
    print(f"{name:28s} rc={rc} expected={'FAIL' if name in expected_fail else 'PASS'} ok={ok} | {summary}")
    for l in rec: print("      ", l[:170])
restore()
p = arg("out", "")
if p: json.dump(out, open(p, "w"), indent=1)

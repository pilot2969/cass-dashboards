#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2B — authorization integrity tests.

Each case mutates a throwaway copy of the repo tree, runs `node verify_prod.js --mode=prepush`
there, and records the exit code and the record.eligibility / record.authorization lines.

Cases that touch the authorization record itself back up and restore it byte-for-byte in a
finally block; the record is never left altered.

  baseline                     unmutated copy
  self_consistent_repin        exclusions altered AND digest recomputed in the repo file only
  coordinated_repin_plus_data  exclusions, digest AND data.json edited together (the
                               coordinated unauthorized change Phase 2B requires testing)
  auth_record_altered          the authorization record itself edited (count 5 -> 4)
  auth_record_missing          the authorization record removed
  exclusions_no_digest         exclusions altered, digest stale (pre-2B case)
usage: authorization_tests.py --dir=/tmp/copy [--out=FILE]
"""
import copy, hashlib, json, os, shutil, subprocess, sys

def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="): return a.split("=", 1)[1]
    return d

T = arg("dir", "/tmp/p2b_t")
OUT = arg("out", os.path.join(os.path.dirname(os.path.abspath(__file__)), "authorization_tests.json"))
AUTH = "/rool-drive/CASS-Pipeline-Authorizations/eligibility_authorization.json"

D_ORIG = open(os.path.join(T, "data.json"), "rb").read()
E_ORIG = open(os.path.join(T, "eligibility_exclusions.json"), "rb").read()
A_ORIG = open(AUTH, "rb").read()

def restore():
    open(os.path.join(T, "data.json"), "wb").write(D_ORIG)
    open(os.path.join(T, "eligibility_exclusions.json"), "wb").write(E_ORIG)
    open(AUTH, "wb").write(A_ORIG)

def gate():
    r = subprocess.run(["node", "verify_prod.js", "--mode=prepush"], cwd=T, capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    rel = [l for l in lines if " record.eligibility " in l or " record.authorization " in l or " record.reconcile " in l]
    fails = [l for l in lines if "[FAIL]" in l]
    return {"rc": r.returncode, "summary": lines[-1] if lines else "",
            "eligibility_lines": rel, "fail_count": len(fails), "fails": fails[:4]}

def canon(e): return hashlib.sha256(json.dumps(sorted(e["exclusions"]), ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def mut_repin():
    e = json.load(open(os.path.join(T, "eligibility_exclusions.json")))
    e["exclusions"] = sorted(e["exclusions"] + ["an-added-exclusion"])
    e["exclusions_count"] = len(e["exclusions"])
    e["exclusions_digest_sha256"] = canon(e)
    json.dump(e, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

def mut_coordinated():
    # exclusions + digest + the published record of the newly excluded card removed from data.json
    mut_repin()
    d = json.load(open(os.path.join(T, "data.json")))
    d["predictions"] = [p for p in d["predictions"] if p.get("basename") != "an-added-exclusion"]
    json.dump(d, open(os.path.join(T, "data.json"), "w"), indent=1, ensure_ascii=False)

def mut_auth_altered():
    a = json.load(open(AUTH)); a["exclusions_count"] = 4
    open(AUTH, "w").write(json.dumps(a, indent=1, ensure_ascii=False, sort_keys=True))

def mut_auth_missing():
    os.remove(AUTH)

def mut_no_digest():
    e = json.load(open(os.path.join(T, "eligibility_exclusions.json")))
    e["exclusions"] = e["exclusions"] + ["an-added-exclusion"]
    json.dump(e, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

CASES = [("baseline", lambda: None), ("self_consistent_repin", mut_repin),
         ("coordinated_repin_plus_data", mut_coordinated), ("auth_record_altered", mut_auth_altered),
         ("auth_record_missing", mut_auth_missing), ("exclusions_no_digest", mut_no_digest)]
EXPECT = {"baseline": "PASS", "self_consistent_repin": "FAIL", "coordinated_repin_plus_data": "FAIL",
          "auth_record_altered": "FAIL", "auth_record_missing": "FAIL", "exclusions_no_digest": "FAIL"}

out = {}
try:
    for name, fn in CASES:
        restore(); fn()
        g = gate(); g["expected"] = EXPECT[name]; g["as_expected"] = (g["fail_count"] == 0) == (EXPECT[name] == "PASS")
        out[name] = g
finally:
    restore()

ok = all(v["as_expected"] for v in out.values())
out["_all_as_expected"] = ok
out["_auth_record_restored"] = open(AUTH, "rb").read() == A_ORIG
json.dump(out, open(OUT, "w"), indent=1)
for k, v in out.items():
    if isinstance(v, dict): print(k, v["expected"], "->", v["summary"][-40:], "| as_expected:", v["as_expected"])
print("all_as_expected:", ok, "auth_restored:", out["_auth_record_restored"])
sys.exit(0 if ok else 1)

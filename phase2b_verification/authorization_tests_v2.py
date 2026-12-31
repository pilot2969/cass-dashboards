#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2B — authorization integrity tests, v2 (answers P2AB-R03, R04, R05, R06).

Changes from v1:
  R05 — the operational authorization record is NEVER written. Each case runs against an
        isolated fixture directory (--auth-record=...); the operational record's sha256 is
        checked before and after the whole run.
  R06 — the gate's authorization path is parameterizable for isolated replay, and the
        redirect cannot bypass the authorization: the record's own sha256 is still pinned
        in the gate, so a forged fixture fails.
  R04 — every case states an expected exit code and the targeted assertion(s) that must
        appear as FAIL, and the message fragment each must carry. A case passes only if
        all of those hold.
  R03 — the coordinated manipulation uses a REAL eligible unresolved prediction, asserts
        the published record is actually removed from data.json, and asserts that the
        authorization assertion specifically rejects it.

usage: authorization_tests_v2.py --dir=/tmp/clone [--out=FILE]
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

def arg(n, d):
    for a in sys.argv[1:]:
        if a.startswith("--" + n + "="): return a.split("=", 1)[1]
    return d

T = arg("dir", "/tmp/p2b_t")
OUT = arg("out", os.path.join(os.path.dirname(os.path.abspath(__file__)), "authorization_tests_v2.json"))
OP = "/rool-drive/CASS-Pipeline-Authorizations/eligibility_authorization.json"

def sha_of(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

OP_BEFORE = sha_of(OP)
FIXDIR = tempfile.mkdtemp(prefix="authfixture-")
FIXTURE = os.path.join(FIXDIR, "eligibility_authorization.json")

D_ORIG = open(os.path.join(T, "data.json"), "rb").read()
E_ORIG = open(os.path.join(T, "eligibility_exclusions.json"), "rb").read()
shutil.copy(OP, FIXTURE)
A_ORIG = open(FIXTURE, "rb").read()

def restore():
    open(os.path.join(T, "data.json"), "wb").write(D_ORIG)
    open(os.path.join(T, "eligibility_exclusions.json"), "wb").write(E_ORIG)
    open(FIXTURE, "wb").write(A_ORIG)

def gate(auth=FIXTURE):
    r = subprocess.run(["node", "verify_prod.js", "--mode=prepush", "--auth-record=" + auth],
                       cwd=T, capture_output=True, text=True)
    fails = [l for l in r.stdout.splitlines() if "[FAIL]" in l]
    passes = [l for l in r.stdout.splitlines() if "[PASS] record." in l]
    return {"rc": r.returncode, "fails": fails, "passes": passes}

def canon(e): return hashlib.sha256(json.dumps(sorted(e["exclusions"]), ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def chosen():
    d = json.load(open(os.path.join(T, "data.json")))
    ex = set(json.load(open(os.path.join(T, "eligibility_exclusions.json")))["exclusions"])
    for p in d["predictions"]:
        if p.get("resolution") == "unresolved" and p.get("basename") not in ex:
            return p["basename"]
    return None

REAL = chosen()

def mut_repin(name):
    e = json.load(open(os.path.join(T, "eligibility_exclusions.json")))
    e["exclusions"] = sorted(e["exclusions"] + [name]); e["exclusions_count"] = len(e["exclusions"])
    e["exclusions_digest_sha256"] = canon(e)
    json.dump(e, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

def mut_coordinated():
    """a real eligible unresolved prediction: excluded from the list (digest recomputed) AND its
    published record removed from data.json — a self-consistent unauthorised change"""
    mut_repin(REAL)
    d = json.load(open(os.path.join(T, "data.json")))
    d["predictions"] = [p for p in d["predictions"] if p.get("basename") != REAL]
    json.dump(d, open(os.path.join(T, "data.json"), "w"), indent=1, ensure_ascii=False)

def mut_auth_altered():
    a = json.load(open(FIXTURE)); a["exclusions_count"] = 4
    open(FIXTURE, "w").write(json.dumps(a, indent=1, ensure_ascii=False, sort_keys=True))

def mut_auth_missing(): os.remove(FIXTURE)

def mut_forged_fixture():
    """R06: forge the fixture AND the repo list consistently, digest recomputed in the fixture —
    the redirect must not become an authorization bypass"""
    mut_repin(REAL)
    a = json.load(open(FIXTURE))
    a["exclusions"] = sorted(a["exclusions"] + [REAL]); a["exclusions_count"] = len(a["exclusions"])
    a["exclusions_digest_sha256"] = canon(a)
    open(FIXTURE, "w").write(json.dumps(a, indent=1, ensure_ascii=False, sort_keys=True))

def mut_no_digest():
    e = json.load(open(os.path.join(T, "eligibility_exclusions.json")))
    e["exclusions"] = e["exclusions"] + [REAL]
    json.dump(e, open(os.path.join(T, "eligibility_exclusions.json"), "w"), indent=1)

CASES = [
    ("baseline", lambda: None, {"rc": 0, "fail_assertions": [], "must_pass": ["record.authorization"]}),
    ("self_consistent_repin", lambda: mut_repin(REAL),
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "differs from the authorized"}),
    ("coordinated_repin_plus_data", mut_coordinated,
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "differs from the authorized",
      "record_removed": REAL}),
    ("auth_record_altered", mut_auth_altered,
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "differs from the pinned"}),
    ("auth_record_missing", mut_auth_missing,
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "unreadable or missing"}),
    ("forged_fixture_consistent", mut_forged_fixture,
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "differs from the pinned"}),
    ("exclusions_no_digest", mut_no_digest,
     {"rc": 1, "fail_assertions": ["record.authorization"], "contains": "exclusions differ from the authorized"}),
]

out = {}
try:
    for name, fn, exp in CASES:
        restore(); fn()
        g = gate()
        names = [l.split("] ", 1)[1].split()[0] if "] " in l else "" for l in g["fails"]]
        checks = {"rc": g["rc"] == exp["rc"]}
        for a in exp.get("fail_assertions", []):
            checks["assert:" + a] = a in names
        if exp.get("contains"):
            checks["message"] = any(exp["contains"] in l for l in g["fails"])
        if exp.get("record_removed"):
            d = json.load(open(os.path.join(T, "data.json")))
            checks["record_removed"] = exp["record_removed"] not in [p.get("basename") for p in d["predictions"]]
        for p in exp.get("must_pass", []):
            checks["pass:" + p] = any(("] " + p + " ") in l or ("] " + p + "  ") in l for l in g["passes"]) or any(p in l for l in g["passes"])
        g["expected"] = exp; g["checks"] = checks; g["as_expected"] = all(checks.values())
        out[name] = g
finally:
    restore()
    shutil.rmtree(FIXDIR, ignore_errors=True)

out["_all_as_expected"] = all(v["as_expected"] for v in out.values() if isinstance(v, dict))
out["_operational_record_unchanged"] = sha_of(OP) == OP_BEFORE
out["_operational_record_sha256"] = OP_BEFORE
out["_real_eligible_unresolved_prediction"] = REAL
json.dump(out, open(OUT, "w"), indent=1)
for k, v in out.items():
    if isinstance(v, dict):
        print(k, "rc=%d" % v["rc"], "OK" if v["as_expected"] else "MISMATCH "+json.dumps({x: y for x, y in v["checks"].items() if not y}))
print("all_as_expected:", out["_all_as_expected"], "| operational record unchanged:", out["_operational_record_unchanged"], "| real card:", REAL)
sys.exit(0 if (out["_all_as_expected"] and out["_operational_record_unchanged"]) else 1)

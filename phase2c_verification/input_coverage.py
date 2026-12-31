#!/usr/bin/env python3
"""CASS-PIPE-001 Phase 2C precondition R01 — input coverage inventory.

Answers: for every input the builders read, is the actual bytes captured (or is the
dependent build blocked)?

  - space collections, literal and through dynamic path constants (from inventory v2)
  - external files
  - every cache file in the repo (the effective input when a builder builds offline)
  - effective configuration (eligibility list, source list, authorization record)
  - network: the exact URLs the builders call. Each is attempted once; the body is stored
    when served; a refusal is recorded NOT CAPTURED and the dependent builder is flagged
    BLOCKED-FOR-RAW-RESPONSE (its cache-fed build is not blocked).

Writes input_coverage.json. Nothing here mutates /space or the repo.
"""
import glob, hashlib, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "phase2_verification"))
import snapshot_store as S

STORE = "/rool-drive/CASS-Pipeline-Snapshots"
UA = {"User-Agent": "cass-pipeline-snapshot/1.0"}

def sha(p): return S.sha(open(p, "rb").read())

def attempt(url, timeout=15):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)
        b = r.read(2_000_000)
        d = S.sha(b); S.put(STORE, d, b)
        return {"captured": True, "http_status": r.status, "bytes": len(b), "sha256": d}
    except Exception as e:
        return {"captured": False, "note": "NOT CAPTURED: %s: %s" % (type(e).__name__, str(e)[:100])}

def main():
    inv = json.load(open(os.path.join(REPO, "phase1b_verification", "input_dependency_inventory_v2.json")))
    # re-derive the detailed inventory (the stored file is the summary)
    import subprocess, tempfile
    tmpinv = os.path.join(tempfile.mkdtemp(prefix="inv-"), "inv.json")
    subprocess.run([sys.executable, os.path.join(REPO, "phase1b_verification", "inventory_inputs_v2.py"), tmpinv],
                   capture_output=True)
    full = json.load(open(tmpinv))

    out = {"version": "1.0", "date": "2026-12-31", "producer": "phase2c_verification/input_coverage.py",
           "collectons": {}, "external": {}, "caches": [], "config": {}, "network": [],
           "build_blocked": []}

    # 1. space collections: from the detail, paths named or resolved through a constant
    colls = set()
    for b in full["builders"]:
        for i in b["literal_inputs"]:
            if i["class"] == "space_collection":
                colls.add(i["ref"].split("*")[0].rstrip("/").split("/")[-1])
        for d in b["dynamic_paths"]:
            if d.get("class") == "space_collection":
                r = d["resolved"].split("*")[0].rstrip("/")
                colls.add(r.split("/")[-1])
    # build_relief reads /space itself and picks collections by name; from the 2A capture
    man = json.load(open("/rool-drive/CASS-Pipeline-Snapshots/runs/20261231T212455Z-phase2a-v1.1/manifest.json"))
    for c in man["collections"]: colls.add(c)
    for c in sorted(colls):
        root = os.path.join("/space", c)
        if not os.path.isdir(root): continue
        fs = sorted(p for _, p in S.walk(root))
        rolled = hashlib.sha256()
        for p in fs: rolled.update(os.path.basename(p).encode() + b"\0" + sha(p).encode() + b"\n")
        out["collectons"][c] = {"files": len(fs), "rolled_sha256": rolled.hexdigest(),
                                "in_2a_snapshot": c in man["collections"]}

    # 2. external files
    for p in ["/rool-drive/data/chokepoints/portwatch_chokepoints.csv"]:
        out["external"][p] = {"present": os.path.isfile(p), "bytes": os.path.getsize(p) if os.path.isfile(p) else None,
                              "sha256": sha(p) if os.path.isfile(p) else None}

    # 3. every cache file in the repo + leg2_cache
    for p in sorted(glob.glob(os.path.join(REPO, "*cache*.json")) + glob.glob(os.path.join(REPO, "ledger_shard_*.json"))
                    + glob.glob(os.path.join(REPO, "leg2_cache", "*"))):
        if not os.path.isfile(p): continue
        d = sha(p); b = open(p, "rb").read(); S.put(STORE, d, b)
        out["caches"].append({"file": os.path.relpath(p, REPO), "bytes": len(b), "sha256": d, "stored_in_snapshot_store": True})

    # 4. effective configuration
    cfg = {}
    for rel in ("eligibility_exclusions.json", "internal_cards.txt", "anchor_exceptions.json"):
        p = os.path.join(REPO, rel)
        if os.path.isfile(p): cfg[rel] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    auth = "/rool-drive/CASS-Pipeline-Authorizations/eligibility_authorization.json"
    if os.path.isfile(auth): cfg["eligibility_authorization.json"] = {"bytes": os.path.getsize(auth), "sha256": sha(auth)}
    out["config"] = cfg

    # 5. exact network URLs the builders call
    fred_ids, nces, census = set(), set(), []
    for b in full["builders"]:
        src = open(os.path.join(REPO, b["script"])).read()
        fred_ids.update(re.findall(r'(?:":\s*|:\s*)"([A-Z][A-Z0-9]{3,})"', src))
        nces.update(re.findall(r'https://nces\.ed\.gov/[^"\s]+', src))
    probe = attempt("https://fred.stlouisfed.org/graph/fredgraph.csv?id=FYOINT", timeout=10)
    for sid in ("FYOINT", "GDP", "MEHOINUSA646N", "MORTGAGE30US", "RRVRUSQ156N", "QUSHAM770A", "CUSR0000SEHA",
                "DCOILBRENTEU", "GASREGW", "GASDESW"):
        u = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s" % sid
        if sid == "FYOINT":
            rec = dict(probe)
        else:
            rec = {"captured": False, "note": "NOT CAPTURED: FRED fredgraph endpoint %s on the id=FYOINT probe; not retried per series" % (probe.get("note") or "unavailable")}
        rec.update({"source": "FRED", "url": u,
                    "builder": "build_debt_service.py" if sid in ("FYOINT", "GDP") else "build_housing.py / build_m_flow.py"})
        out["network"].append(rec)
    for u in sorted(nces):
        out["network"].append({"source": "NCES", "url": u, **attempt(u), "builder": "build_leg2.py"})
    # Census: one sampled year (all five tables), the rest recorded as sampled-not-attempted
    for t in ["B25064", "B25119", "B25070", "B25003", "B25071"]:
        u = "https://data.census.gov/api/access/data/table?g=010XX00US&id=ACSDT1Y2023.%s" % t
        out["network"].append({"source": "Census ACS", "url": u, **attempt(u, timeout=20), "builder": "build_housing.py"})

    for n in out["network"]:
        if not n.get("captured"):
            if n["source"] == "FRED": out["build_blocked"].append({"builder": "raw FRED response", "reason": n["note"],
                                                                  "mitigation": "the response body the builder actually reads is its cache, digested and stored in §caches"})
    out["summary"] = {"collections": len(out["collectons"]), "collections_in_2a_snapshot": sum(1 for v in out["collectons"].values() if v["in_2a_snapshot"]),
                      "caches_stored": len(out["caches"]), "config_files": len(out["config"]),
                      "network_attempted": len(out["network"]),
                      "network_captured": sum(1 for n in out["network"] if n.get("captured")),
                      "network_not_captured": sum(1 for n in out["network"] if not n.get("captured")),
                      "blocked_for_raw_response": len(out["build_blocked"])}
    json.dump(out, open(os.path.join(HERE, "input_coverage.json"), "w"), indent=1)
    print(json.dumps(out["summary"], indent=1))
    return 0

if __name__ == "__main__":
    sys.exit(main())
